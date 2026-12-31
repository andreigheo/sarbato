#!/usr/bin/env python3
"""M008 localQa. Gboard Done, login suspendat în timpul recreării, sesiune volatilă."""
from concurrent.futures import ThreadPoolExecutor
from importlib.util import module_from_spec, spec_from_file_location
from pathlib import Path
import re
import secrets
import select
import signal
import socket
import sys
from threading import Event
from time import monotonic, sleep

sys.dont_write_bytecode = True
from android_profiles import _access, _load
from confirmed_ui import ADDRESS, intents, local, open_confirmed, qa, rotation

spec = spec_from_file_location("persistence", Path(__file__).with_name("android-confirmed-persistence.py"))
persistence = module_from_spec(spec)
spec.loader.exec_module(persistence)
actions, require = persistence.actions, rotation.require
form = _load("errors")
ime = form.ui
GBOARD = "com.google.android.inputmethod.latin/"
HOLD = 6.5


class Pending(persistence.Session):
    """Reuse the login cookie observer. This account must never have a disk session."""

    def __init__(self, listener):
        super().__init__(listener)
        self.ready = Event()
        self.release = Event()
        self.started = None
        self.elapsed = None

    def observe(self, client):
        if self.cookie is not None:
            # The persistent observer requires a saved cookie. For a transient session
            # compare in RAM and leave the full exchange to actions.exchange.
            try:
                client.settimeout(4)
                deadline = monotonic() + 4
                while True:
                    data = client.recv(32768, socket.MSG_PEEK)
                    require(data and not data.startswith(b"POST "), "POST suplimentar sau conexiune închisă.")
                    header, end, _ = data.partition(b"\r\n\r\n")
                    if end:
                        break
                    require(len(data) < 32768 and monotonic() < deadline, "Antet autentificat incomplet.")
                    sleep(.02)
                cookies = [line[7:].strip() for line in header.split(b"\r\n")
                           if line[:7].lower() == b"cookie:"]
                require(len(cookies) == 1 and secrets.compare_digest(cookies[0], self.cookie),
                        "Sesiunea nu corespunde loginului inițial.")
                if header.startswith(b"DELETE "):
                    require(re.search(rb"(?im)^x-csrf-token:[ \t]*\S+", header), "Token CSRF absent.")
                return client
            except BaseException:
                client.close()
                raise

        observed = super().observe(client)
        forward = observed.sendall

        def delayed(data):
            # qa.forward_json has received the complete NestJS response before
            # writing its header. Hold the first byte only for the UI checks.
            if self.started is None and data.startswith(b"HTTP/") and data.split(b" ", 2)[1] == b"200":
                self.started = monotonic()
                self.ready.set()
                self.release.wait(HOLD)
                self.elapsed = monotonic() - self.started
            forward(data)

        observed.sendall = delayed
        return observed


def prepare(session):
    _, _, check = actions.form()
    rotation.tap(check)
    nodes, password, _ = actions.form(remember=False)
    require(not password.get("text"), "Parola inițială nu este goală.")
    full = ime.bottom([n.attrib for n in nodes])
    require(full == 1025, "Înălțime neașteptată pentru formular.")
    form.enter([n.attrib for n in nodes], "Parolă", local.PASSWORD)
    sleep(1.7)
    _access.put("secure", ime.SETTING, "1")
    sleep(.5)
    if not 0 < ime.ime_top() < full - ime.TARGET:
        ime.tap(ime.snapshot(), "EditText", "Parolă")
    ime.wait_for_ime(full)
    nodes = ime.focused("Parolă", full)
    field = ime.find(nodes, "EditText", "Parolă")
    require(field["password"] == "true" and field["text"] in {c * len(local.PASSWORD) for c in "•●*"},
            "Parola nu a rămas mascată.")
    require(ime.bottom(nodes) == ime.ime_top(), "Gboard nu este andocat la formular.")
    state = ime.ime(True)
    for block in state.split("imeOptions=")[1:]:
        options = re.match(r"(0x[\da-fA-F]+|\d+)", block)
        field_id = re.search(r"\bfieldId=(0x[\da-fA-F]+|\d+)", block)
        if options and field_id and int(field_id[1], 0) == 202 and f"packageName={local.PKG}" in block:
            require(GBOARD in state and int(options[1], 0) & 255 == 6, "Gboard nu oferă Gata pe Parolă.")
            break
    else:
        raise rotation.Failure("EditorInfo indisponibil pentru Parolă.")
    actions.quiet(session)
    return full


