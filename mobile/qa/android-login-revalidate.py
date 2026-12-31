#!/usr/bin/env python3
"""M018 → M039 localQa — revalidare și reconectare în conferința selectată."""
from importlib.util import module_from_spec, spec_from_file_location
from pathlib import Path
import secrets
import select
import signal
import socket
import subprocess
import sys
from time import sleep

sys.dont_write_bytecode = True


def load(name):
    spec = spec_from_file_location(name, Path(__file__).with_name(name + ".py"))
    module = module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


workspace = load("android-login-workspace")
revoked = load("android-confirmed-revoked")
login, actions = workspace.login, workspace.actions
local, rotation, intents, require = workspace.local, workspace.rotation, workspace.intents, workspace.require
# Use the Session class whose HTTPConnection is observed by revoked.revoke().
p = revoked.p
EXPIRED = "Sesiunea a expirat"
MISSING = "Introdu parola."


def no_event_data(nodes, title):
    forbidden = (title, workspace.LIST, *workspace.SUMMARY, "Deconectare")
    require(nodes and not any(value in node.get(key, "") for node in nodes
                              for key in ("text", "content-desc") for value in forbidden),
            "Lista sau detaliile evenimentului sunt vizibile fără revalidare.")


def reads(session, title, *, reconnecting=False):
    # Leave each Android request queued until the visible page has been checked.
    # Only the shared relay forwards the real request and response.
    require(session.cookie, "Lipsește sesiunea emisă la conectare.")
    for path in (("workspaces",) if session.revoked else ("workspaces", "me")):
        require(select.select([session], [], [], 10)[0], f"Lipsește GET /{path} la revalidare.")
        waiting = rotation.snapshot()
        no_event_data(waiting, title)
        if reconnecting:
            # M039 rămâne blocat până când ambele răspunsuri au fost validate.
            fields = rotation.fields(waiting)
            require(any(n.get("text") == EXPIRED for n in waiting)
                    and actions.button(waiting, "Se verifică…").get("enabled") == "false"
                    and len(fields) == 1 and fields[0].get("password") == "true"
                    and fields[0].get("enabled") == "false" and fields[0].get("text") == "",
                    f"M039 nu a protejat formularul înaintea răspunsului /{path}.")
        else:
            require(any(n.get("text") == "Se încarcă evenimentele…" for n in waiting),
                    f"Starea de încărcare lipsește înaintea răspunsului /{path}.")
        actions.exchange(session, "GET", path, 401 if session.revoked else 200, cookie=session.cookie)
    actions.quiet(session)


def resume(session, process, task, *, revoke=False):
    require(rotation.activity()[0] == process and p.task() == task, "Proces sau task schimbat înainte de HOME.")
    actions.quiet(session)
    login.roles.key("HOME")
    for _ in range(25):
        state = local.shell("dumpsys", "activity", login.roles.ENTRY)
        if b"mResumed=false" in state and b"mStopped=true" in state:
            break
        sleep(.2)
    else:
        raise rotation.Failure("HOME nu a oprit activitatea în fundal.")
    require(p.pid() == process and p.task() == task and session.saved and p.preference() == session.saved,
            "Proces, task sau sesiune diferită în fundal.")
    actions.quiet(session)
    if revoke:
        revoked.revoke(session)
        actions.quiet(session)
        require(p.pid() == process and p.task() == task and p.preference() == session.saved,
                "Starea locală s-a schimbat înainte de revenirea cu sesiunea revocată.")
    require(b"Status: ok" in local.shell("am", "start", "-W", *login.roles.LAUNCH),
            "Relansarea MAIN/LAUNCHER a eșuat.")


def summary(session, title, process, task):
    back, nodes = intents.wait_for(local, "Button", "Înapoi")
    texts = [n.get("text", "") for n in nodes if n.get("class") == "android.widget.TextView"]
    require(texts.count(title) == 1 and workspace.LIST not in texts
            and any(tuple(text.splitlines()) == workspace.SUMMARY for text in texts),
            "Titlul sau cele trei rânduri din sumar nu corespund conferinței.")
    require(rotation.activity()[0] == process and p.task() == task and session.saved
            and p.preference() == session.saved, "Proces, task sau sesiune schimbată în sumar.")
    actions.quiet(session)
    return back


def expired_form(session, title, *, missing=False, filled=False):
    _, nodes = intents.wait_for(local, "TextView", MISSING if missing else EXPIRED, timeout=15)
    no_event_data(nodes, title)
    texts = [n.get("text", "") for n in nodes if n.get("class") == "android.widget.TextView"]
    fields = rotation.fields(nodes)
    size = len(local.PASSWORD) if filled else 0
    require(all(texts.count(label) == 1 for label in (EXPIRED, "Test Mobil", login.ADDRESS))
            and texts.count(MISSING) == int(missing) and len(fields) == 1
            and fields[0].get("content-desc") == "Parolă" and fields[0].get("enabled") == "true"
            and fields[0].get("password") == "true" and fields[0].get("text") in {c * size for c in "•●*"}
            and (not missing or fields[0].get("focused") == "true"),
            "Identitate, editor protejat sau validare locală M039 incorectă.")
    button = actions.button(nodes, actions.LOGIN)
    require(button.get("enabled") == "true" and not p.preference(), "Sesiune rămasă sau conectare inactivă.")
    login.qa.no_saved_session()
    actions.quiet(session)
    return button


