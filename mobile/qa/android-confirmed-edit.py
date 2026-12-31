#!/usr/bin/env python3
"""M008 localQa. Confirmare reală, apoi editare izolată, fără login sau capturi."""
import re
import secrets
import select
import signal
import socket
import sys
from time import sleep
from xml.etree import ElementTree

sys.dont_write_bytecode = True
from android_profiles import _load
from confirmed_ui import ADDRESS, BANNER, REMEMBER, TITLE, intents, local, open_confirmed, qa, rotation

form, roles = _load("errors"), _load("roles")
ui, require = form.ui, rotation.require
EMAIL, PASSWORD = "Email", "Parolă"
LOGIN = "Conectează-te"
EDITED = "x" + ADDRESS
INVALID = EDITED + "1"


def quiet(guard):
    require(not select.select([guard], [], [], .6)[0], "Conexiune API neașteptată după confirmare.")


def check(nodes, address, *, checked=False, secret="", revealed=False):
    fields = rotation.fields(nodes)
    require([n.get("content-desc") for n in fields] == [EMAIL, PASSWORD]
            and fields[0]["text"] == address and ui.find(nodes, "TextView", TITLE),
            "Formularul sau adresa M008 nu corespunde.")
    require(bool(ui.find(nodes, "TextView", BANNER)) == (address == ADDRESS),
            "Bannerul nu corespunde adresei afișate.")
    remember = ui.find(nodes, "CheckBox", REMEMBER)
    require(remember and remember["checked"] == str(checked).lower(),
            "Starea opțiunii de păstrare a sesiunii s-a schimbat.")
    password = fields[1]
    if revealed:
        require(secret and password["password"] == "false" and password["text"] == secret,
                "Afișarea explicită a parolei temporare nu s-a confirmat.")
    else:
        require(password["password"] == "true"
                and password["text"] in {mask * len(secret) for mask in "•●*"},
                "Parola nu are starea goală sau mascată așteptată.")
    eye = "Ascunde parola" if revealed else "Arată parola"
    require(ui.reachable(nodes, ui.find(nodes, "ImageButton", eye)), "Controlul parolei este incorect.")


def temporary(nodes, address, *, checked=False):
    # Independent of the actual registration password. form.enter sends input over stdin.
    secret = "Qa9" + secrets.token_hex(6)
    form.enter(nodes, PASSWORD, secret)
    sleep(1.7)
    nodes = ui.snapshot()
    check(nodes, address, checked=checked, secret=secret)
    return nodes, secret


def home():
    original = rotation.activity()
    nodes, secret = temporary(ui.snapshot(), ADDRESS, checked=True)
    ui.tap(nodes, "ImageButton", "Arată parola")
    try:
        check(ui.snapshot(), ADDRESS, checked=True, secret=secret, revealed=True)
    finally:
        roles.key("HOME")
    require(b"mResumed=false" in local.shell("dumpsys", "activity", roles.ENTRY),
            "M008 nu a trecut în fundal.")
    require(b"Status: ok" in local.shell("am", "start", "-W", *roles.LAUNCH),
            "Revenirea din launcher a eșuat.")
    nodes = ui.snapshot()
    require(rotation.activity() == original, "HOME a înlocuit activitatea.")
    check(nodes, ADDRESS, checked=True, secret=secret)
    print("PASS M008 — afișare explicită, HOME și revenire cu parola nevidă remascată.", flush=True)
    return nodes


def edit_and_recreate(nodes):
    ui.tap(nodes, "EditText", EMAIL)
    ui.shell("input", "keyevent", "KEYCODE_MOVE_HOME", "KEYCODE_X")
    nodes = form.without_keyboard()
    check(nodes, EDITED, checked=True)
    require(ui.find(nodes, "EditText", EMAIL)["focused"] == "true",
            "Editarea adresei a pierdut focusul.")
    ui.tap(nodes, "CheckBox", REMEMBER)
    nodes = ui.snapshot()
    check(nodes, EDITED)
    print("PASS M008 — adresă modificată, focus păstrat, parolă golită și banner ascuns.", flush=True)

    # Put a nonempty password back before recreation to test clearing independently.
    temporary(nodes, EDITED)
    pid, instance = rotation.activity()
    ui.shell("cmd", "uimode", "night", "yes")
    sleep(1.2)
    nodes = ui.snapshot()
    new_pid, new_instance = rotation.activity()
    require(ui.shell("cmd", "uimode", "night").split()[-1] == "yes"
            and pid == new_pid and instance != new_instance, "Recrearea prin temă nu s-a confirmat.")
    check(nodes, EDITED)
    print("PASS M008 — recreare, adresă editată și opțiune debifată păstrate, fără parolă.", flush=True)
    return nodes