def while_pending(session, original):
    # Avoid a slow UIAutomator dump while the server response is held. Back must
    # reach EntryActivity, not the keyboard. Check both sides of the transition.
    deadline = session.started + HOLD
    while b"mInputShown=true" in local.shell("dumpsys", "input_method") and monotonic() < deadline:
        sleep(.1)
    ime.ime(False)
    require(rotation.activity() == original and monotonic() < deadline, "Loginul nu mai este în așteptare.")
    local.shell("input", "keyevent", "KEYCODE_BACK")
    sleep(.4)
    require(rotation.activity() == original, "Înapoi a închis sau a înlocuit activitatea în așteptare.")
    require(monotonic() < deadline, "Fereastra de recreare a expirat.")
    local.shell("cmd", "uimode", "night", "yes")
    while monotonic() < deadline:
        sleep(.15)
        try:
            process, instance = rotation.activity()
        except rotation.Failure:
            continue
        require(process == original[0], "Procesul s-a schimbat în timpul loginului.")
        if instance != original[1] and local.shell("cmd", "uimode", "night").split()[-1:] == [b"yes"]:
            require(not select.select([session], [], [], 0)[0], "Cerere suplimentară înainte de răspuns.")
            require(monotonic() < deadline and session.elapsed is None, "Recreare după eliberarea răspunsului.")
            return process, instance
    raise rotation.Failure("Recrearea nu s-a confirmat înainte de eliberarea răspunsului.")


def exercise(session):
    full = prepare(session)
    original = rotation.activity()
    # Same real Gboard key as android-confirmed-layout.py, with IME_ACTION_DONE.
    ime.shell("input", "tap", "460", str(full - 36))
    with ThreadPoolExecutor(max_workers=1) as pool:
        worker = pool.submit(actions.exchange, session, "POST", "auth/sessions", 200,
                             {"email": ADDRESS, "password": local.PASSWORD, "remember": False})
        try:
            deadline = monotonic() + 12
            while not session.ready.wait(.1):
                if worker.done():
                    worker.result()
                    raise rotation.Failure("Răspunsul de login nu a fost reținut.")
                require(monotonic() < deadline, "Nu s-a primit răspunsul real de login.")
            recreated = while_pending(session, original)
        finally:
            session.release.set()
        worker.result()
    require(session.cookie and 0 < session.elapsed < 8, "Întârzierea loginului nu respectă limita.")
    logout = persistence.events(session)
    require(rotation.activity() == recreated, "Dialogul de evenimente nu este pe activitatea recreată.")
    qa.no_saved_session()
    require(not persistence.preference(), "Sesiune sau identificator persistent cu remember=false.")
    print(f"PASS M008 — Gata Gboard, Înapoi blocat, recreare în {session.elapsed:.2f} s, "
          "un POST 200 și GET 200 cu aceeași sesiune volatilă.", flush=True)

    rotation.tap(logout)
    actions.exchange(session, "GET", "auth/csrf", 200)
    actions.exchange(session, "DELETE", "auth/session", 204)
    session.revoked = True
    _, nodes = intents.wait_for(local, "Button", "Am o invitație")
    require({"Creează un cont", actions.LOGIN} <= {n.get("text") for n in nodes}
            and not rotation.fields(nodes), "Nu s-a revenit la M002.")
    qa.no_saved_session()
    require(not persistence.preference(), "Preferințe de sesiune după logout.")
    actions.quiet(session)


def run():
    saved = _access.get("secure", ime.SETTING)
    require(saved == "0" and _access.get("secure", "default_input_method").startswith(GBOARD),
            "Sunt necesare tastatura fizică și Gboard implicit.")
    open_confirmed()
    try:
        with socket.create_server(("127.0.0.1", 0), backlog=4) as listener, \
                rotation.reverse(listener.getsockname()[1]):
            listener.settimeout(10)
            session = Pending(listener)
            try:
                exercise(session)
            finally:
                try:
                    if session.cookie and not session.revoked:
                        session.revoke()
                finally:
                    session.cookie = None
    finally:
        try:
            _access.put("secure", ime.SETTING, saved)
            require(_access.get("secure", ime.SETTING) == saved, "Setarea IME nu s-a restaurat.")
        finally:
            local.shell("cmd", "uimode", "night", "no")
            require(local.shell("cmd", "uimode", "night").split()[-1:] == [b"no"],
                    "Tema inițială nu s-a restaurat.")
    print("PASS M008 — logout CSRF 204, M002, fără alt POST, tema și tastatura restaurate.", flush=True)


if __name__ == "__main__":
    signal.signal(signal.SIGTERM, signal.default_int_handler)
    try:
        run()
    except (rotation.Failure, intents.Failure, local.VerificationError, RuntimeError) as error:
        sys.exit(f"FAIL M008 — {error}")
    except (Exception, KeyboardInterrupt) as error:
        sys.exit(f"FAIL M008 — {type(error).__name__}")
