#!/usr/bin/env python3
"""M018 localQa — resetare, M029 și parolă incorectă, fără conectare reușită."""
from contextlib import redirect_stdout
from importlib.util import module_from_spec, spec_from_file_location
from pathlib import Path
import signal
import socket
import sys

sys.dont_write_bytecode = True
spec = spec_from_file_location("login", Path(__file__).with_name("android-login-actions.py"))
login = module_from_spec(spec)
spec.loader.exec_module(login)
actions, persistence, require = login.actions, login.persistence, login.require
local, rotation, intents = login.local, login.rotation, login.intents
RESET = actions.RESET_OPEN
MAGIC = actions.MAGIC_OPEN


def empty_to_magic(session):
    _, nodes = intents.wait_for(local, "TextView", login.TITLE)
    fields = rotation.fields(nodes)
    require([n.get("content-desc") for n in fields] == ["Email", "Parolă"]
            and all(n.get("enabled") == "true" and not n.get("text") for n in fields)
            and fields[1].get("password") == "true" and actions.button(nodes, login.SIGNUP).get("enabled") == "true"
            and all(n.get("text") != local.CONFIRMED for n in nodes), "M018 trebuie să pornească gol.")
    login.qa.no_saved_session()
    origin, nodes = actions.open_magic(session, actions.button(nodes, MAGIC), "")
    local.type_at(*intents.center(rotation.fields(nodes)[0]), local.EMAIL)
    actions.return_from_magic(session, origin, confirmed=False)
    print("PASS M018 → M029 fără adresă, Folosește parola întoarce adresa introdusă, zero cereri.",
          flush=True)


def ordinary_form():
    nodes, _, _ = actions.form()
    require(all(n.get("text") != local.CONFIRMED for n in nodes)
            and all(actions.button(nodes, label).get("enabled") == "true"
                    for label in (login.SIGNUP, RESET, MAGIC, actions.LOGIN)),
            "Formularul M018 fără banner sau acțiunile sale nu sunt disponibile.")


def request_mail(session, previous, label, route, subject):
    ordinary_form()
    # The shared helper prints an M008 result. Report only the tested M018 screen.
    with redirect_stdout(None):
        current = actions.request_mail(session, previous, label, route, subject, check_reset_pause=label == RESET)
    step = ("M018 → M029 → M030 → M029 → M018, Înapoi, Schimbă adresa și Folosește parola"
            if label == MAGIC else "M018 → M032 → M033, săgeată, aceeași adresă în pauză fără alt POST, "
            "dialog cu timpul rămas, Înapoi din sistem → M032 → M018, parolă goală și memorare păstrată")
    print(f"PASS {step} — {label} — un POST 202, accepted=true și un singur email în Mailpit.",
          flush=True)
    return current


def run():
    # Only prepare a fresh confirmed recipient here. All three actions follow a cold launch.
    login.open_confirmed()
    initial = actions.deliveries()
    require(len(initial) == 1 and initial.keys() == local.delivery_ids() and not persistence.preference(),
            "Contul sintetic nu are starea inițială așteptată.")
    with socket.create_server(("127.0.0.1", 0), backlog=4) as listener, \
            rotation.reverse(listener.getsockname()[1]):
        listener.settimeout(15)
        session = persistence.Session(listener)
        try:
            login.cold_login(session)
            empty_to_magic(session)
            reset = request_mail(session, initial, RESET, actions.RESET_ROUTE, actions.RESET)
            both = request_mail(session, reset, MAGIC, "magic-link-requests", actions.MAGIC)
            ordinary_form()
            actions.login(session, local.PASSWORD + "X", remember=True, status=401)
            actions.invalid_credentials(session, remember=True, length=len(local.PASSWORD) + 1, edit_email=True)
            ordinary_form()
            actions.quiet(session)
            require(len(both) == 3 and actions.deliveries() == both,
                    "Livrări Mailpit neașteptate după refuzul conectării.")
            login.qa.no_saved_session()
            require(not session.cookie and not persistence.preference(), "Sesiune neașteptată după refuz.")
            actions.quiet(session)
        finally:
            # Only a server regression could have issued a session for these requests.
            if session.cookie:
                try:
                    login.stop_localqa()
                finally:
                    persistence.cleanup(session, None)
    print("PASS M018 → M038 — 401 INVALID_CREDENTIALS, revenire prin editarea adresei, "
          "fără sesiune sau cerere suplimentară.")


if __name__ == "__main__":
    if len(sys.argv) != 1:
        sys.exit("Utilizare — python3 mobile/qa/android-login-requests.py")
    signal.signal(signal.SIGTERM, signal.default_int_handler)
    try:
        run()
    except (rotation.Failure, intents.Failure, local.VerificationError) as error:
        sys.exit(f"FAIL M018 — {error}")
    except (Exception, KeyboardInterrupt) as error:
        sys.exit(f"FAIL M018 — {type(error).__name__}")