def submit_invalid(guard, nodes, target, message):
    other = PASSWORD if target == EMAIL else EMAIL
    require(ui.find(nodes, "EditText", other)["focused"] == "true",
            "Focusul inițial nu permite verificarea transferului.")
    ui.tap(nodes, "Button", LOGIN)
    quiet(guard)
    # Email uses EditText.error in a popup. Login.kt renders the password error
    # inline, so it must be present in the active form itself.
    for _ in range(3):
        if target == PASSWORD:
            app = ui.snapshot()
            check(app, EDITED)
        else:
            data = ui.adb("exec-out", "uiautomator dump --windows /dev/stdout | cat")
            xml = re.search(rb"<displays\b.*?</displays>", data, re.S)
            if not xml:
                sleep(.3)
                continue
            app = [n.attrib for n in ElementTree.fromstring(xml[0]).iter("node")
                   if n.get("package") == local.PKG]
        field = ui.find(app, "EditText", target)
        error = ui.find(app, "TextView", message)
        if field and field["focused"] == "true" and error and error["text"] == message:
            require(field["text"] == (INVALID if target == EMAIL else ""),
                    "Valoarea câmpului s-a schimbat la validare.")
            x, y, right, bottom = ui.bounds(error)
            require(0 <= x < right <= 500 and 0 <= y < bottom <= 1055, "Eroare în afara ecranului.")
            quiet(guard)
            print(f"PASS M008 — focus {target}, {message} Fără conexiune API.", flush=True)
            return
        sleep(.3)
    raise rotation.Failure(f"Focusul și mesajul local nu s-au confirmat pentru {target}.")


def validations(guard, nodes):
    ui.tap(nodes, "EditText", EMAIL)
    ui.shell("input", "keyevent", "KEYCODE_MOVE_END", "KEYCODE_1")
    nodes = form.without_keyboard()
    check(nodes, INVALID)
    nodes, _ = temporary(nodes, INVALID)
    submit_invalid(guard, nodes, EMAIL, "Introdu o adresă de email validă.")

    # The focused email editor still owns the cursor. Removing the invalid suffix
    # must clear the temporary password before the second local validation.
    ui.shell("input", "keyevent", "KEYCODE_MOVE_END", "KEYCODE_DEL")
    nodes = form.without_keyboard()
    check(nodes, EDITED)
    submit_invalid(guard, nodes, PASSWORD, "Introdu parola.")
    form.without_keyboard()
    roles.key("BACK")
    welcome = ui.welcome()
    require(not rotation.fields(welcome) and not ui.find(welcome, "TextView", TITLE),
            "Înapoi nu a închis M008.")
    qa.no_saved_session()
    quiet(guard)
    print("PASS M008 — Înapoi către M002, fără sesiune sau cereri după confirmare.", flush=True)


def run():
    open_confirmed()
    try:
        # Never accept, read or forward a connection. Any attempt fails the test.
        with socket.create_server(("127.0.0.1", 0), backlog=1) as guard, \
                rotation.reverse(guard.getsockname()[1]):
            nodes = edit_and_recreate(home())
            quiet(guard)
            validations(guard, nodes)
    except BaseException:
        local.shell("am", "force-stop", local.PKG)
        raise
    finally:
        ui.shell("cmd", "uimode", "night", "no")
        require(ui.shell("cmd", "uimode", "night").split()[-1] == "no", "Tema nu s-a restaurat.")


if __name__ == "__main__":
    signal.signal(signal.SIGTERM, signal.default_int_handler)
    try:
        run()
    except (rotation.Failure, intents.Failure, local.VerificationError, RuntimeError) as error:
        sys.exit(f"FAIL M008 — {error}")
    except (Exception, KeyboardInterrupt):
        sys.exit("FAIL M008 — probă întreruptă sau infrastructură indisponibilă.")
