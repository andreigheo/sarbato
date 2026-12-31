#!/usr/bin/env python3
"""M036 localQa. Editarea confirmării după o eroare izolată de email, fără server sau capturi."""
from importlib.util import module_from_spec, spec_from_file_location
import os
from pathlib import Path
import select
import signal
import socket
import sys
from time import sleep

sys.dont_write_bytecode = True
from android_profiles import _load

spec = spec_from_file_location("password", Path(__file__).with_name("android-password.py"))
password = module_from_spec(spec)
spec.loader.exec_module(password)
form, ui, rotation = password.form, password.ui, password.rotation
privacy = _load("privacy")
require, shell = ui.require, ui.shell
ADDRESS = "Introdu o adresă completă."
MISMATCH = "Parolele nu coincid."
SHOW = "Arată confirmarea parolei"
HIDE = "Ascunde confirmarea parolei"
INCOMPLETE = rotation.local.EMAIL.partition("@")[0] + "@"
password.IDENTITY = ((form.FIRST, "Test"), (form.LAST, "Mobil"), (form.EMAIL, rotation.local.EMAIL))


def errors(nodes, expected=None):
    messages = [n for n in nodes if n["class"] == "android.widget.TextView"
                and n["text"] in (ADDRESS, MISMATCH, "Introdu o adresă de email validă.")]
    require([n["text"] for n in messages] == ([expected] if expected else []),
            "Eroare inline absentă, prematură sau rămasă după corectare.")
    if expected:
        left, top, right, bottom = ui.bounds(messages[0])
        require(0 <= left < right <= 500 and 0 <= top < bottom <= ui.bottom(nodes),
                "Mesajul inline nu este vizibil.")
    button = ui.find(nodes, "Button", form.SUBMIT)
    require(button and button["enabled"] == ("false" if expected else "true"),
            "Starea butonului de trimitere nu corespunde validării.")


def masked(nodes, label, size):
    field = ui.find(nodes, "EditText", label)
    require(field and field["password"] == "true" and field["text"] in
            {glyph * size for glyph in "•●*"}, "Editor nemascat sau cu lungime incorectă.")
    return field


def address_only():
    nodes = form.open_form()
    # Finish on a different editor so validation must actually move focus.
    password.enter(nodes, form.EMAIL, INCOMPLETE)
    for label, value in password.IDENTITY[:2]:
        password.enter(nodes, label, value)
    nodes = password.full_form()
    form.check_form(nodes)
    require(ui.find(nodes, "EditText", form.EMAIL)["text"] == INCOMPLETE
            and ui.find(nodes, "EditText", form.LAST)["focused"] == "true",
            "Adresă sau focus inițial incorect.")
    for label in (form.PASSWORD, form.CONFIRM):
        masked(nodes, label, 0)
    errors(nodes)
    # The only submit of the scenario. Neither password nor consent is present.
    ui.tap(nodes, "Button", form.SUBMIT)
    nodes = password.full_form()
    errors(nodes, ADDRESS)
    require(ui.find(nodes, "EditText", form.EMAIL)["focused"] == "true",
            "Prima eroare nu a focalizat Email.")
    for label in (form.PASSWORD, form.CONFIRM):
        masked(nodes, label, 0)
    require(ui.find(nodes, "ImageButton", SHOW), "Ochiul confirmării goale a dispărut.")
    shell("input", "keyevent", "KEYCODE_MOVE_END")
    shell("input", "text", "example.test")
    nodes = password.check("email corectat, parole goale", 0, ())
    errors(nodes)
    return nodes


def edit_confirmation(nodes):
    secret = rotation.local.PASSWORD
    size = len(secret)
    password.type_secret(nodes, form.PASSWORD, secret)
    nodes = password.check("cele trei reguli îndeplinite, confirmare neatinsă", size, password.VALID)
    errors(nodes)
    password.type_secret(nodes, form.CONFIRM, secret)
    nodes = password.check("confirmare identică", size, (), size)
    errors(nodes)

    ui.tap(nodes, "ImageButton", SHOW)
    nodes = password.full_form()
    confirm = ui.find(nodes, "EditText", form.CONFIRM)
    require(confirm and confirm["focused"] == "true" and confirm["password"] == "false"
            and confirm["text"] == secret and ui.find(nodes, "ImageButton", HIDE),
            "Confirmarea nu a fost afișată integral sau a pierdut focusul.")
    masked(nodes, form.PASSWORD, size)
    # Keep focus on the revealed field. No second tap on the eye can mask it.
    shell("input", "keyevent", "KEYCODE_MOVE_END", "KEYCODE_X")
    sleep(2)  # Android can briefly reveal the last typed character.
    nodes = password.full_form()
    errors(nodes, MISMATCH)
    masked(nodes, form.PASSWORD, size)
    confirm = masked(nodes, form.CONFIRM, size + 1)
    require(confirm["focused"] == "true" and ui.find(nodes, "ImageButton", "Arată parola")
            and not any(ui.find(nodes, "ImageButton", label) for label in (SHOW, HIDE)),
            "Focus sau controale de vizibilitate incorecte la neconcordanță.")
    password.edit(nodes, form.CONFIRM, "KEYCODE_DEL")
    nodes = password.check("confirmare corectată, ambele parole mascate", size, (), size)
    errors(nodes)
    require(ui.reachable(nodes, ui.find(nodes, "ImageButton", SHOW))
            and not ui.find(nodes, "ImageButton", HIDE), "Ochiul confirmării nu a revenit corect.")


def run():
    require(not os.getenv("ADB_TRACE") and ui.PKG == privacy.local.PKG == rotation.local.PKG
            == "ro.sarbato.mobile.localqa" and ui.SERIAL == privacy.local.SERIAL
            == rotation.local.SERIAL == "emulator-5580", "Este necesar localQa pe Sarbato fără ADB_TRACE.")
    privacy.preflight()
    try:
        # Queue any accidental API connection locally. Never accept or forward it.
        with socket.create_server(("127.0.0.1", 0), backlog=4) as guard, \
                rotation.reverse(guard.getsockname()[1]):
            nodes = address_only()
            require(not select.select([guard], [], [], 0)[0], "Conexiune API la validarea adresei.")
            edit_confirmation(nodes)
            require(not select.select([guard], [], [], .6)[0], "Conexiune API în timpul editării.")
        privacy.offline()
    finally:
        shell("am", "force-stop", ui.PKG)
    print("PASS M036 — eroare izolată de email, M005, remascare automată, eroare inline și "
          "corectare fără trafic API.", flush=True)


if __name__ == "__main__":
    signal.signal(signal.SIGTERM, signal.default_int_handler)
    try:
        run()
    except (RuntimeError, privacy.Failure, rotation.Failure) as error:
        sys.exit(f"FAIL M036 — {error}")
    except (Exception, KeyboardInterrupt) as error:
        sys.exit(f"FAIL M036 — {type(error).__name__}")
