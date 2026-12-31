#!/usr/bin/env python3
"""M030 localQa — link real Mailpit, confirmare, deconectare și refuzul reutilizării."""
from importlib.util import module_from_spec, spec_from_file_location
import os
from pathlib import Path
import re
import signal
import socket
import sys

sys.dont_write_bytecode = True
spec = spec_from_file_location("membership", Path(__file__).with_name("android-login-membership.py"))
membership = module_from_spec(spec)
spec.loader.exec_module(membership)
share = membership.recheck.load("android-verification-link")
login, actions, p = membership.login, membership.actions, membership.p
local, rotation, intents, require = membership.local, membership.rotation, membership.intents, membership.require
qa = login.qa
EXCHANGE = "magic-link-exchanges"
INVALID = "Linkul nu este valid sau a expirat. Cere un email nou."
stage = "pregătire localQa"


class ExchangeSession(p.Session):
    # qa.exchange also sets a deadline. Observe even an unexpected session on replay.
    def settimeout(self, seconds):
        self.listener.settimeout(seconds)


def request_link(listener, initial):
    global stage
    stage = "M018 → M029 → M030"
    require(b"Status: ok" in local.shell("am", "start", "-S", "-W", *login.roles.LAUNCH),
            "Pornirea localQa a eșuat.")
    rotation.tap(login.welcome())
    login.enter_email()
    nodes, _, _ = actions.form()
    _, nodes = actions.open_magic(listener, actions.button(nodes, actions.MAGIC_OPEN), local.EMAIL)
    instance = actions.active_entry()
    actions.quiet(listener)
    rotation.tap(actions.button(nodes, actions.MAGIC_SEND))
    result = qa.exchange(listener, "magic-link-requests", {"email": local.EMAIL}, 202)
    require(result["data"]["accepted"] is True, "Solicitarea linkului a fost refuzată.")
    actions.magic_sent(local.EMAIL, instance)

    stage = "livrare MAGIC în Mailpit"
    current = actions.wait_delivery(initial, actions.MAGIC)
    identifier, = current.keys() - initial.keys()
    body = membership.message(local.EMAIL, identifier, actions.MAGIC)
    links = re.findall(r"https?://\S+", body)
    require(len(links) == 1, "Mesaj MAGIC fără un singur link.")
    match = re.fullmatch(r"http://127\.0\.0\.1:3000/magic-link\?token=([A-Za-z0-9_-]{43})", links[0])
    require(match and membership.inbox(local.EMAIL) == current, "Link sau destinatar MAGIC incorect.")
    actions.quiet(listener)
    return links[0], match[1], current


def confirm(listener, link, token):
    share.private_share(link)
    button, nodes = intents.wait_for(local, "Button", actions.LOGIN)
    checks = [n for n in nodes if n.get("class") == "android.widget.CheckBox"]
    texts = {n.get("text") for n in nodes if n.get("class") == "android.widget.TextView"}
    require(b"mResumed=true" in local.shell("dumpsys", "activity", share.TARGET)
            and actions.MAGIC_TITLE in texts and INVALID not in texts and not rotation.fields(nodes)
            and button.get("text") == actions.LOGIN and button.get("clickable") == "true",
            "Confirmarea explicită a linkului lipsește.")
    require(len(checks) == 1 and checks[0].get("text", "").strip() == actions.REMEMBER
            and checks[0].get("checked") == "false"
            and all(checks[0].get(k) == "true" for k in ("enabled", "clickable", "checkable")),
            "Opțiunea de memorare nu este disponibilă și nebifată.")
    require(any(n.get("class") in ("android.widget.Button", "android.widget.ImageButton")
                and "Înapoi" in (n.get("text"), n.get("content-desc"))
                and n.get("enabled") == n.get("clickable") == "true" for n in nodes),
            "Înapoi lipsește sau este inactiv.")
    require(not any(token in value for node in nodes for value in node.attrib.values()),
            "Link expus în interfață.")
    qa.no_saved_session()
    share.check_history(token)
    # The listener has been active since before ACTION_SEND. Never drain it before the tap.
    actions.quiet(listener)
    rotation.tap(button)


