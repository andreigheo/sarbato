#!/usr/bin/env python3
"""M033 localQa — NestJS acceptă resetarea, dar Android primește doar un 502 local."""
from importlib.util import module_from_spec, spec_from_file_location
import os
from pathlib import Path
import re
import select
import signal
import socket
import sys
from time import monotonic
from types import SimpleNamespace

sys.dont_write_bytecode = True
spec = spec_from_file_location("resume", Path(__file__).with_name("android-reset-resume.py"))
resume = module_from_spec(spec)
spec.loader.exec_module(resume)
magic, storage, membership = resume.magic, resume.storage, resume.membership
interrupted = magic.entry.errors.load("reset-interrupted")
local, rotation, qa, actions = resume.local, resume.rotation, resume.qa, resume.actions
ADDRESS, require = resume.ADDRESS, resume.require
UNAVAILABLE = "Serviciul nu este disponibil momentan. Încearcă din nou."
stage = "precondiții localQa"


class BufferedClient:
    """actions.exchange citește cererea reală. Numai răspunsul rămâne în RAM."""

    def __init__(self, client):
        self.makefile = client.makefile
        self.settimeout = client.settimeout
        self.reply = bytearray()

    def sendall(self, data):
        self.reply.extend(data)

    def __enter__(self):
        return self

    def __exit__(self, *exc):
        # Socketul Android aparține releului, care îl închide după eroarea 502.
        self.reply.clear()


def gateway(listener, send, instance):
    global stage
    stage = "POST unic și 202 real de la NestJS"
    started = monotonic()
    rotation.tap(send)
    client, peer = listener.accept()
    with client:
        # exchange validează ruta, corpul, absența autentificării, 202, accepted și lipsa cookie-ului.
        relay = SimpleNamespace(accept=lambda: (BufferedClient(client), peer))
        actions.exchange(relay, "POST", "auth/" + actions.RESET_ROUTE, 202, {"email": ADDRESS})
        accepted = monotonic()
        stage = "202 reținut înainte de eroarea locală"
        interrupted.waiting(ADDRESS)
        require(actions.active_entry(editor_id=321) == instance, "M032 a fost înlocuit prematur.")
        # Separăm eroarea de 202 și de apăsare peste toleranța contorului, sub timeoutul de 12 s.
        deadline = started + 11
        require(accepted + 4 < deadline, "Răspuns NestJS prea târziu pentru proba 502.")
        require(not select.select([listener, client], [], [], max(0, accepted + 4 - monotonic()))[0],
                "Conexiune suplimentară, date noi sau închidere prematură.")
        interrupted.pending.held(listener, client, deadline)
        stage = "502 Bad Gateway local"
        before = monotonic()
        client.sendall(b"HTTP/1.1 502 Bad Gateway\r\nContent-Length: 0\r\nConnection: close\r\n\r\n")
        after = monotonic()
        require(after < deadline, "Eroarea 502 nu se poate distinge de timeout.")
    return before, after


def exercise(listener):
    global stage
    stage = "M018 → M032 și destinatar absent"
    send, process, task, instance = interrupted.prepare(listener, ADDRESS)
    resume.absent()
    qa.quiet(listener)
    pause_start = gateway(listener, send, instance)
    stage = "dialog de serviciu indisponibil și revenire la M032"
    qa.quiet(listener)
    actions.dismiss(UNAVAILABLE)
    form = actions.reset_form(ADDRESS)
    require(actions.active_entry(editor_id=321) == instance, "Instanța M032 s-a schimbat după 502.")
    qa.quiet(listener)
    stage = "reîncercare în pauza incertă de 60 s de la 502"
    seconds = interrupted.retry_during_pause(listener, form, ADDRESS, instance, pause_start)
    require(storage.pid() == process and storage.task() == task, "Proces sau task schimbat.")
    qa.no_saved_session()
    qa.quiet(listener)
    return seconds


def run():
    global stage
    require(not os.getenv("ADB_TRACE") and local.PKG == magic.ui.PKG == interrupted.ui.PKG == "ro.sarbato.mobile.localqa"
            and local.SERIAL == magic.ui.SERIAL == interrupted.ui.SERIAL == "emulator-5580"
            and actions.rotation is membership.rotation is rotation
            and re.fullmatch(r"r[0-9a-f]{12}@qa\.test", ADDRESS), "Configurare localQa incorectă.")
    magic.privacy.preflight()
    require(magic.ui.display() == magic.login.draft.BASE and not magic.access.bound(), "Profil incorect.")
    qa.no_saved_session()
    stage = "NestJS privat"
    with membership.private_api():
        host, port = rotation.API
        require(host == "127.0.0.1" and port != 4000 and membership.api._BASE == f"http://{host}:{port}/api/v1",
                "Instanța privată nu a fost confirmată.")
        with socket.create_server(("127.0.0.1", 0), backlog=4) as listener, \
                rotation.reverse(listener.getsockname()[1]):
            listener.settimeout(10)
            try:
                seconds = exercise(listener)
            finally:
                resume.login.stop_localqa()
            qa.quiet(listener)
        stage = "absența livrării și a sesiunii"
        resume.absent()
        qa.no_saved_session()
    magic.privacy.offline()
    print(f"PASS M033 — un POST 202 real, 502 local, serviciu indisponibil, pauză incertă "
          f"cu {seconds} s rămase, fără al doilea POST, livrare sau sesiune.")


if __name__ == "__main__":
    if len(sys.argv) != 1:
        sys.exit("Utilizare — python3 -B mobile/qa/android-reset-lost.py")
    signal.signal(signal.SIGTERM, signal.default_int_handler)
    try:
        run()
    except (Exception, KeyboardInterrupt, SystemExit) as error:
        sys.exit(f"FAIL M033 — {stage} ({type(error).__name__})")
