#!/usr/bin/env python3
"""M047 localQa. Reopen the same synthetic link during one unanswered POST."""
from importlib.util import module_from_spec, spec_from_file_location
import os
from pathlib import Path
import re
import secrets
import select
import signal
import socket
import sys
from time import monotonic, sleep
from urllib.parse import quote

sys.dont_write_bytecode = True
spec = spec_from_file_location("pending", Path(__file__).with_name("android-verification-link-pending.py"))
pending = module_from_spec(spec)
spec.loader.exec_module(pending)
link, privacy, rotation = pending.link, pending.privacy, pending.rotation
local, require = pending.local, pending.require


def resumed():
    # The outgoing instance may still be listed. Read the PID and Java instance
    # from the same ACTIVITY block as mResumed, never from the first match.
    dump = local.shell("dumpsys", "activity", link.TARGET)
    active = []
    for block in re.split(rb"(?m)^[ \t]*ACTIVITY[ \t]+", dump)[1:]:
        header = block.split(b"\n", 1)[0]
        if not header.startswith(link.TARGET.encode() + b" ") or b"mResumed=true" not in block:
            continue
        pid = re.search(rb"\bpid=(\d+)", header)
        instance = re.search(rb"Local Activity ([0-9a-fA-F]+) State:", block)
        require(pid and instance, "Identitatea activității este incompletă.")
        active.append((pid[1], instance[1]))
    return active[0] if len(active) == 1 else None


def reopen(listener, url):
    link.private_share(url)
    button = link.preview(pending.ADDRESS)
    original = resumed()
    require(original, "Prima activitate de verificare nu este identificabilă.")
    link.quiet(listener)
    # Keep only two UI dumps inside SarbatoApi's 12 s read timeout.
    deadline = monotonic() + 11.5
    rotation.tap(button)
    listener.settimeout(4)
    client, _ = listener.accept()
    with client:
        pending.receive_post(client)
        pending.check_page(rotation.snapshot(), pending=True)
        link.private_share(url, separate_task=True)
        while True:
            current = resumed()
            if current and current != original:
                break
            require(monotonic() < deadline - 2, "Redeschiderea externă nu a produs o instanță nouă.")
            sleep(.1)
        require(current[0] == original[0], "Procesul s-a schimbat la redeschidere.")
        pending.check_page(rotation.snapshot(), pending=True)
        require(resumed() == current, "Instanța redeschisă nu a rămas în prim-plan.")
        require(not select.select([listener, client], [], [], 0)[0],
                "Conexiune închisă prematur sau cerere suplimentară la redeschidere.")
        require(monotonic() < deadline, "Fereastra de verificare înainte de timeout a expirat.")
    # Closing the original connection is the only stimulus for the offline error.
    pending.check_page(rotation.await_screen(link.qa.OFFLINE), pending=False)
    require(resumed() == current, "Eroarea de internet nu a revenit în instanța redeschisă.")
    link.quiet(listener)


def run():
    require(local.PKG == link.PKG == "ro.sarbato.mobile.localqa"
            and local.SERIAL == privacy.local.SERIAL == "emulator-5580"
            and not os.getenv("ADB_TRACE"), "Este necesar localQa pe Sarbato fără ADB_TRACE.")
    privacy.preflight()
    link.qa.no_saved_session()
    marker = secrets.token_urlsafe(32)
    url = link.ORIGIN + "/verify-email?token=" + marker + "&email=" + quote(pending.ADDRESS, safe="")
    try:
        with socket.create_server(("127.0.0.1", 0), backlog=4) as listener, \
                rotation.reverse(listener.getsockname()[1]):
            reopen(listener, url)
            link.qa.no_saved_session()
            link.check_history(marker)
            link.quiet(listener)
        privacy.offline()
    finally:
        local.shell("am", "force-stop", link.PKG)
    print("PASS M047 — același link redeschis în același proces, un singur POST, "
          "comenzi inactive în ambele instanțe, eroare de internet și comenzi reactivate.")


if __name__ == "__main__":
    signal.signal(signal.SIGTERM, signal.default_int_handler)
    try:
        run()
    except (rotation.Failure, privacy.Failure, link.intents.Failure, local.VerificationError) as error:
        sys.exit(f"FAIL M047 — {error}")
    except (Exception, KeyboardInterrupt):
        sys.exit("FAIL M047 — test întrerupt sau infrastructură Android indisponibilă.")
