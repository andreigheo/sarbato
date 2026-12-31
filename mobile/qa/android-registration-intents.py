#!/usr/bin/env python3
"""M004 localQa. Two real Android registrations, Mailpit confirmations and API readbacks."""
import argparse
from importlib.util import module_from_spec, spec_from_file_location
from pathlib import Path
import re
import signal
import sys
import time

sys.dont_write_bytecode = True
from registration_readback import verify_new_account


CASES = (("Ofer servicii", "SERVICE_PROVIDER"), ("Intru într-o echipă", "INVITED_MEMBER"))
DEFAULT = "Organizez un eveniment"
LIMIT = "Ai trimis prea multe cereri. Încearcă din nou mai târziu."
PORT = "tcp:4000"


class Failure(Exception):
    pass


class Limited(Failure):
    pass


def require(ok, message):
    if not ok:
        raise Failure(message)


def new_identity():
    # Each module instance generates its own email and password. Its helpers share
    # those values only for this account, including the Mailpit recipient filter.
    spec = spec_from_file_location("local", Path(__file__).with_name("android-local.py"))
    local = module_from_spec(spec)
    spec.loader.exec_module(local)
    return local


def preflight(local):
    require(local.adb("emu", "avd", "name").splitlines()[:1] == [b"Sarbato"], "AVD greșit.")
    require(local.PKG == "ro.sarbato.mobile.localqa" and
            local.shell("pm", "path", local.PKG).startswith(b"package:"), "Lipsește localQa.")
    for key, value in (("size", b"500x1055"), ("density", b"200")):
        require(local.shell("wm", key).split()[-1:] == [value], "Este necesar 500×1055 la 200 dpi.")
    require(float(local.shell("settings", "get", "system", "font_scale")) == 1 and
            local.shell("settings", "get", "secure", "show_ime_with_hard_keyboard").strip() == b"0",
            "Sunt necesare font 1 și tastatură fizică.")
    require(PORT.encode() not in local.adb("reverse", "--list").split(), "Portul 4000 este deja mapat.")
    local.mail("info")


def wait_for(local, kind, label, timeout=10):
    deadline = time.monotonic() + timeout
    while time.monotonic() < deadline:
        nodes = [n for n in local.snapshot() if n.get("package") == local.PKG]
        texts = {n.get("text", "").casefold() for n in nodes}
        if LIMIT.casefold() in texts:
            raise Limited("Limită de cereri atinsă.")
        require("am primit codul" not in texts, "Rezultat incert. Nu repetăm cererea.")
        for node in nodes:
            if (node.get("class") == "android.widget." + kind and
                    node.get("text", "").casefold() == label.casefold() and
                    node.get("enabled") == "true"):
                return node, nodes
        time.sleep(.3)
    raise Failure(f"Control indisponibil — {kind} „{label}”.")


def center(node, y=None):
    left, top, right, bottom = map(int, re.findall(r"-?\d+", node.get("bounds", "")))
    y = (top + bottom) // 2 if y is None else y
    require(node.get("clickable") == "true" and 0 <= left < right <= 500 and
            0 <= top <= y < bottom <= 1055, "Control inaccesibil.")
    return (left + right) // 2, y


def select_role(local, label):
    button, _ = wait_for(local, "Button", DEFAULT)
    local.tap(*center(button, y=214))
    option, _ = wait_for(local, "RadioButton", label)
    local.tap(*center(option))
    # No extra confirmation or Back. The same text must now belong to M003.
    _, nodes = wait_for(local, "Button", label)
    require(not any(n.get("class") == "android.widget.RadioButton" for n in nodes),
            "Selectorul M004 a rămas deschis.")