def account(session, user_id):
    global stage
    stage = "GET /workspaces și /me"
    # The persistence observer expects a saved session on GET. With remember=false
    # use the underlying listener and require the issued cookie on every request.
    listener = session.listener
    actions.account_reads(listener, session.cookie)
    _, nodes = intents.wait_for(local, "TextView", membership.workspace.LIST, timeout=20)
    actions.active_entry()
    require(any(n.get("text") == login.EMPTY for n in nodes)
            and login.read_identity(session) == user_id, "Contul gol nu corespunde identității create.")
    qa.no_saved_session()
    actions.quiet(listener)
    stage = "deconectare și verificarea revocării"
    rotation.tap(actions.button(nodes, "Deconectare"))
    actions.exchange(listener, "GET", "auth/csrf", 200, cookie=session.cookie)
    actions.exchange(listener, "DELETE", "auth/session", 204, cookie=session.cookie)
    session.revoked = True
    login.welcome()
    login.read_identity(session, logged_out=True)


def exercise(listener, link, token, user_id, *, used):
    global stage
    session = ExchangeSession(listener)
    try:
        stage = "redeschidere fără cerere" if used else "deschidere fără cerere"
        confirm(listener, link, token)
        if used:
            stage = "reutilizare și mesaj de refuz"
            problem = qa.exchange(session, EXCHANGE, {"token": token}, 400)
            require(problem.get("code") == "TOKEN_INVALID" and not session.cookie,
                    "Linkul consumat nu a fost refuzat.")
            message, nodes = intents.wait_for(local, "TextView", INVALID, timeout=20)
            require(message.get("text") == INVALID and b"mResumed=true" in
                    local.shell("dumpsys", "activity", share.TARGET)
                    and not any(n.get("text") in (membership.workspace.LIST, login.EMPTY) for n in nodes),
                    "Eroarea de reutilizare lipsește din ecranul linkului.")
        else:
            stage = "schimb MAGIC după confirmare"
            actions.exchange(session, "POST", "auth/" + EXCHANGE, 200, {"token": token})
            require(session.cookie, "Sesiune HttpOnly absentă.")
            account(session, user_id)
        qa.no_saved_session()
        actions.quiet(listener)
    finally:
        try:
            if session.cookie and not session.revoked:
                session.revoke()
        finally:
            session.cookie = None
            share.check_history(token)


def run():
    global stage
    require(not os.getenv("ADB_TRACE") and local.PKG == share.PKG == "ro.sarbato.mobile.localqa"
            and local.SERIAL == share.local.SERIAL == "emulator-5580"
            and local.EMAIL == login.ADDRESS == actions.ADDRESS
            and re.fullmatch(r"a[0-9a-f]{6}@qa\.test", local.EMAIL)
            and actions.rotation is p.rotation is qa.rotation is rotation, "Configurație localQa incorectă.")
    with membership.private_api():
        rotation.preflight()
        qa.no_saved_session()
        stage = "cont sintetic nou fără evenimente"
        # Close the setup session before Android requests its own link.
        with membership.new_account(local.EMAIL, local.PASSWORD) as (_, user_id, initial):
            require(len(initial) == 1, "Stare Mailpit inițială incorectă.")
        with socket.create_server(("127.0.0.1", 0), backlog=4) as listener, \
                rotation.reverse(listener.getsockname()[1]):
            listener.settimeout(15)
            try:
                link, token, current = request_link(listener, initial)
                for used in (False, True):
                    exercise(listener, link, token, user_id, used=used)
                    require(membership.inbox(local.EMAIL) == current, "Email suplimentar.")
                    actions.quiet(listener)
            finally:
                login.stop_localqa()
    print("PASS M030 — un email MAGIC, zero cereri la deschidere, câte un POST la confirmare, "
          "200, /workspaces și /me, cont gol fără memorare, logout 204 și /me 401, reutilizare 400 TOKEN_INVALID.")


if __name__ == "__main__":
    if len(sys.argv) != 1:
        sys.exit("Utilizare — python3 -B mobile/qa/android-magic-exchange.py")
    signal.signal(signal.SIGTERM, signal.default_int_handler)
    try:
        run()
    except (Exception, KeyboardInterrupt, SystemExit) as error:
        # Never include the request, mail body, URL or exception text in diagnostics.
        sys.exit(f"FAIL M030 — {stage} ({type(error).__name__})")
