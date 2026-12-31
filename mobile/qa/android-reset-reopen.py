#!/usr/bin/env python3
"""M033 localQa — pauza aceleiași adrese după închiderea și redeschiderea M032."""
from importlib.util import module_from_spec, spec_from_file_location
import os
from pathlib import Path
import re
import signal
import socket
import sys
from time import monotonic

sys.dont_write_bytecode = True
spec = spec_from_file_location("resume", Path(__file__).with_name("android-reset-resume.py"))
resume = module_from_spec(spec)
spec.loader.exec_module(resume)
membership, actions, login, qa = resume.membership, resume.actions, resume.login, resume.qa
local, rotation, require, ADDRESS = resume.local, resume.rotation, resume.require, resume.ADDRESS
stage = "precondiții localQa"


def exercise(listener):
    global stage
    stage = "M018 → prima instanță M032"
    require(b"Status: ok" in local.shell("am", "start", "-S", "-W", *login.roles.LAUNCH),
            "Pornirea localQa a eșuat.")
    rotation.tap(login.welcome())
    nodes, password, _ = actions.form(address="")
    require(not password.get("text") and not any(n.get("text") == actions.BANNER for n in nodes),
            "M018 nu este gol.")
    origin, first, form = actions.open_reset(listener, actions.button(nodes, actions.RESET_OPEN), "")
    local.type_at(*qa.intents.center(rotation.fields(form)[0]), ADDRESS)
    form = actions.reset_form(ADDRESS)
    require(actions.active_entry(editor_id=321) == first, "Prima instanță M032 s-a schimbat.")

    stage = "destinatar absent, POST 202 și M033"
    resume.absent()
    actions.quiet(listener)
    rotation.tap(actions.button(form, actions.RESET_SEND))
    actions.exchange(listener, "POST", "auth/" + actions.RESET_ROUTE, 202, {"email": ADDRESS})
    accepted = monotonic()
    sent = actions.reset_sent(ADDRESS, first)

    # După acest 202 nu mai acceptăm conexiuni. Orice cerere rămâne detectabilă pe listener.
    stage = "M033 → M032 → Înapoi la conectare"
    form = actions.back_from_reset_sent(listener, sent, ADDRESS, first)
    actions.return_from_reset(listener, origin, first, form, ADDRESS, remember=True, confirmed=False)
    stage = "M018 → a doua instanță M032 cu adresa păstrată"
    nodes, _, _ = actions.form(address=ADDRESS)
    caller, second, form = actions.open_reset(listener, actions.button(nodes, actions.RESET_OPEN), ADDRESS)
    require(caller == origin and second != first, "M032 nu s-a redeschis din același M018.")

    stage = "M033 fără al doilea POST în pauza inițială"
    require(monotonic() - accepted < 55, "Timp insuficient pentru verificarea pauzei.")
    rotation.tap(actions.button(form, actions.RESET_SEND))
    actions.quiet(listener)
    sent = actions.reset_sent(ADDRESS, second)
    stage = "termenul inițial la Retrimite linkul"
    resume.check_pause(listener, sent, second, accepted)
    actions.quiet(listener)


def run():
    global stage
    require(not os.getenv("ADB_TRACE") and local.PKG == "ro.sarbato.mobile.localqa"
            and local.SERIAL == "emulator-5580" and actions.rotation is membership.rotation is rotation
            and re.fullmatch(r"r[0-9a-f]{12}@qa\.test", ADDRESS)
            and float(local.shell("settings", "get", "system", "font_scale")) == 1,
            "Configurație localQa incorectă.")
    stage = "NestJS privat și profil Sarbato"
    with membership.private_api():
        host, port = rotation.API
        require(host == "127.0.0.1" and port != 4000 and membership.api._BASE == f"http://{host}:{port}/api/v1",
                "Instanța NestJS izolată nu este confirmată.")
        rotation.preflight()
        qa.no_saved_session()
        with socket.create_server(("127.0.0.1", 0), backlog=4) as listener, \
                rotation.reverse(listener.getsockname()[1]):
            listener.settimeout(12)
            try:
                exercise(listener)
            finally:
                login.stop_localqa()
            actions.quiet(listener)
        stage = "absența livrării și a sesiunii"
        resume.absent()
        qa.no_saved_session()
    print("PASS M033 — două instanțe M032, un singur POST 202, pauza inițială păstrată "
          "după revenirea prin M018, fără livrare sau sesiune.")


if __name__ == "__main__":
    if len(sys.argv) != 1:
        sys.exit("Utilizare — python3 -B mobile/qa/android-reset-reopen.py")
    signal.signal(signal.SIGTERM, signal.default_int_handler)
    try:
        run()
    except (Exception, KeyboardInterrupt, SystemExit) as error:
        sys.exit(f"FAIL M033 — {stage} ({type(error).__name__})")
