#!/usr/bin/env python3
"""M018 localQa — destinațiile fără evenimente sau organizații, pe două conturi noi."""
from importlib.util import module_from_spec, spec_from_file_location
import json
import os
from pathlib import Path
import secrets
import signal
import socket
import sys

sys.dont_write_bytecode = True
spec = spec_from_file_location("membership", Path(__file__).with_name("android-login-membership.py"))
membership = module_from_spec(spec)
spec.loader.exec_module(membership)
local, rotation, require = membership.local, membership.rotation, membership.require
login, actions, p = membership.login, membership.actions, membership.p
CASES = (
    ("SERVICE_PROVIDER", "Cont de furnizor",
     "Te-ai conectat. Nu ai încă o organizație de furnizori."),
    ("INVITED_MEMBER", "Invitațiile mele",
     "Te-ai conectat. Folosește linkul primit pentru a intra în eveniment."),
)


def check_access(session, title, intent, email, user_id):
    # Inspect the two responses actually delivered to Android, in order.
    # The relay checks the original HttpOnly cookie and rejects a second POST.
    session.responses = []
    try:
        membership.recheck.reads(session, title)
        events, me = [json.loads(raw.split(b"\r\n\r\n", 1)[1])["data"] for raw in session.responses]
        require(events == [] and me["user"]["id"] == user_id and me["user"]["email"] == email
                and me["user"]["emailVerified"] is True and me["preferences"]["registrationIntent"] == intent
                and me["globalCapabilities"] == [] and all(me["contexts"][key] is False for key in
                                                           ("workspaces", "vendorOrganizations", "platform")),
                "Identitatea, intenția sau accesul din cele două răspunsuri Android este incorect.")
    finally:
        session.responses = None


def exercise(session, intent, title, message, email, password, user_id):
    # Only these private module instances use this address. Keep confirmed_ui
    # and the shared android-local identity unchanged between the two logins.
    flow = membership.recheck.load("android-login-actions")
    require(flow.rotation is flow.actions.rotation is rotation, "Releu local neconfirmat.")
    flow.ADDRESS = flow.actions.ADDRESS = email
    rotation.tap(flow.welcome())
    flow.enter_email()
    activity = rotation.activity()
    flow.actions.login(session, password, remember=True, status=200)
    check_access(session, title, intent, email, user_id)
    nodes = rotation.await_screen(title)
    texts = [n.get("text") for n in nodes if n.get("class") == "android.widget.TextView" and n.get("text")]
    require(texts == [title, message] and not rotation.fields(nodes)
            and rotation.activity() == activity and session.saved and p.preference() == session.saved,
            "Titlul, mesajul destinației sau sesiunea M018 nu corespunde.")
    logout = actions.button(nodes, "Deconectare")
    require(all(n.get("enabled") == n.get("clickable") == "true"
                for n in (logout, actions.button(nodes, "Închide"))), "Acțiuni indisponibile în dialog.")
    actions.quiet(session)
    rotation.tap(logout)
    actions.exchange(session, "GET", "auth/csrf", 200)
    actions.exchange(session, "DELETE", "auth/session", 204)
    session.revoked = True
    login.welcome()
    login.qa.no_saved_session()
    require(not p.preference(), "Sesiune rămasă în preferințe după deconectare.")
    login.read_identity(session, logged_out=True)
    actions.quiet(session)


def run():
    require(not os.getenv("ADB_TRACE") and local.PKG == "ro.sarbato.mobile.localqa"
            and local.SERIAL == "emulator-5580" and actions.rotation is p.rotation is rotation
            and membership.workspace.api is membership.api, "Configurație localQa incorectă.")
    with membership.private_api():
        rotation.preflight()
        login.qa.no_saved_session()
        require(not p.preference(), "Există deja o sesiune locală.")
        accounts = {}
        for intent, title, message in CASES:
            email = "a" + secrets.token_hex(10) + "@qa.test"
            password = "Test9" + secrets.token_hex(8)
            with membership.new_account(email, password, intent=intent) as (_, user_id, initial):
                require(user_id not in accounts, "Același cont QA pentru ambele intenții.")
            # The preparation session has already been logged out and checked for 401.
            accounts[user_id] = (intent, title, message, email, password, initial)

        with socket.create_server(("127.0.0.1", 0), backlog=4) as listener, \
                rotation.reverse(listener.getsockname()[1]):
            listener.settimeout(15)
            require(b"Status: ok" in local.shell("am", "start", "-S", "-W", *login.roles.LAUNCH),
                    "Pornirea localQa a eșuat.")
            for user_id, (intent, title, message, email, password, initial) in accounts.items():
                session = membership.MembershipSession(listener)
                try:
                    exercise(session, intent, title, message, email, password, user_id)
                    require(membership.inbox(email) == initial, "Mesaj Mailpit suplimentar.")
                except BaseException:
                    if session.cookie:
                        try:
                            login.stop_localqa()
                        finally:
                            p.cleanup(session, None)
                    raise
                finally:
                    session.cookie = session.saved = None
                print(f"PASS M018 — {intent}, login 200, /workspaces gol și /me 200 pe aceeași sesiune, "
                      f"„{title}” și mesaj exact, logout 204, /me 401, revenire M002.", flush=True)
    print("PASS M018 — două conturi distincte, fără organizații sau drepturi, instanță privată oprită.")


if __name__ == "__main__":
    if len(sys.argv) != 1:
        sys.exit("Utilizare — python3 -B mobile/qa/android-login-intents.py")
    signal.signal(signal.SIGTERM, signal.default_int_handler)
    try:
        run()
    except (rotation.Failure, membership.intents.Failure, local.VerificationError) as error:
        sys.exit(f"FAIL M018 — {error}")
    except (Exception, KeyboardInterrupt, SystemExit) as error:
        sys.exit(f"FAIL M018 — {type(error).__name__}")
