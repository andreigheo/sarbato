#!/usr/bin/env python3
"""M031 localQa cu QA_SHORT_MAGIC_WAIT=true. Răspuns real 202 după HOME."""
from importlib.util import module_from_spec, spec_from_file_location
import os
from pathlib import Path
import re
import select
import signal
import socket
import sys
from time import monotonic, sleep
from types import SimpleNamespace

sys.dont_write_bytecode = True
spec = spec_from_file_location("clock", Path(__file__).with_name("android-clock.py"))
clock = module_from_spec(spec)
spec.loader.exec_module(clock)
magic, storage, limit, sent = clock.magic, clock.storage, clock.limit, clock.sent
ui, roles, ime, qa, require = clock.ui, clock.roles, clock.ime, clock.qa, clock.require
stage = "precondiții localQa"


def stopped(instance):
    # M018 și M029 au aceeași componentă. Verificăm instanța care a emis cererea.
    blocks = re.split(rb"(?m)^[ \t]*ACTIVITY[ \t]+", roles.shell("dumpsys", "activity", roles.ENTRY))[1:]
    marker = b"Local Activity " + instance + b" State:"
    return (any(marker in block and b"mStopped=true" in block and b"mResumed=false" in block
                for block in blocks) and not any(b"mResumed=true" in block for block in blocks))


def response(client):
    # Niciun octet din răspuns nu ajunge la Android înainte de confirmarea onStop.
    request, reply = bytearray(), bytearray()
    header, data = qa.forward_json(client, SimpleNamespace(sendall=request.extend))
    require(header.startswith(limit.ROUTE) and data == {"email": clock.ADDRESS}
            and not re.search(rb"(?im)^(cookie|authorization):", header), "POST M029 incorect.")
    require(limit.rotation.API[0] == "127.0.0.1" and limit.rotation.API[1] != 4000,
            "NestJS privat neconfirmat.")
    connection = re.sub(rb"(?im)^connection:[^\r\n]*\r\n", b"", header)
    with socket.create_connection(limit.rotation.API, timeout=3) as api:
        api.sendall(connection[:-2] + b"Connection: close\r\n\r\n" + request[len(header):])
        headers, result = qa.forward_json(api, SimpleNamespace(sendall=reply.extend))
    require(headers.split(b" ", 2)[1] == b"202" and b"\r\nset-cookie:" not in headers.lower()
            and result.get("data") == {"accepted": True} and result["data"]["accepted"] is True
            and limit.number(headers, b"X-RateLimit-Remaining") == 2, "Răspuns NestJS neașteptat.")
    return reply


def exercise(listener):
    global stage
    stage = "M018 → M029"
    send, process, task, instance = sent.pending.prepare(listener, clock.ADDRESS)
    clock.available()
    qa.quiet(listener)
    stage = "POST unic M029 și răspuns NestJS reținut"
    deadline = monotonic() + 11
    qa.rotation.tap(send)
    client, _ = listener.accept()
    with client:
        client.settimeout(3)
        reply = response(client)
        stage = "HOME înainte de livrarea răspunsului"
        roles.key("HOME")
        while not stopped(instance):
            sent.pending.held(listener, client, deadline)
            sleep(.12)
        require(storage.pid() == process and storage.task() == task, "Proces sau task schimbat la HOME.")
        sent.pending.held(listener, client, deadline)
        client.sendall(reply)
        delivered = monotonic()
        require(delivered < deadline, "Răspuns prea târziu pentru timeoutul Android.")

    stage = "expirare în fundal după HTTP 202"
    require(stopped(instance), "M029 nu a rămas în fundal la livrare.")
    require(not select.select([listener], [], [], max(0, delivered + 9 - monotonic()))[0],
            "Conexiune suplimentară în fundal.")
    require(monotonic() - delivered > 8 and stopped(instance)
            and storage.pid() == process and storage.task() == task, "Fundal sau termen neconfirmat.")
    qa.no_saved_session()
    require(sent.empty_inbox(clock.ADDRESS), "Livrare Mailpit în fundal.")

    stage = "relansare direct în M031"
    resumed = monotonic()
    require("Status: ok" in ime.shell("am", "start", "-W", *roles.LAUNCH), "Relansare eșuată.")
    # O singură citire nativă imediată, înainte de UI Automator. M030 are trei
    # butoane plus săgeata. Nu așteptăm o nouă expirare după relansare.
    require([kind for kind, _ in clock.buttons(instance)] == [b"ImageButton", b"Button", b"Button"],
            "Prima structură nativă nu corespunde M031.")
    clock.page(instance)
    require(monotonic() - resumed < 8 and storage.pid() == process and storage.task() == task,
            "M031 întârziat sau proces ori task schimbat.")
    qa.quiet(listener)
    qa.no_saved_session()


def run():
    require(not os.getenv("ADB_TRACE") and ui.PKG == limit.local.PKG == qa.local.PKG == "ro.sarbato.mobile.localqa"
            and ui.SERIAL == limit.local.SERIAL == qa.local.SERIAL == "emulator-5580"
            and clock.ADDRESS == "ana@example.com", "Țintă localQa incorectă.")
    magic.privacy.preflight()
    require(ui.display() == magic.login.draft.BASE and not magic.access.bound(), "Profil inițial incorect.")
    qa.no_saved_session()
    with limit.membership.private_api():
        clock.available()
        with socket.create_server(("127.0.0.1", 0), backlog=4) as listener, \
                qa.rotation.reverse(listener.getsockname()[1]):
            listener.settimeout(8)
            try:
                exercise(listener)
            finally:
                limit.login.stop_localqa()
                require(sent.empty_inbox(clock.ADDRESS), "Livrare Mailpit neașteptată.")
            qa.quiet(listener)
    magic.privacy.offline()
    qa.no_saved_session()
    print("PASS M031 — un POST, HOME înainte de HTTP 202, peste 8 s în fundal, "
          "revenire direct în M031 în aceeași instanță, fără sesiune sau livrare.")


if __name__ == "__main__":
    if len(sys.argv) != 1:
        sys.exit("Utilizare — python3 -B mobile/qa/android-clock-background.py")
    signal.signal(signal.SIGTERM, signal.default_int_handler)
    try:
        run()
    except (Exception, KeyboardInterrupt, SystemExit) as error:
        sys.exit(f"FAIL M031 — {stage} ({type(error).__name__})")
