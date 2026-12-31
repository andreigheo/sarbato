#!/usr/bin/env python3
"""M031 localQa cu QA_SHORT_MAGIC_WAIT=true — expirare cu procesul oprit."""
from importlib.util import module_from_spec, spec_from_file_location
import os
from pathlib import Path
import re
import select
import signal
import socket
import sys
from time import monotonic, sleep

sys.dont_write_bytecode = True
spec = spec_from_file_location("clock", Path(__file__).with_name("android-clock.py"))
clock = module_from_spec(spec)
spec.loader.exec_module(clock)
pending, limit, storage = clock.sent.pending, clock.limit, clock.storage
magic, ui, ime, roles, qa, require = clock.magic, clock.ui, clock.ime, clock.roles, clock.qa, clock.require
PKG = "ro.sarbato.mobile.localqa"
TTL = 8
stage = "precondiții"


def background(listener, process, task, instance, deadline):
    # POST este deja închis. Spre deosebire de interrupt_process, urmărim
    # numai listenerul și cerem ca M030 să existe încă la trecerea în fundal.
    require([kind for kind, _ in clock.buttons(instance)] == [b"ImageButton"] + [b"Button"] * 4,
            "M030 nu mai este activ înainte de HOME.")
    roles.key("HOME")
    marker = b"Local Activity " + instance + b" State:"
    while monotonic() < deadline:
        dump = roles.shell("dumpsys", "activity", roles.ENTRY)
        blocks = re.split(rb"(?m)^[ \t]*ACTIVITY[ \t]+", dump)[1:]
        if b"mResumed=true" not in dump and any(
                marker in b and b"mStopped=true" in b and b"mResumed=false" in b for b in blocks):
            break
        sleep(.1)
    else:
        raise RuntimeError("M030 nu s-a oprit în fundal înainte de expirare.")
    require(storage.pid() == process and storage.task() == task and monotonic() < deadline
            and not select.select([listener], [], [], 0)[0],
            "Țintă schimbată, termen depășit sau cerere suplimentară înainte de am kill.")
    ime.shell("am", "kill", "--user", "current", PKG)
    while storage.pid():
        require(monotonic() < deadline, "Procesul localQa a supraviețuit până la expirare.")
        sleep(.1)
    require(monotonic() < deadline and storage.task() == task,
            "Oprirea procesului înainte de expirare în taskul inițial nu s-a confirmat.")


def exercise(listener):
    global stage
    stage = "M018 → M029 → POST 202"
    send, process, task, instance = pending.prepare(listener, clock.ADDRESS)
    clock.available()
    require(limit.rotation.API[0] == "127.0.0.1" and limit.rotation.API[1] != 4000,
            "Instanța NestJS izolată nu este confirmată.")
    qa.quiet(listener)
    qa.rotation.tap(send)
    limit.exchange(listener, 1, clock.ADDRESS)
    accepted = monotonic()
    pending.actions.magic_sent(clock.ADDRESS, instance)

    stage = "HOME și am kill localQa înainte de expirare"
    background(listener, process, task, instance, accepted + TTL)
    stopped = monotonic()
    qa.no_saved_session()
    require(not select.select([listener], [], [], max(0, stopped + TTL - monotonic()))[0],
            "Cerere API repetată în fundal.")
    require(not storage.pid() and storage.task() == task, "Proces repornit sau task pierdut înainte de relansare.")
    print("PASS M030 — HOME, proces oprit înainte de expirare, task păstrat după 8 s.", flush=True)

    stage = "relansare MAIN/LAUNCHER direct în M031"
    launched = monotonic()
    require("Status: ok" in ime.shell("am", "start", "-W", *roles.LAUNCH), "Relansare eșuată.")
    qa.quiet(listener)
    current = storage.pid()
    require(current.isdigit() and current != process and storage.task() == task,
            "Relansarea nu a creat un proces nou în același task.")
    restored = magic.active_entry()
    # Prima inspecție trebuie să găsească deja M031. Nu așteptăm încă o expirare.
    require([kind for kind, _ in clock.buttons(restored)] == [b"ImageButton", b"Button", b"Button"]
            and monotonic() - launched < TTL, "M031 nu s-a restaurat direct înainte de un nou termen de 8 s.")
    items = clock.page(restored)
    qa.no_saved_session()
    qa.quiet(listener)

    stage = "săgeată Înapoi → M029"
    roles.click(items[clock.BACK])
    pending.actions.magic_form(clock.ADDRESS)
    require(magic.active_entry() == restored and storage.pid() == current and storage.task() == task,
            "Săgeata a schimbat instanța, procesul sau taskul.")
    qa.no_saved_session()
    qa.quiet(listener)


def run():
    require(not os.getenv("ADB_TRACE") and ui.PKG == ime.PKG == qa.local.PKG == limit.local.PKG == PKG
            and ui.SERIAL == ime.SERIAL == qa.local.SERIAL == limit.local.SERIAL == "emulator-5580"
            and clock.ADDRESS == "ana@example.com", "Țintă localQa sau adresă incorectă.")
    magic.privacy.preflight()
    require(ui.display() == magic.login.draft.BASE and not magic.access.bound(), "Profil inițial incorect.")
    qa.no_saved_session()
    with limit.membership.private_api():
        clock.available()
        with socket.create_server(("127.0.0.1", 0), backlog=4) as listener, \
                qa.rotation.reverse(listener.getsockname()[1]):
            listener.settimeout(12)
            try:
                exercise(listener)
            finally:
                limit.login.stop_localqa()
                require(clock.sent.empty_inbox(clock.ADDRESS), "Livrare Mailpit neașteptată.")
            qa.quiet(listener)
    magic.privacy.offline()
    qa.no_saved_session()
    print("PASS M031 — proces nou, același task, adresă restaurată, săgeată spre M029, "
          "un singur POST 202, fără livrare sau sesiune.")


if __name__ == "__main__":
    if len(sys.argv) != 1:
        sys.exit("Utilizare — python3 -B mobile/qa/android-clock-recreate.py")
    signal.signal(signal.SIGTERM, signal.default_int_handler)
    try:
        run()
    except (RuntimeError, magic.privacy.Failure, qa.rotation.Failure, qa.intents.Failure,
            qa.local.VerificationError) as error:
        sys.exit(f"FAIL M031 — {stage} — {error}")
    except (Exception, KeyboardInterrupt) as error:
        sys.exit(f"FAIL M031 — {stage} — {type(error).__name__}")
