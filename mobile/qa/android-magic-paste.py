#!/usr/bin/env python3
"""M030 localQa · clipboard sintetic, confirmare manuală și refuz real NestJS."""
from importlib.util import module_from_spec, spec_from_file_location
import os
from pathlib import Path
import re
import secrets
import signal
import socket
import sys
from time import sleep

sys.dont_write_bytecode = True
spec = spec_from_file_location("exchange", Path(__file__).with_name("android-magic-exchange.py"))
exchange = module_from_spec(spec)
spec.loader.exec_module(exchange)
membership, login, actions, qa = exchange.membership, exchange.login, exchange.actions, exchange.qa
local, rotation, intents, require = exchange.local, exchange.rotation, exchange.intents, exchange.require
share = exchange.share
SENDER = share.PKG + "/ro.sarbato.mobile.ShareTestActivity"
PASTE = "Lipește linkul"
NOTICE = "Copiază linkul de conectare din email, apoi apasă din nou «Lipește linkul»."
# Public test pattern made independently by ShareTestActivity, never a delivered credential.
MARKER = "M030paste_" + "Xa7-" * 8 + "Q"
stage = "precondiții"


def private_screen(nodes):
    require(not rotation.fields(nodes) and not any(
        MARKER in value or "?token=" in value for node in nodes for value in node.attrib.values()),
        "Date expuse în interfață.")


def clipboard(mode):
    # No -S, URI, data, broadcast or host clipboard. Keep the M030 instance underneath.
    require(mode in {"empty", "valid", "invalid", "other", "clear-valid", "clear-invalid", "clear-other",
                     "negative", "exponent", "clear-negative", "clear-exponent"},
            "Caz clipboard necunoscut.")
    require(b"Status: ok" in local.shell("am", "start", "-W", "-n", SENDER, "--es", "m030", mode),
            "Expeditorul localQa nu a pornit.")
    for _ in range(5):
        nodes = rotation.snapshot()
        controls = [n for n in nodes if n.get("class") == "android.widget.Button"
                    and n.get("text") in ("M030 OK", "M030 STOP")]
        if controls:
            control, = controls
            private_screen(nodes)
            require(b"mResumed=true" in local.shell("dumpsys", "activity", SENDER),
                    "Expeditorul nu este în prim-plan.")
            rotation.tap(control)
            require(control.get("text") == "M030 OK", "Clipboard ocupat sau operație refuzată.")
            return
        sleep(.2)
    raise rotation.Failure("Operație clipboard neconfirmată.")


def request(listener, address):
    require(b"Status: ok" in local.shell("am", "start", "-S", "-W", *login.roles.LAUNCH),
            "Pornire localQa eșuată.")
    rotation.tap(login.welcome())
    _, nodes = intents.wait_for(local, "TextView", login.TITLE)
    _, form = actions.open_magic(listener, actions.button(nodes, actions.MAGIC_OPEN), "")
    field, = rotation.fields(form)
    local.type_at(*intents.center(field), address)
    instance = actions.active_entry()
    send = actions.button(actions.magic_form(address), actions.MAGIC_SEND)
    actions.quiet(listener)
    rotation.tap(send)
    result = qa.exchange(listener, "magic-link-requests", {"email": address}, 202)
    require(result["data"]["accepted"] is True, "Solicitarea M029 nu a fost acceptată.")
    private_screen(actions.magic_sent(address, instance))
    actions.quiet(listener)
    return instance


def paste(listener, address, instance):
    nodes = actions.magic_sent(address, instance)
    private_screen(nodes)
    actions.quiet(listener)
    rotation.tap(actions.button(nodes, PASTE))


def reject(listener, address, instance):
    paste(listener, address, instance)
    _, nodes = intents.wait_for(local, "TextView", NOTICE)
    private_screen(nodes)
    require(actions.active_entry() == instance and not any(n.get("text") == actions.LOGIN for n in nodes),
            "Conținut neacceptat trimis spre confirmare.")
    actions.quiet(listener)
    rotation.tap(actions.button(nodes, "Am înțeles"))
    private_screen(actions.magic_sent(address, instance))
    actions.quiet(listener)


