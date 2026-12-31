#!/usr/bin/env python3
"""M033 localQa — A → B → A în aceeași instanță, cu pauza inițială a adresei A."""
from importlib.util import module_from_spec, spec_from_file_location
import os
from pathlib import Path
import re
import signal
import socket
import sys
from time import monotonic

sys.dont_write_bytecode = True
spec = spec_from_file_location("reset", Path(__file__).with_name("android-reset-api.py"))
reset = module_from_spec(spec)
spec.loader.exec_module(reset)
membership, login, actions, require = reset.membership, reset.login, reset.actions, reset.require
local, rotation, intents, qa = reset.local, reset.rotation, reset.intents, reset.qa
# The imported module generates a new pair on each run. Never call register().
A, B = reset.ADDRESSES[:2]
stage = "precondiții localQa"


def no_delivery():
    require(not membership.inbox(A) and not membership.inbox(B),
            "Mesaj Mailpit neașteptat pentru una dintre adresele sintetice.")


def send(listener, instance, nodes, address):
    actions.quiet(listener)
    rotation.tap(actions.button(nodes, actions.RESET_SEND))
    actions.exchange(listener, "POST", "auth/" + actions.RESET_ROUTE, 202, {"email": address})
    sent = actions.reset_sent(address, instance)
    no_delivery()
    return sent


def exercise(listener):
    global stage
    stage = "M018 → M032 fără cerere"
    require(b"Status: ok" in local.shell("am", "start", "-S", "-W", *login.roles.LAUNCH),
            "Pornirea localQa a eșuat.")
    rotation.tap(login.welcome())
    nodes, password, _ = actions.form(address="")
    require(not password.get("text") and not any(n.get("text") == actions.BANNER for n in nodes),
            "M018 nu este gol.")
    origin, instance, nodes = actions.open_reset(listener, actions.button(nodes, actions.RESET_OPEN), "")
    local.type_at(*intents.center(rotation.fields(nodes)[0]), A)
    nodes = actions.reset_form(A)
    require(actions.active_entry() == instance, "Instanța M032 s-a schimbat.")

    stage = "A — primul POST 202 și M033"
    started = monotonic()
    sent = send(listener, instance, nodes, A)
    visible = monotonic()
    nodes = actions.back_from_reset_sent(listener, sent, A, instance)

    stage = "B — al doilea POST 202 și M033"
    nodes = reset.next_address(nodes, instance, A, B)
    sent = send(listener, instance, nodes, B)
    nodes = actions.back_from_reset_sent(listener, sent, B, instance, system=True)

    stage = "A — revenire în pauza inițială, fără al treilea POST"
    # B differs only by its first letter. Remove exactly that prefix in M032.
    rotation.tap(rotation.fields(nodes)[0])
    local.shell("input", "keyevent", "KEYCODE_MOVE_HOME", "KEYCODE_FORWARD_DEL")
    nodes = actions.reset_form(A)
    require(actions.active_entry() == instance, "Activitatea s-a schimbat la revenirea la A.")
    actions.quiet(listener)
    # No more accept() calls. The helper submits A again, checks M033 and the
    # resend dialog against A's original time window, then returns to M032.
    nodes = actions.reset_pause(listener, nodes, A, instance, started, visible)
    stage = "revenire la M018 cu A, fără sesiune sau livrare"
    actions.return_from_reset(listener, origin, instance, nodes, A, remember=True, confirmed=False)
    no_delivery()
    actions.quiet(listener)


def run():
    global stage
    require(not os.getenv("ADB_TRACE") and local.PKG == "ro.sarbato.mobile.localqa"
            and local.SERIAL == "emulator-5580" and actions.rotation is rotation is qa.rotation
            and B == "b" + A and all(re.fullmatch(r"[a-z0-9]+@qa\.test", email) for email in (A, B))
            and float(local.shell("settings", "get", "system", "font_scale")) == 1,
            "Configurație localQa sau identități incorecte.")
    stage = "NestJS privat și profil Sarbato"
    with membership.private_api():
        host, port = rotation.API
        require(host == "127.0.0.1" and port != 4000 and membership.api._BASE == f"http://{host}:{port}/api/v1",
                "Instanța NestJS izolată nu este confirmată.")
        rotation.preflight()
        qa.no_saved_session()
        no_delivery()
        with socket.create_server(("127.0.0.1", 0), backlog=4) as listener, \
                rotation.reverse(listener.getsockname()[1]):
            listener.settimeout(12)
            try:
                exercise(listener)
            finally:
                login.stop_localqa()
            actions.quiet(listener)
    qa.no_saved_session()
    no_delivery()
    print("PASS M033 — A → B → A în mai puțin de 60 s, exact două POST 202, "
          "mesaje neutre, pauza inițială a adresei A păstrată, fără sesiune sau livrare.")


if __name__ == "__main__":
    if len(sys.argv) != 1:
        sys.exit("Utilizare — python3 -B mobile/qa/android-reset-alternate.py")
    signal.signal(signal.SIGTERM, signal.default_int_handler)
    try:
        run()
    except (Exception, KeyboardInterrupt, SystemExit) as error:
        sys.exit(f"FAIL M033 — {stage} ({type(error).__name__})")