def reconnect(session, title):
    require(session.revoked and session.cookie and session.saved, "Revocare inițială neconfirmată.")
    rotation.tap(expired_form(session, title))
    actions.quiet(session)
    expired_form(session, title, missing=True)
    # Editorul gol are deja focus. Parola generată de android-local rămâne în RAM.
    subprocess.run(["adb", "-s", local.SERIAL, "shell", "-T",
                    'while IFS= read -r ch; do input text "$ch" </dev/null || exit 1; done'],
                   input=("\n".join(local.PASSWORD) + "\n").encode("ascii"), check=True, timeout=20,
                   stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    sleep(1.8)
    if 0 < login.qa.ime.ime_top() < 1025:
        login.roles.key("BACK")
    submit = expired_form(session, title, filled=True)

    # După noul 200, același releu respinge orice POST suplimentar.
    old_cookie, old_saved = session.cookie, session.saved
    session.cookie = session.saved = None
    session.revoked = False
    rotation.tap(submit)
    actions.exchange(session, "POST", "auth/sessions", 200,
                     {"email": login.ADDRESS, "password": local.PASSWORD, "remember": True})
    require(session.cookie and not secrets.compare_digest(session.cookie, old_cookie),
            "Reconectarea nu a emis o sesiune nouă.")
    reads(session, title, reconnecting=True)
    require(session.saved and session.saved != old_saved, "Noua sesiune nu a fost memorată separat.")


def exercise(session, title):
    process = login.cold_login(session)
    login.enter_email()
    task = p.task()
    actions.login(session, local.PASSWORD, remember=True, status=200)
    reads(session, title)
    item, _ = workspace.event_list(title)
    require(session.saved and p.preference() == session.saved, "Sesiune memorată neconfirmată.")
    actions.quiet(session)
    rotation.tap(item)
    reads(session, title)
    summary(session, title, process, task)
    print("PASS M018 — login și selecție, câte un GET /workspaces apoi GET /me, sumar deschis.", flush=True)

    resume(session, process, task)
    reads(session, title)
    summary(session, title, process, task)
    print("PASS M018 — HOME, o singură recitire /workspaces → /me, revenire direct la sumar.", flush=True)

    resume(session, process, task, revoke=True)
    reads(session, title)
    require(not p.preference() and rotation.activity()[0] == process and p.task() == task,
            "Preferințe rămase sau proces ori task schimbat după 401.")
    reconnect(session, title)
    back = summary(session, title, process, task)
    print("PASS M039 — HOME, revocare 204, GET /workspaces 401 fără /me, parolă goală refuzată local, "
          "login 200, ambele GET pe sesiune nouă și revenire direct la sumar.", flush=True)

    rotation.tap(back)
    _, logout = workspace.event_list(title)
    actions.quiet(session)
    rotation.tap(logout)
    actions.exchange(session, "GET", "auth/csrf", 200)
    actions.exchange(session, "DELETE", "auth/session", 204)
    session.revoked = True
    login.welcome()
    login.qa.no_saved_session()
    require(not p.preference(), "Preferințe de sesiune rămase după logout.")
    login.read_identity(session, logged_out=True)
    actions.quiet(session)


def run():
    login.open_confirmed()
    initial = actions.deliveries()
    require(len(initial) == 1 and initial.keys() == local.delivery_ids() and not p.preference(),
            "Starea inițială a contului sintetic nu corespunde.")
    title = workspace.create_conference()
    with socket.create_server(("127.0.0.1", 0), backlog=4) as listener, \
            rotation.reverse(listener.getsockname()[1]):
        listener.settimeout(15)
        session = p.Session(listener)
        try:
            exercise(session, title)
            require(actions.deliveries() == initial, "Mesaj Mailpit suplimentar.")
            actions.quiet(session)
        except BaseException:
            if session.cookie:
                try:
                    login.stop_localqa()
                finally:
                    p.cleanup(session, None)
            raise
        finally:
            session.cookie = session.saved = None
    print("PASS M039 — Înapoi la listă, CSRF 200, logout 204, /me 401, M002 fără sesiune sau livrare nouă.")


if __name__ == "__main__":
    if len(sys.argv) != 1:
        sys.exit("Utilizare — python3 mobile/qa/android-login-revalidate.py")
    signal.signal(signal.SIGTERM, signal.default_int_handler)
    try:
        run()
    except (rotation.Failure, intents.Failure, local.VerificationError) as error:
        sys.exit(f"FAIL M018 → M039 — {error}")
    except (Exception, KeyboardInterrupt) as error:
        sys.exit(f"FAIL M018 → M039 — {type(error).__name__}")