def confirm(listener, address, instance):
    global stage
    for submit in (False, True):
        stage = "confirmare explicită" if submit else "anulare fără schimb"
        paste(listener, address, instance)
        button, nodes = intents.wait_for(local, "Button", actions.LOGIN)
        private_screen(nodes)
        check, = [n for n in nodes if n.get("class") == "android.widget.CheckBox"]
        require(b"mResumed=true" in local.shell("dumpsys", "activity", share.TARGET)
                and any(n.get("text") == actions.MAGIC_TITLE for n in nodes)
                and check.get("text", "").strip() == actions.REMEMBER and check.get("checked") == "false"
                and button.get("clickable") == "true", "Confirmare MAGIC incorectă.")
        qa.no_saved_session()
        share.check_history(MARKER)
        actions.quiet(listener)
        if not submit:
            rotation.tap(actions.button(nodes, "Înapoi"))
            private_screen(actions.magic_sent(address, instance))
            actions.quiet(listener)
            continue
        rotation.tap(button)
        stage = "un singur schimb refuzat de NestJS"
        problem = qa.exchange(listener, exchange.EXCHANGE, {"token": MARKER}, 400)
        require(problem.get("code") == "TOKEN_INVALID", "Răspuns de schimb incorect.")
        _, nodes = intents.wait_for(local, "TextView", exchange.INVALID, timeout=20)
        private_screen(nodes)
        require(b"mResumed=true" in local.shell("dumpsys", "activity", share.TARGET)
                and actions.button(nodes, actions.LOGIN).get("enabled") == "false",
                "Eroarea nu a închis posibilitatea de reutilizare.")
        qa.no_saved_session()
        actions.quiet(listener)
        rotation.tap(actions.button(nodes, "Înapoi"))
        private_screen(actions.magic_sent(address, instance))
        actions.quiet(listener)


def exercise(listener, address):
    global stage
    stage = "cerere neutră pentru adresa sintetică"
    instance = request(listener, address)
    stage = "clipboard gol obligatoriu, păstrarea oricărui conținut străin"
    clipboard("empty")
    reject(listener, address, instance)
    for mode in ("invalid", "other", "valid"):
        stage = "clipboard sintetic " + mode
        try:
            clipboard(mode)
            if mode == "valid":
                confirm(listener, address, instance)
            else:
                reject(listener, address, instance)
        finally:
            previous = stage
            stage = "curățarea exclusivă a marcajului " + mode
            clipboard("clear-" + mode)
            stage = previous
        private_screen(actions.magic_sent(address, instance))
        actions.quiet(listener)
        share.check_history(MARKER)
    stage = "clipboard gol după curățare"
    clipboard("empty")
    reject(listener, address, instance)
    qa.no_saved_session()
    actions.quiet(listener)


def run():
    require(not os.getenv("ADB_TRACE") and local.PKG == share.PKG == "ro.sarbato.mobile.localqa"
            and local.SERIAL == share.local.SERIAL == "emulator-5580"
            and actions.rotation is qa.rotation is rotation and re.fullmatch(r"[a-zA-Z0-9_-]{43}", MARKER),
            "Țintă localQa incorectă.")
    address = "p" + secrets.token_hex(3) + "@qa.test"
    with membership.private_api():
        rotation.preflight()
        qa.no_saved_session()
        require(rotation.API[0] == "127.0.0.1" and rotation.API[1] != 4000 and not membership.inbox(address),
                "API privată sau adresă sintetică indisponibilă.")
        share.check_history(MARKER)
        with socket.create_server(("127.0.0.1", 0), backlog=4) as listener, \
                rotation.reverse(listener.getsockname()[1]):
            listener.settimeout(12)
            try:
                exercise(listener, address)
            finally:
                login.stop_localqa()
                share.check_history(MARKER)
            actions.quiet(listener)
        qa.no_saved_session()
        require(not membership.inbox(address), "Livrare Mailpit neașteptată.")
    print("PASS M030 · clipboard gol, link incorect și verificare email refuzate local, "
          "anulare fără cerere, un schimb explicit 400 TOKEN_INVALID, fără sesiune sau livrare, clipboard gol.")


if __name__ == "__main__":
    if len(sys.argv) != 1:
        sys.exit("Utilizare — python3 -B mobile/qa/android-magic-paste.py")
    signal.signal(signal.SIGTERM, signal.default_int_handler)
    try:
        run()
    except (Exception, KeyboardInterrupt, SystemExit) as exc:
        # Never log a URL, the tree, an address, a response, or exception text.
        sys.exit(f"FAIL M030 · {stage} ({type(exc).__name__})")
