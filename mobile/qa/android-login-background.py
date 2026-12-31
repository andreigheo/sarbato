#!/usr/bin/env python3
"""M018 localQa — RESTORE la rece terminat după HOME, recitire la revenire și logout."""
from importlib.util import module_from_spec, spec_from_file_location
from pathlib import Path
import re
import select
import signal
import sys
from time import monotonic, sleep

sys.dont_write_bytecode = True
spec = spec_from_file_location("login", Path(__file__).with_name("android-login-actions.py"))
login = module_from_spec(spec)
spec.loader.exec_module(login)
actions, p, roles = login.actions, login.persistence, login.roles
local, rotation, require = login.local, login.rotation, login.require
LIST = "Evenimentele mele"


def stopped(activity):
    dump = local.shell("dumpsys", "activity", roles.ENTRY)
    instance = re.search(rb"Local Activity ([0-9a-fA-F]+) State:", dump)
    return (instance and instance[1] == activity[1] and b"mResumed=false" in dump
            and b"mStopped=true" in dump)


def restoring(process):
    # LoginState.submit postează rezultatul pe firul principal înainte de ieșirea
    # firului sarbato-login. Verificăm și prezența lui cât primul GET este blocat.
    require(process.isdigit(), "PID localQa invalid.")
    pid = process.decode("ascii")
    names = local.shell(f"run-as {local.PKG} sh -c 'cd /proc/{pid}/task && cat */comm 2>/dev/null || true'")
    require(names.strip(), "Firele procesului localQa nu pot fi verificate.")
    return b"sarbato-login" in names.splitlines()


def same_session(session, process, task):
    require(p.pid() == process and p.task() == task and session.saved and p.preference() == session.saved,
            "Proces, task sau sesiune persistentă schimbată în timpul restaurării.")


def background(session):
    process = login.cold_login(session)
    # Primul GET rămâne în coada socketului, fără răspuns până la onStop.
    require(select.select([session], [], [], 10)[0], "RESTORE la rece nu a inițiat GET /workspaces.")
    deadline = monotonic() + 9
    activity, task = rotation.activity(), p.task()
    require(activity[0] == process and restoring(process), "RESTORE nu este în curs înainte de HOME.")
    roles.key("HOME")
    while not stopped(activity):
        require(monotonic() < deadline, "HOME nu a oprit EntryActivity înainte de timeout.")
        sleep(.15)
    same_session(session, process, task)
    require(monotonic() < deadline and restoring(process), "RESTORE nu a rămas în curs după HOME.")

    # Releul existent acceptă doar cele două GET-uri autentificate, în ordine.
    actions.account_reads(session, session.cookie)
    deadline = monotonic() + 5
    while restoring(process):
        require(monotonic() < deadline, "Citirile RESTORE nu s-au terminat în fundal.")
        sleep(.15)
    # După main.post și ieșirea workerului, cerem încă un dump al activității
    # pe firul principal, înainte ca launcherul să declanșeze onStart.
    require(stopped(activity), "Activitatea nu mai era oprită la terminarea RESTORE.")
    same_session(session, process, task)
    actions.quiet(session)
    print("PASS M018 — HOME în timpul restaurării la rece, /workspaces 200 și /me 200 "
          "terminate în fundal, aceeași instanță oprită.", flush=True)
    return activity, task


def resume(session, activity, task):
    require(b"Status: ok" in local.shell("am", "start", "-W", *roles.LAUNCH),
            "Relansarea MAIN/LAUNCHER a eșuat.")
    require(rotation.activity() == activity, "Revenirea a înlocuit procesul sau EntryActivity.")
    same_session(session, activity[0], task)
    if not select.select([session], [], [], 8)[0]:
        nodes = rotation.snapshot()
        if rotation.fields(nodes) and any(n.get("text") == login.TITLE for n in nodes):
            raise rotation.Failure("RESTORE pierdut la revenire — formular M018 fără recitire /workspaces.")
        raise rotation.Failure("La revenire lipsește noul GET /workspaces.")
    waiting = rotation.snapshot()
    require(any(n.get("text") == "Se încarcă evenimentele…" for n in waiting)
            and not any(n.get("text") in (LIST, login.EMPTY, "Deconectare") for n in waiting),
            "Lipsește starea de încărcare sau contul este vizibil înainte de recitire.")
    logout = p.events(session)
    nodes = rotation.await_screen(login.EMPTY)
    require(any(n.get("text") == LIST for n in nodes) and rotation.activity() == activity,
            "Dialogul listei nu este pe instanța inițială.")
    same_session(session, activity[0], task)
    actions.quiet(session)
    print("PASS M018 — revenire în același proces și task, exact GET /workspaces 200 apoi GET /me 200, "
          "fără POST, dialogul listei vizibil.", flush=True)
    return logout


def exercise(session):
    process = login.cold_login(session)
    login.enter_email()
    actions.login(session, local.PASSWORD, remember=True, status=200)
    login.read_account(session, process)
    actions.quiet(session)
    activity, task = background(session)
    logout = resume(session, activity, task)
    rotation.tap(logout)
    actions.exchange(session, "GET", "auth/csrf", 200)
    actions.exchange(session, "DELETE", "auth/session", 204)
    session.revoked = True
    login.welcome()
    login.qa.no_saved_session()
    require(not p.preference(), "Sesiune rămasă după logout.")
    login.read_identity(session, logged_out=True)
    actions.quiet(session)


if __name__ == "__main__":
    if len(sys.argv) != 1:
        sys.exit("Utilizare — python3 -B mobile/qa/android-login-background.py")
    signal.signal(signal.SIGTERM, signal.default_int_handler)
    # Instanță privată a driverului M018, inclusiv curățarea la eșecul regresiei.
    login.exercise = exercise
    try:
        login.run()
    except (rotation.Failure, login.intents.Failure, local.VerificationError) as error:
        sys.exit(f"FAIL M018 — {error}")
    except (Exception, KeyboardInterrupt) as error:
        sys.exit(f"FAIL M018 — {type(error).__name__}")
