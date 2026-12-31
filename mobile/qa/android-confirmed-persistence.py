#!/usr/bin/env python3
"""M008 localQa. Aceeași sesiune după moartea procesului, în taskul inițial."""
from contextlib import closing, contextmanager
from http.client import HTTPConnection
from importlib.util import module_from_spec, spec_from_file_location
import json
from pathlib import Path
import re
import secrets
import signal
import socket
import subprocess
import sys
from time import sleep
from types import SimpleNamespace

sys.dont_write_bytecode = True
from confirmed_ui import intents, local, open_confirmed, qa, roles, rotation

spec = spec_from_file_location("actions", Path(__file__).with_name("android-confirmed-actions.py"))
actions = module_from_spec(spec)
spec.loader.exec_module(actions)
require, shell = rotation.require, local.shell


class Session:
    """Observe the actions proxy in memory. Only the validated login may issue a cookie."""

    def __init__(self, listener):
        self.listener = listener
        self.cookie = None
        self.saved = None
        self.revoked = False

    def fileno(self):
        return self.listener.fileno()

    def accept(self):
        client, peer = self.listener.accept()
        return self.observe(client), peer

    def observe(self, client):
        login = self.cookie is None

        @contextmanager
        def request(mode):
            with client.makefile(mode) as stream:
                seen = False

                def readline(size):
                    nonlocal seen
                    line = stream.readline(size)
                    if not login and line.startswith(b"POST "):
                        raise rotation.Failure("POST suplimentar după login.")
                    if line[:7].lower() == b"cookie:":
                        require(not login and not seen and secrets.compare_digest(
                            line[7:].strip(), self.cookie), "Cookie neașteptat, duplicat sau schimbat.")
                        seen = True
                    if line == b"\r\n":
                        require(seen != login, "Cookie lipsă sau neașteptat.")
                        if seen and not self.saved:
                            # SessionStore.replace commits both keys before the first GET.
                            self.saved = preference()
                            require(self.saved, "Sesiune absentă la primul GET autentificat.")
                    return line

                yield SimpleNamespace(readline=readline, read=stream.read)

        def sendall(data):
            # qa.forward_json sends the response header separately, after actions.exchange
            # has checked the exact registration address, password and remember=true.
            if login and data.startswith(b"HTTP/") and data.split(b" ", 2)[1] == b"200":
                self.cookie = actions.login_cookie(data)
            client.sendall(data)

        # actions.exchange uses "with client:" and keeps calling the same object.
        class ObservedClient(SimpleNamespace):
            def __enter__(self):
                return self

            def __exit__(self, *_):
                client.close()

        return ObservedClient(settimeout=client.settimeout, makefile=request, sendall=sendall)

    def revoke(self):
        # Failure only. Never log in again or use a cookie read from device storage.
        headers = {"Cookie": self.cookie, "Accept": "application/json"}
        with closing(HTTPConnection(*rotation.API, timeout=8)) as api:
            api.request("GET", "/api/v1/auth/csrf", headers=headers)
            response = api.getresponse()
            if response.status == 401:
                return
            require(response.status == 200, "Nu am putut obține CSRF pentru curățare.")
            headers["X-CSRF-Token"] = json.load(response)["data"]["token"]
            api.request("DELETE", "/api/v1/auth/session", headers=headers)
            require(api.getresponse().status == 204, "Revocarea sesiunii de test a eșuat.")


def preference(remove=None):
    # Only a fingerprint of a session-only file leaves run-as. Never touch another
    # preference, a backup or a file changed since the successful test login.
    script = br"""
        f=shared_prefs/access.xml
        [ ! -L "$f" ] && [ ! -e "$f.bak" ] || exit 1
        [ -e "$f" ] || exit 0
        [ -f "$f" ] && [ -r "$f" ] || exit 1
        grep -Eq 'name="session(Id)?"' "$f" || { [ "$?" = 1 ] && exit 0; exit 1; }
        value='<stringname="session">v2:[A-Za-z0-9+/=]+</string>'
        identity='<stringname="sessionId">[a-f0-9-]{36}</string>'
        sed '/^<?xml /d' "$f" | tr -d ' \t\r\n' |
            grep -Eq "^<map>($value$identity|$identity$value)</map>$" || exit 1
        digest=$(sha256sum "$f" | cut -d ' ' -f 1) || exit 1
    """
    if remove is None:
        script += b'echo "$digest"\n'
    else:
        require(re.fullmatch(rb"[0-9a-f]{64}", remove), "Amprentă locală invalidă.")
        script += b'[ "$digest" = "' + remove + b'" ] || exit 1\nrm "$f"\n'
    result = subprocess.run(["adb", "-s", local.SERIAL, "shell", "-T", "run-as", local.PKG, "sh"],
                            input=script, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, timeout=8)
    digest = result.stdout.strip()
    require(result.returncode == 0 and (not digest or re.fullmatch(rb"[0-9a-f]{64}", digest)),
            "Preferințe necunoscute sau modificate. Curățarea nu este sigură.")
    return digest