def submit(local, label):
    for attempt in range(2):
        button, nodes = wait_for(local, "Button", "Creează contul")
        require(any(n.get("class") == "android.widget.Button" and n.get("text") == label
                    for n in nodes), "Rolul selectat s-a schimbat.")
        require(any(n.get("class") == "android.widget.EditText" and n.get("text") == local.EMAIL
                    for n in nodes), "Adresa sintetică nu corespunde.")
        require(any(n.get("class") == "android.widget.CheckBox" and n.get("checked") == "true"
                    for n in nodes), "Acord nebifat.")
        local.tap(*center(button))
        try:
            _, dialog = wait_for(local, "TextView", local.VERIFY_TITLE, timeout=25)
            local.verification(dialog)
            return dialog
        except Limited:
            if attempt:
                raise
            # Only a definitive rejection can be retried. Respect the 60 s NestJS
            # block and wait for Android to re-enable the button before tapping.
            local.expect("Am înțeles", True)
            print("M004 — limită la înregistrare, aștept 61 s înaintea unicei reluări.", flush=True)
            time.sleep(61)


def reopen_confirmation(local, label):
    local.shell("input", "keyevent", "KEYCODE_BACK")
    reopen, nodes = wait_for(local, "Button", local.REOPEN)
    # wait_for only matches enabled controls. Inspect the disabled role in this same frame.
    roles = [n for n in nodes if n.get("class") == "android.widget.Button" and n.get("text") == label]
    require(len(roles) == 1, "Eticheta rolului nu s-a păstrat după Înapoi.")
    require(roles[0].get("enabled") == "false", "Selectorul de rol a rămas activ după Înapoi.")
    require(any(n.get("class") == "android.widget.EditText" and n.get("text") == local.EMAIL
                for n in nodes), "Adresa s-a schimbat după Înapoi.")
    # Reopen the existing dialog without calling submit() or requesting another code.
    local.tap(*center(reopen))
    _, dialog = wait_for(local, "TextView", local.VERIFY_TITLE)
    return dialog


def register(local, label, intent, verify_lock=False):
    print(f"M004 — {intent}", flush=True)
    require(local.delivery_count() == 0, "Există deja un mesaj pentru identitatea de test.")
    start = local.shell("am", "start", "-S", "-W", "-n", local.PKG + "/ro.sarbato.mobile.LaunchActivity")
    require(b"Status: ok" in start, "Lansarea localQa a eșuat.")
    time.sleep(2)
    local.fill_registration()
    select_role(local, label)
    dialog = submit(local, label)
    if verify_lock:
        dialog = reopen_confirmation(local, label)
        local.verification(dialog)
        print(f"PASS M004 — {label}, rol păstrat și blocat după Înapoi, confirmare redeschisă.", flush=True)
    local.confirm_email(dialog, local.verify_mail())
    wait_for(local, "TextView", "Bine ai revenit", timeout=25)
    require(local.delivery_count() == 1, "Număr incorect de mesaje de confirmare.")
    verify_new_account(local.EMAIL, local.PASSWORD, intent)
    print(f"PASS M004 — {label}, un email, confirmare Android și recitire {intent}.", flush=True)


def run(verify_lock=False):
    accounts = [new_identity() for _ in CASES]
    require(len({a.EMAIL for a in accounts}) == len(CASES), "Identități de test duplicate.")
    local = accounts[0]
    preflight(local)
    local.adb("reverse", "--no-rebind", PORT, PORT)
    try:
        for account, (label, intent) in zip(accounts, CASES):
            register(account, label, intent, verify_lock=verify_lock)
    finally:
        try:
            local.shell("am", "force-stop", local.PKG)
        finally:
            local.adb("reverse", "--remove", PORT)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__, allow_abbrev=False)
    parser.add_argument("--verify-lock", action="store_true",
                        help="Verifică blocarea rolului după Înapoi și redeschide confirmarea.")
    args = parser.parse_args()
    signal.signal(signal.SIGTERM, signal.default_int_handler)
    try:
        run(verify_lock=args.verify_lock)
    except Failure as error:
        sys.exit(f"FAIL M004 — {error}")
    except (Exception, KeyboardInterrupt):
        sys.exit("FAIL M004 — Test întrerupt sau infrastructură locală indisponibilă.")
