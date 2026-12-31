#!/usr/bin/env python3
"""M019 localQa — Gboard Gata după panoul de notificări și HOME, fără capturi."""
from importlib.util import module_from_spec, spec_from_file_location
import os
from pathlib import Path
import re
import signal
import socket
import sys
from time import sleep

sys.dont_write_bytecode = True
from android_profiles import _access

spec = spec_from_file_location("membership", Path(__file__).with_name("android-login-membership.py"))
membership = module_from_spec(spec)
spec.loader.exec_module(membership)
pending = membership.recheck.load("android-confirmed-pending")
setting = membership.recheck.load("android-incomplete").setting
login, actions, p = membership.login, membership.actions, membership.p
local, rotation, require, ime = login.local, login.rotation, login.require, pending.ime
PASSWORD = "Parolă"


def password_state(nodes, *, visible=False):
    field = ime.find(nodes, "EditText", PASSWORD)
    eye = "Ascunde parola" if visible else "Arată parola"
    require(ime.reachable(nodes, field) and ime.reachable(nodes, ime.find(nodes, "ImageButton", eye)),
            "Editorul parolei sau ochiul nu este accesibil.")
    if visible:
        require(field["password"] == "false" and field["text"] == local.PASSWORD,
                "Afișarea explicită a parolei nu s-a confirmat.")
    else:
        require(field["password"] == "true" and field["text"] in {c * len(local.PASSWORD) for c in "•●*"},
                "Parola nu a fost păstrată integral și mascată.")


def reveal(full):
    nodes = ime.focused(PASSWORD, full)
    password_state(nodes)
    require(pending.GBOARD in ime.ime(True) and ime.bottom(nodes) == ime.ime_top(),
            "Gboard nu este andocat înainte de apăsarea ochiului.")
    ime.tap(nodes, "ImageButton", "Arată parola")
    shown = ime.focused(PASSWORD, full)
    password_state(shown, visible=True)
    require(ime.bottom(shown) == ime.ime_top(), "Ochiul a închis tastatura.")


def wait_focus(window):
    for _ in range(25):
        if any("mCurrentFocus=Window{" in line and window in line
               for line in ime.shell("dumpsys", "window").splitlines()):
            return
        sleep(.12)
    raise rotation.Failure("Fereastra așteptată nu a primit focus — " + window)


def restore_keyboard(full, activity):
    wait_focus(login.roles.ENTRY)
    require(rotation.activity() == activity, "Întreruperea a înlocuit instanța formularului.")
    # Check the mask before any touch that could change the editor state.
    restored = ime.snapshot()
    password_state(restored)
    if not 0 < ime.ime_top() < full - ime.TARGET:
        ime.tap(restored, "EditText", PASSWORD)
    ime.wait_for_ime(full)


def eye_and_home(full, activity):
    wait_focus(login.roles.ENTRY)
    reveal(full)
    try:
        ime.shell("cmd", "statusbar", "expand-notifications")
        wait_focus("NotificationShade")
        # A pause would exercise the HOME safeguard instead of window focus loss.
        require(rotation.activity() == activity, "Formularul nu a rămas activ sub panoul de notificări.")
    finally:
        ime.shell("cmd", "statusbar", "collapse")
    restore_keyboard(full, activity)
    try:
        reveal(full)
    finally:
        login.roles.key("HOME")
    require(b"mResumed=false" in local.shell("dumpsys", "activity", login.roles.ENTRY),
            "Formularul nu a trecut în fundal.")
    require(b"Status: ok" in local.shell("am", "start", "-W", *login.roles.LAUNCH),
            "Revenirea din launcher a eșuat.")
    sleep(.7)
    restore_keyboard(full, activity)


def done(session, full):
    nodes = ime.focused(PASSWORD, full)
    password_state(nodes)
    require(ime.reachable(nodes, ime.find(nodes, "Button", actions.LOGIN)),
            "Butonul de conectare nu este accesibil deasupra Gboard.")
    actions.quiet(session)
    state = ime.ime(True)
    number = r"(0x[\da-fA-F]+|\d+)"
    for block in state.split("imeOptions=")[1:]:
        options = re.match(number, block)
        field = re.search(r"\bfieldId=" + number, block)
        package = re.search(r"\bpackageName=(\S+)", block)
        if options and field and package and package[1] == local.PKG and int(field[1], 0) == 202:
            require(pending.GBOARD in state and int(options[1], 0) & 255 == 6,
                    "Parolă nu oferă Gata în Gboard după HOME.")
            break
    else:
        raise rotation.Failure("EditorInfo indisponibil după HOME.")
    # The same physical Gboard key as the M008 probe on the 500 × 1055 profile.
    require(0 < ime.ime_top() == ime.bottom(nodes) < full - ime.TARGET, "Gboard a schimbat poziția.")
    ime.shell("input", "tap", "460", str(full - 36))
    actions.exchange(session, "POST", "auth/sessions", 200,
                     {"email": local.EMAIL, "password": local.PASSWORD, "remember": False})


