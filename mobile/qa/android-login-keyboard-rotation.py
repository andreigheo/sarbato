#!/usr/bin/env python3
"""M019 localQa — recreare cu parola dezvăluită și Gboard activ, strict offline."""
from importlib.util import module_from_spec, spec_from_file_location
import os
from pathlib import Path
import secrets
import signal
import string
import sys
from time import sleep

sys.dont_write_bytecode = True
spec = spec_from_file_location("keyboard", Path(__file__).with_name("android-login-keyboard.py"))
keyboard = module_from_spec(spec)
spec.loader.exec_module(keyboard)
login, layout, draft = keyboard.login, keyboard.layout, keyboard.draft
ui, ime, roles = keyboard.ui, keyboard.ime, keyboard.roles
rotation, require = keyboard.rotation, keyboard.require
EMAIL, PASSWORD, EYE = keyboard.EMAIL, keyboard.PASSWORD, keyboard.EYE
stage = "precondiții"


def reveal():
    global stage
    stage = "M002 → M018"
    require("Status: ok" in ime.shell("am", "start", "-S", "-W", *roles.LAUNCH), "Pornire eșuată.")
    sleep(1.7)
    roles.click(login.control(ime.welcome(), "Button", ui.LOGIN))
    scroll, initial = layout.reference()
    full = ui.bounds(scroll)[3]
    require(full == keyboard.FULL, "Înălțime inițială incorectă.")
    original = rotation.activity()
    stage = "Gboard și Următor"
    roles.click(initial[EMAIL])
    ime.wait_for_ime(full)
    keyboard.editor(keyboard.form(original, filled=False, address=""), EMAIL)
    keyboard.enter(login.ADDRESS)
    keyboard.editor(keyboard.form(original, filled=False), EMAIL)
    ime.shell("input", "tap", "460", str(full - 36))
    sleep(.7)
    stage = "mascare și dezvăluire cu Gboard"
    keyboard.editor(keyboard.form(original, filled=False), PASSWORD)
    secret = "".join(secrets.choice(string.ascii_letters + string.digits) for _ in range(11))
    keyboard.enter(secret)
    sleep(1.7)
    nodes = keyboard.form(original)
    keyboard.editor(nodes, PASSWORD)
    ime.tap(nodes, "ImageButton", EYE)
    shown = ime.focused(PASSWORD, full)
    field = login.control(shown, "EditText", PASSWORD)
    eye = login.control(shown, "ImageButton", "Ascunde parola")
    require(field["password"] == "false" and field["text"] == secret and ime.reachable(shown, eye)
            and rotation.activity() == original and layout.GBOARD in ime.ime(True)
            and 0 < ime.ime_top() == ime.bottom(shown) < full - ime.TARGET,
            "Dezvăluirea cu Gboard activ nu s-a confirmat.")
    return original


def recreated(previous):
    current = rotation.activity()
    require(current[0] == previous[0] and current[1] != previous[1],
            "Nu s-a confirmat o instanță nouă EntryActivity în același proces.")
    return current


def landscape(original):
    current = recreated(original)
    # La 200% cele două câmpuri pot fi în zone diferite. Doar derulări pe
    # margine, fără a muta focusul, a atinge ochiul sau a rescrie adresa.
    draft.seek("ImageButton", "Înapoi", up=True)
    _, email = draft.seek("EditText", EMAIL)
    require(email["text"] == login.ADDRESS and email["password"] == "false",
            "Adresa nu a fost păstrată în peisaj.")
    nodes, password = draft.seek("EditText", PASSWORD)
    eye = login.control(nodes, "ImageButton", EYE)
    require(password["password"] == "true" and not password["text"]
            and ui.reachable(eye, ui.bounds(ui.find(nodes, "ScrollView")))
            and rotation.activity() == current, "Editorul recreat nu este gol și protejat în peisaj.")
    return current


def run():
    global stage
    require(not os.getenv("ADB_TRACE") and ui.PKG == "ro.sarbato.mobile.localqa"
            and ui.SERIAL == "emulator-5580", "Trasare activă sau țintă greșită.")
    keyboard.privacy.preflight()
    login.qa.no_saved_session()
    require(ui.display() == draft.BASE and not layout._access.bound()
            and layout._access.get("secure", "default_input_method").startswith(layout.GBOARD),
            "Profil inițial sau tastatură incorectă.")
    with draft.setting("system", "show_password", "0"), draft.setting("secure", ime.SETTING, "1"):
        try:
            original = reveal()
            stage = "recreare în peisaj"
            with layout.profile("landscape"):
                rotated = landscape(original)
                stage = "revenire la profilul inițial"
            require(ui.display() == draft.BASE, "Profilul inițial nu a fost restaurat.")
            restored = recreated(rotated)
            require(restored != original, "Instanța inițială a fost reutilizată.")
            keyboard.form(restored, filled=False)
            keyboard.privacy.offline()
            login.qa.no_saved_session()
        finally:
            ime.shell("am", "force-stop", ui.PKG)
    print("PASS M019 — dezvăluire cu Gboard, recreare în peisaj și la revenire, "
          "adresă păstrată, parolă goală și mascată, profil și setări restaurate.")


if __name__ == "__main__":
    if len(sys.argv) != 1:
        sys.exit("Utilizare — python3 -B mobile/qa/android-login-keyboard-rotation.py")
    signal.signal(signal.SIGTERM, signal.default_int_handler)
    try:
        run()
    except (Exception, KeyboardInterrupt) as error:
        # Nici mesajul excepției, nici arborele cu editorul dezvăluit nu ajung în jurnal.
        sys.exit(f"FAIL M019 — {stage} — {type(error).__name__}")
