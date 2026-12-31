#!/usr/bin/env python3
"""M030 localQa — recreare și redeschidere în timpul unui singur POST fără răspuns."""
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


def load(name):
    spec = spec_from_file_location(name, Path(__file__).with_name(f"android-{name}.py"))
    module = module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


offline = load("magic-offline")
reopen = load("verification-reopen")
invalid, privacy, share = offline.invalid, offline.privacy, offline.share
local, rotation, require = invalid.local, invalid.rotation, invalid.require
BUSY = "Se verifică…"
stage = "precondiții offline"


def held(listener, client, deadline, wait=0):
    # The full POST has been consumed. Readability now means EOF, extra bytes
    # on the first socket or another connection waiting to be accepted.
    require(not select.select([listener, client], [], [], wait)[0],
            "Conexiune suplimentară sau transport întrerupt prematur.")
    require(monotonic() < deadline, "Fereastra de citire a expirat.")


def next_instance(previous, listener, client, deadline):
    while True:
        held(listener, client, deadline)
        current = reopen.resumed()
        if current and current != previous:
            require(current[0] == previous[0], "Procesul localQa a fost înlocuit.")
            return current
        sleep(.1)


def confirmation(instance, *, recreated):
    # Include disabled controls. Only two UI dumps are needed inside the 12 s timeout.
    nodes = rotation.snapshot()
    require(reopen.resumed() == instance and not rotation.fields(nodes)
            and any(n.get("text") == invalid.TITLE for n in nodes)
            and not any(invalid.MARKER in value for n in nodes for value in n.attrib.values()),
            "Instanța sau ecranul confirmării nu corespunde.")
    buttons = [n for n in nodes if n.get("class") == "android.widget.Button"
               and n.get("text") in (BUSY, invalid.LOGIN)]
    require(len(buttons) == 1 and buttons[0].get("enabled") in ("true", "false"),
            "Lipsește acțiunea unică de confirmare.")
    button = buttons[0]
    if recreated:
        require(button.get("text") == BUSY and button.get("enabled") == "false"
                and rotation.label(nodes, invalid.REMEMBER).get("enabled") == "false"
                and rotation.label(nodes, "Înapoi").get("enabled") == "false"
                and not any(n.get("text") == offline.OFFLINE for n in nodes),
                "Cererea în curs nu a supraviețuit recreării.")
    return button


def exercise(listener):
    global stage
    stage = "deschidere sintetică prin ShareTestActivity"
    share.private_share(invalid.VALID)
    _, nodes = invalid.intents.wait_for(local, "Button", invalid.LOGIN)
    login = offline.check_page(nodes, failed=False)
    original = reopen.resumed()
    require(original, "Prima instanță nu este activă.")
    share.quiet(listener)

    stage = "primul POST de schimb"
    listener.settimeout(4)
    deadline = monotonic() + 11.5
    privacy.tap(login)
    client, _ = listener.accept()
    with client:
        client.settimeout(2)
        # Discard both chunks in memory. No upstream socket or HTTP reply.
        header, payload = share.qa.forward_json(client, SimpleNamespace(sendall=lambda _: None))
        require(header.startswith(b"POST /api/v1/auth/magic-link-exchanges HTTP/")
                and not re.search(rb"(?im)^(cookie|authorization):", header)
                and payload == {"token": invalid.MARKER}, "Contract de schimb incorect.")
        held(listener, client, deadline)

        stage = "recreare cu schimbul în curs"
        local.shell("cmd", "uimode", "night", "yes")
        recreated = next_instance(original, listener, client, deadline)
        require(local.shell("cmd", "uimode", "night").split()[-1:] == [b"yes"],
                "Tema întunecată nu a fost aplicată.")
        confirmation(recreated, recreated=True)
        held(listener, client, deadline)

        stage = "redeschidere în același proces"
        share.private_share(invalid.VALID, separate_task=True)
        current = next_instance(recreated, listener, client, deadline)
        require(current != original, "Redeschiderea nu a produs o instanță nouă.")
        button = confirmation(current, recreated=False)
        held(listener, client, deadline)
        if button.get("enabled") == "true":
            stage = "apăsare la redeschidere fără al doilea POST"
            require(button.get("text") == invalid.LOGIN, "Control activ neașteptat.")
            privacy.tap(button)
        held(listener, client, deadline, wait=.8)
    # Only the close above interrupts the first request. Watch for delayed retries too.
    stage = "închidere fără răspuns și verificarea dublurilor"
    require(monotonic() < deadline, "Închidere prea târzie pentru a exclude timeoutul.")
    share.quiet(listener)
    share.qa.no_saved_session()
    share.quiet(listener)


def run():
    require(not os.getenv("ADB_TRACE") and local.PKG == privacy.local.PKG == "ro.sarbato.mobile.localqa"
            and local.SERIAL == privacy.local.SERIAL == reopen.local.SERIAL == "emulator-5580"
            and share.TARGET == reopen.link.TARGET and re.fullmatch(r"[A-Za-z0-9_-]{43}", invalid.MARKER)
            and invalid.VALID == "http://127.0.0.1:3000/magic-link?token=" + invalid.MARKER,
            "Profil sau marker sintetic incorect.")
    privacy.preflight()
    share.qa.no_saved_session()
    require(local.shell("cmd", "uimode", "night").split()[-1:] == [b"no"], "Tema inițială trebuie să fie luminoasă.")
    try:
        with socket.create_server(("127.0.0.1", 0), backlog=4) as listener, \
                rotation.reverse(listener.getsockname()[1]):
            exercise(listener)
        privacy.offline()
    finally:
        try:
            local.shell("am", "force-stop", local.PKG)
        finally:
            local.shell("cmd", "uimode", "night", "no")
            require(local.shell("cmd", "uimode", "night").split()[-1:] == [b"no"], "Tema nu s-a restaurat.")
    print("PASS M030 — POST sintetic unic, confirmare blocată la recreare, redeschidere în același "
          "proces fără conexiuni suplimentare, transport închis fără răspuns și fără sesiune salvată.")


if __name__ == "__main__":
    if len(sys.argv) != 1:
        sys.exit("Utilizare — python3 -B mobile/qa/android-magic-busy.py")
    signal.signal(signal.SIGTERM, signal.default_int_handler)
    try:
        run()
    except (Exception, KeyboardInterrupt) as error:
        sys.exit(f"FAIL M030 — {stage} ({type(error).__name__})")
