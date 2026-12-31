#!/usr/bin/env python3
"""M018 — conectare fără banner. Numai date offline la rezoluția albumului."""
import argparse
from importlib.util import module_from_spec, spec_from_file_location
import os
from pathlib import Path
import secrets
import signal
import sys
from time import sleep

sys.dont_write_bytecode = True
import confirmed_ui
from android_profiles import _layout as ui, _load

spec = spec_from_file_location("draft", Path(__file__).with_name("android-incomplete.py"))
draft = module_from_spec(spec)
spec.loader.exec_module(draft)
roles, privacy, ime = draft.roles, draft.privacy, draft.ime
qa, require = confirmed_ui.qa, ui.require
ADDRESS = "ana@example.com"
REMEMBER = confirmed_ui.REMEMBER
MAGIC, RESET = "Primește un link pe email", "Ai uitat parola?"
LABELS = {"", confirmed_ui.TITLE, "Email", "Parolă", REMEMBER, MAGIC, RESET, ui.LOGIN,
          "sau", "Nu ai cont?", ui.SIGNUP, "Sarbato", "Înapoi", "Arată parola"}


def control(nodes, kind, label):
    n = ui.find(nodes, kind, label)
    require(n and n["enabled"] == "true" and n["clickable"] == "true", f"Control indisponibil — {label}")
    return n


def capture(path, *, filled=True, checked=True, address=ADDRESS):
    privacy.offline()
    nodes = ui.snapshot()
    email, password = (control(nodes, "EditText", label) for label in ("Email", "Parolă"))
    require(email["text"] == address and password["password"] == "true"
            and (password["text"] in draft.MASKS if filled else not password["text"]),
            "Adresă sau mască incorectă.")
    require(control(nodes, "CheckBox", REMEMBER)["checked"] == str(checked).lower(),
            "Opțiunea de păstrare a conectării a fost modificată.")
    for label in (MAGIC, RESET, ui.LOGIN, ui.SIGNUP):
        control(nodes, "Button", label)
    for label in ("Înapoi", "Arată parola"):
        control(nodes, "ImageButton", label)
    allowed = LABELS | draft.MASKS | {address}
    require(all(n["text"].strip() in allowed and n["content-desc"].strip() in allowed for n in nodes),
            "Captură refuzată — etichetă neașteptată.")
    require(ui.find(nodes, "TextView", confirmed_ui.TITLE) and ime.bottom(nodes) == 1025
            and not path.exists(), "Pagina M018 nu e completă sau fișierul există.")
    ime.ime(False)
    roles.instance()
    ui.capture(path, 500, 1055)
    return nodes


def fill(out):
    require("Status: ok" in ime.shell("am", "start", "-S", "-W", *roles.LAUNCH), "Pornirea a eșuat.")
    sleep(1.7)
    roles.click(control(ime.welcome(), "Button", ui.LOGIN))
    nodes = capture(out / "empty.png", filled=False, address="")
    print("PASS M018 — pornire la rece, M002 → conectare fără banner, câmpuri goale.", flush=True)
    roles.click(control(nodes, "EditText", "Email"), ADDRESS)
    roles.click(control(nodes, "EditText", "Parolă"), "Qa7" + secrets.token_hex(4))
    # Clear touch focus without changing the state shown in the album.
    check = control(nodes, "CheckBox", REMEMBER)
    roles.click(check)
    roles.click(check)
    sleep(.9)
    nodes = capture(out / "android.png")
    print("PASS M018 — adresă din album, 11 caractere mascate, opțiune bifată, fără tastatură.", flush=True)
    return nodes


def exercise(out, nodes):
    original = roles.instance()
    roles.click(control(nodes, "ImageButton", "Arată parola"))
    visible = ui.snapshot()
    require(ui.find(visible, "ImageButton", "Ascunde parola")
            and len(control(visible, "EditText", "Parolă")["text"]) == 11, "Afișarea parolei a eșuat.")
    roles.key("HOME")
    require(b"mResumed=false" in roles.shell("dumpsys", "activity", roles.ENTRY), "HOME nu a părăsit M018.")
    ime.shell("am", "start", "-W", *roles.LAUNCH)
    sleep(.7)
    require(roles.instance() == original, "Instanța nu a fost păstrată la revenire.")
    if "mInputShown=true" in ime.shell("dumpsys", "input_method"):
        roles.key("BACK")
        ime.ime(False)
        require(roles.instance() == original, "Înapoi a închis formularul.")
        print("PASS M018 — Înapoi închide tastatura restaurată după HOME.", flush=True)
    nodes = capture(out / "resumed.png")
    print("PASS M018 — afișare, HOME și remascare în aceeași instanță.", flush=True)
    roles.click(control(nodes, "CheckBox", REMEMBER))
    require(ui.find(ui.snapshot(), "CheckBox")["checked"] == "false", "Debifarea nu persistă.")
    ime.shell("cmd", "uimode", "night", "yes")
    sleep(1)
    require(roles.instance() != original, "Recrearea nu este confirmată.")
    restored = capture(out / "restored.png", filled=False, checked=False)
    print("PASS M018 — adresă și opțiune debifată păstrate la recreare, parolă eliminată.", flush=True)
    roles.click(control(restored, "Button", ui.SIGNUP))
    require(ui.find(ui.snapshot(), "TextView", ui.SIGNUP), "Nu s-a deschis M003.")
    roles.key("BACK")
    ime.welcome()
    print("PASS M018 — Creează un cont → M003 → Înapoi → M002.", flush=True)


def run(out):
    require(not os.getenv("ADB_TRACE") and ui.PKG == "ro.sarbato.mobile.localqa"
            and ui.SERIAL == "emulator-5580", "Emulator sau pachet incorect.")
    draft.form.preflight()
    privacy.offline()
    qa.no_saved_session()
    out.mkdir(parents=True, exist_ok=True)
    try:
        with draft.setting("system", "show_password", "0"):
            exercise(out, fill(out))
        qa.no_saved_session()
    finally:
        ime.shell("am", "force-stop", ui.PKG)
        ime.shell("cmd", "uimode", "night", "no")


if __name__ == "__main__":
    signal.signal(signal.SIGTERM, signal.default_int_handler)
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("out", type=Path)
    try:
        run(parser.parse_args().out)
    except (RuntimeError, privacy.Failure, confirmed_ui.rotation.Failure) as error:
        sys.exit(f"FAIL M018 — {error}")
    except (Exception, KeyboardInterrupt) as error:
        sys.exit(f"FAIL M018 — {type(error).__name__}")
