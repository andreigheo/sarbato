#!/usr/bin/env python3
"""M018 localQa. Ordinary login, cold restart, same session and real logout."""
from contextlib import closing
from http.client import HTTPConnection
from importlib.util import module_from_spec, spec_from_file_location
import json
from pathlib import Path
import signal
import socket
import sys
from time import sleep

sys.dont_write_bytecode = True
from confirmed_ui import ADDRESS, TITLE, intents, local, open_confirmed, qa, roles, rotation

spec = spec_from_file_location("persistence", Path(__file__).with_name("android-confirmed-persistence.py"))
persistence = module_from_spec(spec)
spec.loader.exec_module(persistence)
actions, require = persistence.actions, rotation.require
WELCOME = "Am o invitație"
SIGNUP = "Creează un cont"
EMPTY = "Te-ai conectat. Nu ai încă evenimente în acest cont."


def welcome():
    _, nodes = intents.wait_for(local, "Button", WELCOME, timeout=20)
    require(not rotation.fields(nodes) and {SIGNUP, actions.LOGIN} <= {n.get("text") for n in nodes},
            "Nu s-a confirmat ecranul Bun venit.")
    return actions.button(nodes, actions.LOGIN)


def stop_localqa():
    local.shell("am", "force-stop", local.PKG)
    for _ in range(25):
        if not persistence.pid():
            return
        sleep(.2)
    raise rotation.Failure("Procesul localQa nu s-a oprit.")


def cold_login(session):
    # A fresh launcher task exercises M018's ordinary restore path, without
    # restoring the previous Activity's saved loginSessionId or M008 banner.
    previous = persistence.pid()
    require(previous, "Procesul localQa inițial lipsește.")
    stop_localqa()
    require(persistence.preference() == (session.saved or b""),
            "Sesiunea locală s-a schimbat la oprire.")
    require(b"Status: ok" in local.shell("am", "start", "-W", *roles.LAUNCH),
            "Pornirea MAIN/LAUNCHER a eșuat.")
    button = welcome()
    current = persistence.pid()
    require(current and current != previous, "Nu s-a confirmat un proces nou.")
    actions.quiet(session)
    rotation.tap(button)
    return current


def enter_email():
    _, nodes = intents.wait_for(local, "TextView", TITLE)
    fields = rotation.fields(nodes)
    require([n.get("content-desc") for n in fields] == ["Email", "Parolă"]
            and all(n.get("enabled") == "true" and not n.get("text") for n in fields)
            and fields[1].get("password") == "true" and actions.button(nodes, SIGNUP).get("enabled") == "true"
            and all(n.get("text") != local.CONFIRMED for n in nodes),
            "M018 trebuie să pornească fără banner, cu ambele câmpuri goale și parola mascată.")
    qa.no_saved_session()
    local.type_at(*intents.center(fields[0]), ADDRESS)


def read_identity(session, *, logged_out=False):
    # Independent QA readback, not an Android request. Use only the cookie
    # observed on this run's validated login, never a value read from storage.
    require(session.cookie and session.revoked == logged_out, "Stare incorectă la recitirea sesiunii.")
    with closing(HTTPConnection(*rotation.API, timeout=8)) as api:
        api.request("GET", "/api/v1/me", headers={"Accept": "application/json", "Cookie": session.cookie})
        response = api.getresponse()
        if logged_out:
            require(response.status == 401 and json.load(response).get("code") == "UNAUTHENTICATED",
                    "Sesiunea deconectată nu a fost refuzată cu HTTP 401.")
            return
        require(response.status == 200, "Recitirea identității prin /me a eșuat.")
        data = json.load(response)["data"]
    user = data["user"]
    require(user["id"] and user["email"] == ADDRESS and user["emailVerified"] is True
            and data["preferences"]["registrationIntent"] == "EVENT_ORGANIZER"
            and data["globalCapabilities"] == []
            and all(data["contexts"][key] is False for key in ("workspaces", "vendorOrganizations", "platform")),
            "Identitatea, intenția sau accesul inițial diferă de contul sintetic confirmat.")
    return user["id"]


def read_account(session, process):
    # Session.observe checks the same HttpOnly cookie on every Android GET
    # and DELETE, rejects a second POST and checks the encrypted preferences.
    persistence.events(session)
    nodes = rotation.await_screen(EMPTY)
    require(rotation.activity()[0] == process and session.saved and persistence.preference() == session.saved,
            "Proces sau sesiune memorată diferită după GET /workspaces și GET /me.")
    return read_identity(session), actions.button(nodes, "Deconectare")


def exercise(session):
    process = cold_login(session)
    enter_email()
    actions.login(session, local.PASSWORD, remember=True, status=200)
    identity, _ = read_account(session, process)
    actions.quiet(session)
    print("PASS M018 — formular normal, login 200 cu memorare, Android GET /workspaces 200 apoi GET /me 200, "
          "recitire QA independentă /me 200, organizator fără acces inițial.", flush=True)

    process = cold_login(session)
    restored, logout = read_account(session, process)
    require(restored == identity, "Identitatea s-a schimbat după repornire.")
    actions.quiet(session)
    print("PASS M018 — proces nou, Android GET /workspaces 200 apoi GET /me 200 cu aceeași sesiune, "
          "recitire QA independentă /me cu aceeași identitate, fără alt POST.", flush=True)

    rotation.tap(logout)
    actions.exchange(session, "GET", "auth/csrf", 200)
    actions.exchange(session, "DELETE", "auth/session", 204)
    session.revoked = True
    welcome()
    qa.no_saved_session()
    require(not persistence.preference(), "Sesiune rămasă în preferințe după logout.")
    read_identity(session, logged_out=True)
    actions.quiet(session)


def run():
    # Creates one fresh synthetic account via M003 and the local Mailpit code.
    # open_confirmed validates M008 without a screenshot, then releases its reverse.
    open_confirmed()
    initial = actions.deliveries()
    require(len(initial) == 1 and initial.keys() == local.delivery_ids() and not persistence.preference(),
            "Contul confirmat nu are starea inițială așteptată.")
    with socket.create_server(("127.0.0.1", 0), backlog=4) as listener, \
            rotation.reverse(listener.getsockname()[1]):
        listener.settimeout(15)
        session = persistence.Session(listener)
        try:
            exercise(session)
            require(actions.deliveries() == initial, "Mesaj Mailpit suplimentar în timpul conectării.")
            actions.quiet(session)
        except BaseException:
            if session.cookie:
                try:
                    # The task may have changed at cold restart. Stop only localQa
                    # before cleanup, which checks the fingerprint before removal.
                    try:
                        stop_localqa()
                    finally:
                        persistence.cleanup(session, None)
                except Exception:
                    print("FAIL M018 — curățarea sesiunii de test nu a putut fi confirmată.", file=sys.stderr)
            raise
        finally:
            session.cookie = session.saved = None
    print("PASS M018 — CSRF 200, logout 204, /me 401, Bun venit fără sesiune sau email suplimentar.")


if __name__ == "__main__":
    signal.signal(signal.SIGTERM, signal.default_int_handler)
    try:
        run()
    except (rotation.Failure, intents.Failure, local.VerificationError, RuntimeError) as error:
        sys.exit(f"FAIL M018 — {error}")
    except (Exception, KeyboardInterrupt) as error:
        sys.exit(f"FAIL M018 — {type(error).__name__}")
