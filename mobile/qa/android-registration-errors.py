#!/usr/bin/env python3
"""M003 localQa pe Sarbato. Validări locale cu tastatura fizică, fără server sau capturi."""
from importlib.util import module_from_spec, spec_from_file_location
from pathlib import Path
import re
import secrets
import signal
import subprocess
import sys
import time
from xml.etree import ElementTree

sys.dont_write_bytecode = True
spec = spec_from_file_location("registration_ime", Path(__file__).with_name("android-registration-ime.py"))
ui = module_from_spec(spec)
spec.loader.exec_module(ui)
adb, shell, require = ui.adb, ui.shell, ui.require
FIRST, LAST, EMAIL, PASSWORD, CONFIRM = ui.FIELDS
SUBMIT = "Creează contul"

# Each case starts empty. Reaching the later error proves that the preceding
# names at the inclusive limits (1 and 80) were accepted.
CASES = (
    (0, 0, "", FIRST, "Completează prenumele."),
    (81, 0, "", FIRST, "Prenumele poate avea cel mult 80 de caractere."),
    (1, 0, "", LAST, "Completează numele."),
    (80, 81, "", LAST, "Numele poate avea cel mult 80 de caractere."),
    (80, 80, "qa@example.1", EMAIL, "Introdu o adresă de email validă."),
    (1, 1, "qa@example.test", CONFIRM, "Parolele nu coincid."),
)


def no_reverse():
    require(b"tcp:4000" not in adb("reverse", "--list").split(),
            "Portul API 4000 este redirecționat. Testul nu modifică mapările existente.")


def preflight():
    ui.preflight()
    require(float(shell("settings", "get", "global", "animator_duration_scale")) == 0,
            "Este necesar animator_duration_scale 0.")
    require(float(shell("settings", "get", "system", "font_scale")) == 1,
            "Este necesar font_scale 1.")
    require(shell("settings", "get", "secure", ui.SETTING) == "0",
            "Este necesară tastatura fizică, fără tastatură virtuală.")
    no_reverse()


def check_form(nodes):
    consent = ui.find(nodes, "CheckBox")
    require(consent and consent["checked"] == "false", "Acordul trebuie să rămână nebifat.")
    require(ui.reachable(nodes, ui.find(nodes, "Button", SUBMIT)), "Buton M003 indisponibil.")
    for label in ui.FIELDS:
        field = ui.find(nodes, "EditText", label)
        require(ui.reachable(nodes, field), f"Câmp inaccesibil — {label}")
        if label in (PASSWORD, CONFIRM):
            require(field["password"] == "true", f"Câmp nemascat — {label}")


def open_form():
    result = shell("am", "start", "-S", "-W", "-n", ui.PKG + "/ro.sarbato.mobile.LaunchActivity")
    require("Status: ok" in result, "Lansarea localQa a eșuat.")
    time.sleep(2)
    ui.tap(ui.welcome(), "Button", ui.WELCOME[0])
    time.sleep(.6)
    nodes = ui.snapshot()
    check_form(nodes)
    require(all(not ui.find(nodes, "EditText", label)["text"] for label in ui.FIELDS),
            "Formularul inițial nu este gol.")
    return nodes


def without_keyboard():
    nodes = ui.snapshot()
    # Gboard can retain its virtual layout for the first focus after an IME test.
    if "mInputShown=true" in shell("dumpsys", "input_method"):
        shell("input", "keyevent", "KEYCODE_BACK")
        time.sleep(.5)
        nodes = ui.snapshot()
    ui.ime(False)
    return nodes


def enter(nodes, label, value):
    require(re.fullmatch(r"[a-zA-Z0-9.@]+", value), "Date sintetice invalide.")
    ui.tap(nodes, "EditText", label)
    focused = without_keyboard()
    field = ui.find(focused, "EditText", label)
    require(field and field["focused"] == "true" and not field["text"],
            f"Câmpul nu este pregătit pentru introducere — {label}")
    if label in (PASSWORD, CONFIRM):
        require(field["password"] == "true", "Introducere refuzată în câmp nemascat.")
    # Send synthetic input via stdin, never in the host command line or test output.
    subprocess.run(["adb", "-s", ui.SERIAL, "shell", "-T", "sh"],
                   input=f"input text {value}\n".encode("ascii"), check=True, timeout=15,
                   stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)


def expect_error(label, message):
    # EditText.error opens a separate, non-focusable popup. Check both the
    # focused editor and its exact message in the same multi-window snapshot.
    # XML stays in memory. Do not write a dump to the AVD or the host.
    for _ in range(3):
        data = adb("exec-out", "uiautomator dump --windows /dev/stdout | cat")
        xml = re.search(rb"<displays\b.*?</displays>", data, re.S)
        if not xml:
            time.sleep(.3)
            continue
        root = ElementTree.fromstring(xml[0])
        nodes = [n.attrib for n in root.iter("node") if n.get("package") == ui.PKG]
        field = ui.find(nodes, "EditText", label)
        if not field:
            continue
        require(field["focused"] == "true", f"Focus incorect după apăsare — {label}")
        error = ui.find(nodes, "TextView", message)
        if error:
            x, y, right, bottom = ui.bounds(error)
            require(0 <= x < right <= 500 and 0 <= y < bottom <= 1055,
                    f"Mesaj în afara ecranului — {label}")
            check_form(nodes)
            return
    raise RuntimeError(f"Mesaj neconfirmat pentru {label} în UIAutomator --windows — {message}")


def exercise(first, last, email, target, message):
    nodes = open_form()
    inputs = ((FIRST, "A" * first), (LAST, "B" * last), (EMAIL, email))
    for label, value in inputs:
        if value:
            enter(nodes, label, value)
    # Start every validation from another field, so stale focus cannot pass.
    if target == CONFIRM:
        marker = "Aa1" + secrets.token_hex(6)
        enter(nodes, CONFIRM, marker + "b")
        enter(nodes, PASSWORD, marker + "a")
        del marker
        time.sleep(1.7)
    else:
        ui.tap(nodes, "EditText", PASSWORD)
    before = without_keyboard()
    check_form(before)
    for label, value in inputs:
        require(ui.find(before, "EditText", label)["text"] == value,
                f"Valoarea introdusă diferă — {label}")
    require(ui.find(before, "EditText", PASSWORD)["focused"] == "true",
            "Focusul inițial trebuie să fie pe Parolă.")
    no_reverse()
    ui.tap(before, "Button", SUBMIT)
    expect_error(target, message)
    print(f"PASS M003 — prenume {first}, nume {last}, focus {target} — {message}", flush=True)


def main():
    preflight()
    try:
        for case in CASES:
            exercise(*case)
    finally:
        shell("am", "force-stop", ui.PKG)
    print(f"PASS M003 — {len(CASES)} validări locale, acord nebifat.", flush=True)


if __name__ == "__main__":
    signal.signal(signal.SIGTERM, signal.default_int_handler)
    try:
        main()
    except RuntimeError as error:
        sys.exit(f"FAIL — {error}")
    except (Exception, KeyboardInterrupt):
        sys.exit("FAIL — Test întrerupt sau date Android neașteptate.")