def task():
    records = shell("dumpsys", "activity", "activities")
    ids = set(re.findall(rb"ActivityRecord\{[^}\n]*\s" + re.escape(roles.ENTRY.encode())
                         + rb"\s+t(\d+)\b", records))
    require(len(ids) == 1, "Taskul EntryActivity lipsește sau este ambiguu.")
    return ids.pop()


def pid():
    return shell(f"pidof {local.PKG} || true").strip()


def background_kill(process, original):
    require(task() == original and pid() == process, "Procesul sau taskul s-a schimbat.")
    roles.key("HOME")
    for _ in range(25):
        dump = shell("dumpsys", "activity", roles.ENTRY)
        if b"mResumed=false" in dump and b"mStopped=true" in dump:
            break
        sleep(.2)
    else:
        raise rotation.Failure("Activitatea nu este oprită în fundal. Nu execut am kill.")
    require(pid() == process and task() == original, "Țintă schimbată înainte de am kill.")
    shell("am", "kill", "--user", "current", local.PKG)
    for _ in range(30):
        if not pid():
            return
        sleep(.2)
    raise rotation.Failure("Android nu a oprit procesul localQa.")


def events(session):
    actions.account_reads(session, session.cookie)
    _, nodes = intents.wait_for(local, "TextView", "Evenimentele mele", timeout=20)
    logout = actions.button(nodes, "Deconectare")
    require(logout.get("enabled") == logout.get("clickable") == "true",
            "Dialogul nu permite deconectarea.")
    actions.quiet(session)
    return logout


def exercise(session, process, original):
    qa.no_saved_session()
    require(not preference(), "Exista deja o sesiune sau un identificator local.")
    actions.login(session, local.PASSWORD, remember=True, status=200)
    require(session.cookie, "Cookie de login neconfirmat.")
    events(session)
    require(session.saved and preference() == session.saved, "Sesiune schimbată înainte de HOME.")
    print("PASS M008 — login remember=true, GET /workspaces 200 apoi GET /me 200, sesiune salvată.", flush=True)

    background_kill(process, original)
    require(task() == original and preference() == session.saved,
            "Taskul sau sesiunea salvată nu au supraviețuit procesului.")
    actions.quiet(session)
    require(b"Status: ok" in shell("am", "start", "-W", *roles.LAUNCH),
            "Relansarea MAIN/LAUNCHER a eșuat.")
    logout = events(session)
    new_pid, _ = rotation.activity()
    require(new_pid != process and task() == original and pid() == new_pid,
            "Nu s-a confirmat un proces nou în taskul inițial.")
    require(preference() == session.saved, "Sesiune schimbată înainte de logout.")
    print("PASS M008 — proces nou, același task, GET /workspaces 200 apoi GET /me 200 "
          "cu aceeași sesiune, fără alt POST.", flush=True)

    rotation.tap(logout)
    actions.exchange(session, "GET", "auth/csrf", 200)
    actions.exchange(session, "DELETE", "auth/session", 204)
    session.revoked = True
    _, nodes = intents.wait_for(local, "Button", "Am o invitație")
    require({"Creează un cont", actions.LOGIN} <= {n.get("text") for n in nodes}
            and not rotation.fields(nodes), "Nu s-a revenit la M002.")
    qa.no_saved_session()
    require(not preference(), "Identificator rămas în preferințe după logout.")
    actions.quiet(session)
    print("PASS M008 — logout 204, M002 și preferințe fără sesiune.", flush=True)


def cleanup(session, original):
    try:
        if not session.revoked:
            session.revoke()
    finally:
        current = preference()
        if current:
            require(current == session.saved, "Sesiune neidentificată. Preferințele rămân intacte.")
            running = pid()
            if running:
                background_kill(running, original)
            require(not pid(), "Aplicația a repornit înainte de curățare.")
            preference(remove=current)
        qa.no_saved_session()
        require(not preference(), "Identificator rămas după curățare.")


def run():
    open_confirmed()
    process, _ = rotation.activity()
    original = task()
    with socket.create_server(("127.0.0.1", 0), backlog=4) as listener, \
            rotation.reverse(listener.getsockname()[1]):
        listener.settimeout(15)
        session = Session(listener)
        try:
            exercise(session, process, original)
        except BaseException:
            if session.cookie:
                try:
                    cleanup(session, original)
                except Exception:
                    print("FAIL M008 — curățarea sesiunii proprii nu a putut fi confirmată.",
                          file=sys.stderr, flush=True)
            raise
        finally:
            session.cookie = session.saved = None


if __name__ == "__main__":
    signal.signal(signal.SIGTERM, signal.default_int_handler)
    try:
        run()
    except (rotation.Failure, intents.Failure, local.VerificationError, RuntimeError) as error:
        sys.exit(f"FAIL M008 — {error}")
    except (Exception, KeyboardInterrupt) as error:
        sys.exit(f"FAIL M008 — {type(error).__name__}")