def exercise(session, user_id):
    require(b"Status: ok" in local.shell("am", "start", "-S", "-W", *login.roles.LAUNCH),
            "Lansarea localQa a eșuat.")
    rotation.tap(login.welcome())
    login.enter_email()
    activity = rotation.activity()
    # prepare unchecks remember, enters the synthetic password via stdin and opens Gboard.
    full = pending.prepare(session)
    eye_and_home(full, activity)
    done(session, full)
    membership.recheck.reads(session, login.EMPTY)
    nodes = rotation.await_screen(login.EMPTY)
    require(rotation.activity() == activity and any(n.get("text") == membership.workspace.LIST for n in nodes)
            and login.read_identity(session) == user_id, "Dialogul sau identitatea conectată nu corespunde.")
    login.qa.no_saved_session()
    actions.quiet(session)
    rotation.tap(actions.button(nodes, "Deconectare"))
    actions.exchange(session, "GET", "auth/csrf", 200, cookie=session.cookie)
    actions.exchange(session, "DELETE", "auth/session", 204, cookie=session.cookie)
    session.revoked = True
    login.welcome()
    login.qa.no_saved_session()
    require(not p.preference(), "Sesiune rămasă în preferințe după logout.")
    login.read_identity(session, logged_out=True)
    actions.quiet(session)


def run():
    require(not os.getenv("ADB_TRACE") and local.PKG == ime.PKG == "ro.sarbato.mobile.localqa"
            and local.SERIAL == ime.SERIAL == "emulator-5580" and pending.local is local
            and pending.rotation is pending.persistence.rotation is actions.rotation is rotation
            and membership.workspace.api is membership.api
            and local.EMAIL == login.ADDRESS == pending.ADDRESS == pending.actions.ADDRESS
            and re.fullmatch(r"a[0-9a-f]{6}@qa\.test", local.EMAIL)
            and re.fullmatch(r"Test9[0-9a-f]{16}", local.PASSWORD), "Configurație localQa incorectă.")
    with membership.private_api():
        rotation.preflight()
        login.qa.no_saved_session()
        require(not p.preference() and float(_access.get("system", "font_scale")) == 1
                and _access.get("secure", "default_input_method").startswith(pending.GBOARD),
                "Sunt necesare Gboard implicit, font 100% și profil fără sesiune.")
        with membership.new_account(local.EMAIL, local.PASSWORD) as (_, user_id, initial):
            require(len(initial) == 1, "Confirmarea contului sintetic este ambiguă.")
        with socket.create_server(("127.0.0.1", 0), backlog=4) as listener, \
                rotation.reverse(listener.getsockname()[1]), setting("system", "show_password", "0"), \
                setting("secure", ime.SETTING, "0"):
            listener.settimeout(15)
            session = pending.Pending(listener)
            session.release.set()  # Use only the transient-session observer, with no delay.
            try:
                exercise(session, user_id)
            except BaseException:
                try:
                    login.stop_localqa()
                finally:
                    if session.cookie and not session.revoked:
                        session.revoke()
                raise
            finally:
                session.cookie = None
        require(membership.inbox(local.EMAIL) == initial, "Livrare Mailpit suplimentară la conectare.")
    print("PASS M019 — ochi cu Gboard, focus pierdut la notificări, remascare la notificări și HOME, "
          "Gata, un POST Android 200, "
          "GET /workspaces și /me 200 pe aceeași sesiune volatilă, CSRF 200, logout 204, "
          "revenire M002, recitire 401 și setări restaurate.")


if __name__ == "__main__":
    if len(sys.argv) != 1:
        sys.exit("Utilizare — python3 -B mobile/qa/android-login-keyboard-submit.py")
    signal.signal(signal.SIGTERM, signal.default_int_handler)
    try:
        run()
    except (rotation.Failure, membership.intents.Failure, local.VerificationError, RuntimeError) as error:
        sys.exit(f"FAIL M019 — {error}")
    except (Exception, KeyboardInterrupt, SystemExit) as error:
        sys.exit(f"FAIL M019 — {type(error).__name__}")
