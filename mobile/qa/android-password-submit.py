#!/usr/bin/env python3
"""M005 localQa — Gata pe Gboard și validarea confirmării, fără rețea sau capturi."""
from importlib.util import module_from_spec, spec_from_file_location
from pathlib import Path
import re
import secrets
import signal
import string
import sys
from time import sleep
from xml.etree import ElementTree

sys.dont_write_bytecode = True
spec = spec_from_file_location("password", Path(__file__).with_name("android-password.py"))
password = module_from_spec(spec)
spec.loader.exec_module(password)
form, ui = password.form, password.ui
shell, require = ui.shell, ui.require
GBOARD = "com.google.android.inputmethod.latin/"
ERROR = "Folosește 8–128 caractere, litere mici, mari și o cifră."


def expect_password_error():
    # EditText.error este o fereastră separată. Cu Gboard deschis, butonul
    # dezactivat poate fi în afara zonei vizibile cerute de form.check_form.
    for _ in range(3):
        sleep(.4)
        data = ui.adb("exec-out", "uiautomator dump --windows /dev/stdout | cat")
        xml = re.search(rb"<displays\b.*?</displays>", data, re.S)
        if not xml:
            continue
        nodes = [n.attrib for n in ElementTree.fromstring(xml[0]).iter("node")
                 if n.get("package") == ui.PKG]
        require(not any(n["text"].startswith(("Am primit codul", "Nu am putut confirma rezultatul",
                                              "Se creează contul")) for n in nodes),
                "A apărut dialogul offline sau a început înregistrarea.")
        field = ui.find(nodes, "EditText", form.PASSWORD)
        error = ui.find(nodes, "TextView", ERROR)
        if field and field["focused"] == field["password"] == "true" and error:
            x, y, right, bottom = ui.bounds(error)
            require(error["text"] == ERROR and 0 <= x < right <= 500 and 0 <= y < bottom <= 1055,
                    "Mesajul parolei nu este vizibil integral.")
            return
    raise RuntimeError("După Gata nu s-au confirmat focusul pe Parolă și mesajul exact.")


def invalid_done():
    nodes = form.open_form()
    # Modul încărcat local. Folosim date sintetice și pentru verificarea câmpurilor.
    password.IDENTITY = ((form.FIRST, "Test"), (form.LAST, "Mobil"), (form.EMAIL, "qa@example.test"))
    for label, value in password.IDENTITY:
        password.enter(nodes, label, value)
    secret = secrets.choice(string.ascii_uppercase) + "".join(
        secrets.choice(string.ascii_lowercase) for _ in range(9))
    password.type_secret(nodes, form.PASSWORD, secret)
    password.type_secret(password.full_form(), form.CONFIRM, secret)
    del secret
    nodes = password.check("confirmare identică, fără cifră", 10,
                           (password.MET, password.MET, password.MISSING), 10)
    full = ui.bottom(nodes)
    shell("settings", "put", "secure", ui.SETTING, "1")
    require(shell("settings", "get", "secure", ui.SETTING) == "1", "Activare IME eșuată.")
    sleep(.5)
    if not 0 < ui.ime_top() < full - ui.TARGET:
        ui.tap(password.layout.snapshot(), "EditText", form.CONFIRM)
    ui.wait_for_ime(full)
    focused = ui.focused(form.CONFIRM, full)
    state = ui.ime(True)
    require(GBOARD in state and ui.bottom(focused) == ui.ime_top(),
            "Gboard nu este andocat pe confirmare.")
    ui.check_action(form.CONFIRM, state)
    form.no_reverse()
    # Aceeași tastă Gata ca în android-registration-ime.empty_done.
    shell("input", "tap", "460", str(full - 36))
    expect_password_error()
    print(f"PASS M005 — Gata, focus Parolă, fără dialog offline — {ERROR}", flush=True)


def main():
    form.preflight()
    require(shell("settings", "get", "secure", "default_input_method").startswith(GBOARD),
            "Este necesar Gboard.")
    case = form.CASES[-1]
    require(case[2].endswith(".test") and case[3:] == (form.CONFIRM, "Parolele nu coincid."),
            "Ultimul caz M003 nu mai verifică neconcordanța pe o adresă sintetică.")
    saved = shell("settings", "get", "secure", ui.SETTING)
    require(saved == "0", "Este necesară tastatura fizică la pornire.")
    try:
        try:
            invalid_done()
        finally:
            shell("settings", "put", "secure", ui.SETTING, saved)
            require(shell("settings", "get", "secure", ui.SETTING) == saved,
                    "Setarea tastaturii nu a fost restaurată.")
        # Doar în această instanță a helperului, acceptăm bara Gboard la y=1025.
        form.without_keyboard = password.full_form
        form.exercise(*case)
    finally:
        shell("am", "force-stop", ui.PKG)


if __name__ == "__main__":
    signal.signal(signal.SIGTERM, signal.default_int_handler)
    try:
        main()
    except RuntimeError as error:
        sys.exit(f"FAIL M005 — {error}")
    except (Exception, KeyboardInterrupt):
        sys.exit("FAIL M005 — test întrerupt sau infrastructură Android indisponibilă.")
