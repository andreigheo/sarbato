#!/usr/bin/env python3
"""M018 localQa — login fără memorare, /me întrerupt, M041 și logout real."""
from concurrent.futures import ThreadPoolExecutor
from http.client import parse_headers
from importlib.util import module_from_spec, spec_from_file_location
from pathlib import Path
import secrets
import select
import signal
import socket
import sys

sys.dont_write_bytecode = True


def load(name):
    spec = spec_from_file_location(name, Path(__file__).with_name(f"android-{name}.py"))
    module = module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


login = load("login-actions")
recovery = load("confirmed-recovery")
actions = recovery.actions  # android-confirmed-actions.py
local, rotation, qa, require = login.local, login.rotation, login.qa, login.require
LOADING = "Se încarcă evenimentele…"


def only_text(*expected):
    nodes = rotation.snapshot()
    texts = {n.get("text").casefold() for n in nodes if n.get("text")}
    require(not rotation.fields(nodes) and texts == {s.casefold() for s in expected},
            "Stare incorectă sau cont vizibil înainte de confirmarea identității.")
    return nodes


def drop_me(listener, cookie, *, first):
    # Citim exclusiv cererea. Nu deschidem o conexiune spre API pentru acest GET.
    client, _ = listener.accept()
    with client:
        client.settimeout(4)
        with client.makefile("rb") as stream:
            require(stream.readline(512).startswith(b"GET /api/v1/me HTTP/"),
                    "După GET /workspaces se aștepta GET /me.")
            headers = parse_headers(stream)
            cookies = headers.get_all("Cookie", [])
            require(len(cookies) == 1 and secrets.compare_digest(cookies[0].encode("latin-1"), cookie)
                    and "Transfer-Encoding" not in headers and headers.get_all("Content-Length", ["0"]) == ["0"],
                    "GET /me cu sesiune absentă, diferită sau corp neașteptat.")
        if first:
            only_text(LOADING)
            qa.no_saved_session()
            actions.quiet(listener)
    # Închidere fără niciun octet de răspuns.


def interrupted(listener, cookie):
    drop_me(listener, cookie, first=True)
    dropped = 1
    # La fel ca în M008, închidem și eventuala reîncercare de transport a GET-ului
    # în timp ce UI Automator așteaptă eroarea. Nicio cerere nu este transmisă.
    with ThreadPoolExecutor(max_workers=1) as pool:
        control = pool.submit(recovery.reload_control)
        while not control.done():
            if select.select([listener], [], [], .1)[0]:
                require(dropped == 1 and not control.done(), "Cerere suplimentară înainte de reluarea explicită.")
                drop_me(listener, cookie, first=False)
                dropped += 1
        control.result()
    nodes = only_text(recovery.ERROR, recovery.GUIDANCE, recovery.RELOAD)
    reload_button = actions.button(nodes, recovery.RELOAD)
    require(reload_button.get("enabled") == reload_button.get("clickable") == "true",
            "Încearcă din nou nu este disponibil.")
    qa.no_saved_session()
    actions.quiet(listener)
    print(f"PASS M018 — login 200, /workspaces 200, {dropped} GET /me fără răspuns, "
          "cont ascuns și eroare de încărcare.", flush=True)
    return reload_button


def exercise(session):
    process = login.cold_login(session)
    login.enter_email()
    _, _, remember = actions.form()
    rotation.tap(remember)
    # Session observă emiterea cookie-ului pentru curățarea la eșec. Pentru GET
    # folosim direct listenerul, fiindcă sesiunea nu trebuie să existe pe disc.
    actions.login(session, local.PASSWORD, remember=False, status=200)
    listener, cookie = session.listener, session.cookie
    require(cookie, "Loginul nu a emis sesiunea așteptată.")
    actions.exchange(listener, "GET", "workspaces", 200, cookie=cookie)
    reload_button = interrupted(listener, cookie)
    require(rotation.activity()[0] == process, "Proces schimbat înainte de reluarea explicită.")
    rotation.tap(reload_button)
    actions.account_reads(listener, cookie)
    logout = recovery.events_dialog(listener)
    require(rotation.activity()[0] == process, "Proces schimbat la reîncărcare.")
    print("PASS M018 — Încearcă din nou a produs doar GET /workspaces 200 și GET /me 200, "
          "aceeași sesiune, cont afișat după recuperare.", flush=True)

    rotation.tap(logout)
    actions.exchange(listener, "GET", "auth/csrf", 200, cookie=cookie)
    actions.exchange(listener, "DELETE", "auth/session", 204, cookie=cookie)
    session.revoked = True
    login.welcome()
    qa.no_saved_session()
    actions.quiet(listener)


def run():
    login.open_confirmed()
    initial = actions.deliveries()
    require(len(initial) == 1 and initial.keys() == local.delivery_ids(),
            "Contul sintetic nu are un singur mesaj de confirmare.")
    with socket.create_server(("127.0.0.1", 0), backlog=4) as listener, \
            rotation.reverse(listener.getsockname()[1]):
        listener.settimeout(15)
        session = login.persistence.Session(listener)
        try:
            exercise(session)
            require(actions.deliveries() == initial, "Email suplimentar la recuperare.")
            actions.quiet(listener)
        except BaseException:
            try:
                try:
                    login.stop_localqa()
                finally:
                    if session.cookie and not session.revoked:
                        session.revoke()
                qa.no_saved_session()
            except Exception:
                print("FAIL M018 — curățarea sesiunii sintetice nu s-a confirmat.", file=sys.stderr)
            raise
        finally:
            session.cookie = None
    print("PASS M018 — CSRF 200, logout 204, revenire M002, fără sesiune salvată.")


if __name__ == "__main__":
    signal.signal(signal.SIGTERM, signal.default_int_handler)
    if len(sys.argv) != 1:
        sys.exit("Utilizare: python3 -B mobile/qa/android-login-recovery.py")
    try:
        run()
    except (rotation.Failure, login.intents.Failure, local.VerificationError) as error:
        sys.exit(f"FAIL M018 — {error}")
    except (Exception, KeyboardInterrupt) as error:
        sys.exit(f"FAIL M018 — {type(error).__name__}")
