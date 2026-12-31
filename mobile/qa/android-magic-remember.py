#!/usr/bin/env python3
"""M030 localQa — memorare explicită, restaurare din M002 și revocare."""
from importlib.util import module_from_spec, spec_from_file_location
import os
from pathlib import Path
import re
import signal
import socket
import sys

sys.dont_write_bytecode = True
spec = spec_from_file_location("magic", Path(__file__).with_name("android-magic-exchange.py"))
magic = module_from_spec(spec)
spec.loader.exec_module(magic)
membership, share, login, actions, p = magic.membership, magic.share, magic.login, magic.actions, magic.p
local, rotation, intents, require, qa = magic.local, magic.rotation, magic.intents, magic.require, magic.qa
stage = "precondiții localQa"


def confirmation(session, token, *, checked):
    button, nodes = intents.wait_for(local, "Button", actions.LOGIN)
    checks = [n for n in nodes if n.get("class") == "android.widget.CheckBox"]
    require(len(checks) == 1 and checks[0].get("text", "").strip() == actions.REMEMBER
            and checks[0].get("checked") == str(checked).lower()
            and all(checks[0].get(k) == "true" for k in ("enabled", "clickable", "checkable")),
            "Starea opțiunii de memorare este incorectă.")
    require(b"mResumed=true" in local.shell("dumpsys", "activity", share.TARGET)
            and any(n.get("text") == actions.MAGIC_TITLE for n in nodes)
            and not rotation.fields(nodes) and button.get("clickable") == "true"
            and not any(token in v for n in nodes for v in n.attrib.values()),
            "Confirmarea linkului nu corespunde.")
    qa.no_saved_session()
    actions.quiet(session)
    return checks[0], button


def exercise(session, link, token, user_id):
    global stage
    stage = "deschidere privată și bifare explicită"
    share.private_share(link)
    check, _ = confirmation(session, token, checked=False)
    rotation.tap(check)
    _, button = confirmation(session, token, checked=True)
    share.check_history(token)
    process = p.pid()
    require(process and not p.preference(), "Sesiune înainte de confirmare.")
    actions.quiet(session)

    stage = "schimb unic și memorarea sesiunii"
    rotation.tap(button)
    # Remember is local to Android. The real exchange endpoint accepts only the token.
    actions.exchange(session, "POST", "auth/" + magic.EXCHANGE, 200, {"token": token})
    require(session.cookie, "Cookie HttpOnly absent.")
    identity, _ = login.read_account(session, process)
    require(identity == user_id, "Alt cont după confirmare.")
    actions.quiet(session)
    share.check_history(token)

    stage = "relansare la rece prin M002 și restaurare"
    # cold_login checks the saved fingerprint and a new PID before tapping Login in M002.
    # The observer rejects any additional POST and compares every cookie in memory.
    restarted = login.cold_login(session)
    restored, logout = login.read_account(session, restarted)
    require(restarted != process and restored == identity, "Restaurarea aceleiași identități a eșuat.")
    actions.quiet(session)

    stage = "deconectare și verificarea revocării"
    rotation.tap(logout)
    actions.exchange(session, "GET", "auth/csrf", 200, cookie=session.cookie)
    actions.exchange(session, "DELETE", "auth/session", 204, cookie=session.cookie)
    session.revoked = True
    login.welcome()
    login.read_identity(session, logged_out=True)
    qa.no_saved_session()
    require(not p.preference(), "Sesiune păstrată după deconectare.")
    actions.quiet(session)


def cleanup(session):
    # Cold restart may replace the task. Stop only localQa before the fingerprint check.
    try:
        try:
            login.stop_localqa()
        finally:
            if session.cookie:
                p.cleanup(session, None)
    except Exception:
        print("FAIL M030 — curățarea sesiunii proprii nu a fost confirmată.", file=sys.stderr)
        raise
    finally:
        session.cookie = session.saved = None


def run():
    global stage
    require(not os.getenv("ADB_TRACE") and local.PKG == share.PKG == "ro.sarbato.mobile.localqa"
            and local.SERIAL == share.local.SERIAL == "emulator-5580"
            and actions.rotation is p.rotation is qa.rotation is rotation
            and membership.workspace.api is membership.api
            and local.EMAIL == login.ADDRESS == actions.ADDRESS
            and re.fullmatch(r"a[0-9a-f]{6}@qa\.test", local.EMAIL)
            and re.fullmatch(r"Test9[0-9a-f]{16}", local.PASSWORD), "Configurație localQa incorectă.")
    with membership.private_api():
        require(rotation.API[0] == "127.0.0.1" and rotation.API[1] != 4000, "API privat neconfirmat.")
        rotation.preflight()
        qa.no_saved_session()
        require(not p.preference(), "Sesiune locală preexistentă.")
        stage = "cont sintetic confirmat"
        with membership.new_account(local.EMAIL, local.PASSWORD) as (_, user_id, initial):
            require(len(initial) == 1, "Stare Mailpit inițială incorectă.")
        with socket.create_server(("127.0.0.1", 0), backlog=4) as listener, \
                rotation.reverse(listener.getsockname()[1]):
            listener.settimeout(15)
            session = magic.ExchangeSession(listener)
            try:
                stage = "solicitarea și livrarea linkului"
                link, token, current = magic.request_link(listener, initial)
                try:
                    exercise(session, link, token, user_id)
                finally:
                    share.check_history(token)
                stage = "refuzul reutilizării după revocare"
                magic.exercise(listener, link, token, user_id, used=True)
                require(not p.preference() and membership.inbox(local.EMAIL) == current,
                        "Sesiune sau livrare suplimentară la reutilizare.")
                actions.quiet(listener)
            finally:
                cleanup(session)
    print("PASS M030 — memorare bifată explicit, schimb 200, proces nou și restaurare din M002, "
          "aceeași sesiune pentru /workspaces și /me fără alt POST, logout 204, /me 401, "
          "preferințe șterse și reutilizare refuzată cu 400 TOKEN_INVALID.")


if __name__ == "__main__":
    if len(sys.argv) != 1:
        sys.exit("Utilizare — python3 -B mobile/qa/android-magic-remember.py")
    signal.signal(signal.SIGTERM, signal.default_int_handler)
    try:
        run()
    except (Exception, KeyboardInterrupt, SystemExit) as error:
        sys.exit(f"FAIL M030 — {stage} ({type(error).__name__})")
