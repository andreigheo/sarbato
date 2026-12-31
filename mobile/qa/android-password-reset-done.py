#!/usr/bin/env python3
"""M034 localQa — Gata în Gboard, un POST real 400 și revenire la M032 gol."""
from importlib.util import module_from_spec, spec_from_file_location
from pathlib import Path
import re
import secrets
import signal
import sys
from time import sleep

sys.dont_write_bytecode = True
from android_profiles import _access

spec = spec_from_file_location("reset", Path(__file__).with_name("android-password-reset-api.py"))
reset = module_from_spec(spec)
spec.loader.exec_module(reset)
keyboard = reset.membership.recheck.load("android-login-keyboard-errors")
settings = keyboard.login.draft
ime, full = keyboard.ime, keyboard.keyboard.FULL
local, rotation, qa, require = reset.local, reset.rotation, reset.qa, reset.require
stage = "precondiții localQa"


def press_done(listener, token, password):
    size = len(password)
    nodes = rotation.snapshot()
    fields, _ = reset._form(nodes, (size, size), True)
    require(ime.bottom([n.attrib for n in nodes]) == full == 1025
            and fields[1].get("focused") == "true", "Confirmarea nu este pregătită pentru Gboard.")
    with settings.setting("secure", ime.SETTING, "1"):
        sleep(.5)
        if not 0 < ime.ime_top() < full - ime.TARGET:
            ime.tap(ime.snapshot(), "EditText", reset.FIELDS[1])
        ime.wait_for_ime(full)
        nodes = ime.focused(reset.FIELDS[1], full)
        field = ime.find(nodes, "EditText", reset.FIELDS[1])
        require(field["password"] == "true" and field["text"] in {c * size for c in "•●*"},
                "Confirmarea nu a rămas mascată.")
        state = ime.ime(True)
        number = r"(0x[0-9a-fA-F]+|\d+)"
        for block in state.split("imeOptions=")[1:]:
            options = re.match(number, block)
            editor = re.search(r"\bfieldId=" + number, block)
            package = re.search(r"\bpackageName=(\S+)", block)
            if options and editor and package and package[1] == local.PKG and int(editor[1], 0) == 342:
                require(settings.GBOARD in state and int(options[1], 0) & 255 == 6,
                        "Gboard nu oferă Gata pentru confirmare.")
                break
        else:
            raise rotation.Failure("EditorInfo indisponibil pentru confirmarea 342.")
        # Același buton fizic din Gboard ca în M019. Helperul verifică geometria și lipsa traficului.
        keyboard.tap_key(listener, nodes)
        # Gboard rămâne permis până când aplicația închide ea însăși tastatura.
        return refusal(listener, token, password)


def refusal(listener, token, password):
    global stage
    stage = "POST unic 400 TOKEN_INVALID"
    # submit_reset și _Pending ating butonul formularului. Aici doar observăm schimbul HTTP.
    problem = qa.exchange(listener, "password-resets", {"token": token, "password": password}, 400)
    require(problem.get("status") == 400 and problem.get("code") == "TOKEN_INVALID",
            "Refuzul tokenului neemis nu corespunde contractului.")
    qa.quiet(listener)
    again, nodes = reset.intents.wait_for(local, "Button", reset.AGAIN)
    require(again.get("text") == reset.AGAIN and again.get("clickable") == "true"
            and not rotation.fields(nodes) and not any(n.get("text") == reset.SUCCESS for n in nodes)
            and any(n.get("class") == "android.widget.TextView" and n.get("text") == reset.INVALID for n in nodes),
            "Mesaj sau acțiune de recuperare incorectă.")
    ime.ime(False)
    qa.no_saved_session()
    qa.quiet(listener)
    return again


def exercise(listener):
    global stage
    stage = "M034 cu link sintetic neemis"
    token = secrets.token_urlsafe(32)
    link = reset.share.ORIGIN + "/reset-password?token=" + token
    nodes = reset.open_reset(listener, link)
    stage = "două parole valide, identice și mascate"
    _, password = reset.fill_reset(listener, nodes)
    stage = "Gboard pe confirmare și Gata"
    again = press_done(listener, token, password)
    stage = "Cere un link nou → M032 gol"
    rotation.tap(again)
    form = reset.actions.reset_form("")
    reset.actions.active_entry(editor_id=321)
    require(not any(n.get("text") in (reset.INVALID, reset.SUCCESS, reset.AGAIN) for n in form),
            "Stare reziduală în M032.")
    qa.quiet(listener)
    qa.no_saved_session()
    reset.share.check_history(token)
    reset.share.check_history(password)
    qa.quiet(listener)


def run():
    require(ime.PKG == local.PKG == _access.PKG and ime.SERIAL == local.SERIAL == _access.SERIAL,
            "Ținte Android diferite.")
    with reset.private_relay() as listener:
        require(_access.get("secure", "default_input_method").startswith(settings.GBOARD)
                and _access.get("secure", ime.SETTING) == "0", "Sunt necesare Gboard și tastatura fizică.")
        with settings.setting("system", "show_password", "0"):
            exercise(listener)
    print("PASS M034 — Gata în Gboard pe editorul 342, un POST 400 TOKEN_INVALID, "
          "Cere un link nou → M032 gol, fără retrimitere sau sesiune.")


if __name__ == "__main__":
    if len(sys.argv) != 1:
        sys.exit("Utilizare — python3 -B mobile/qa/android-password-reset-done.py")
    signal.signal(signal.SIGTERM, signal.default_int_handler)
    try:
        run()
    except (Exception, KeyboardInterrupt, SystemExit) as error:
        sys.exit(f"FAIL M034 — {stage} ({type(error).__name__})")
