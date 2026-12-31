#!/usr/bin/env python3
"""M007 localQa — link sintetic, conexiune întreruptă fără răspuns HTTP sau backend."""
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

sys.dont_write_bytecode = True
from android_profiles import _load

spec = spec_from_file_location("link", Path(__file__).with_name("android-verification-link.py"))
link = module_from_spec(spec)
spec.loader.exec_module(link)
local, rotation, require = link.local, link.rotation, link.require
privacy = _load("privacy")
ADDRESS = "pending@example.test"
PENDING = "Se verifică…"
BACK = "Înapoi"


def activity():
    dump = local.shell("dumpsys", "activity", link.TARGET)
    instance = re.search(rb"Local Activity ([0-9a-fA-F]+) State:", dump)
    pid = re.search(rb"\bpid=(\d+)", dump)
    require(instance and pid and b"mResumed=true" in dump, "VerificationLinkActivity nu este activă.")
    return pid[1], instance[1]


def check_page(nodes, *, pending):
    texts = {n.get("text") for n in nodes if n.get("class") == "android.widget.TextView"}
    require(local.VERIFY_TITLE in texts and ADDRESS in texts and not rotation.fields(nodes),
            "Ecranul linkului sau adresa sintetică s-a schimbat.")
    require((link.qa.OFFLINE in texts) == (not pending), "Mesaj offline absent sau prematur.")
    expected = PENDING if pending else local.VERIFY_CONFIRM
    require(not any(n.get("text") == (local.VERIFY_CONFIRM if pending else PENDING) for n in nodes),
            "Stări de confirmare contradictorii.")
    for label in (expected, BACK):
        button = rotation.label(nodes, label)
        require(button.get("class") == "android.widget.Button"
                and button.get("enabled") == ("false" if pending else "true")
                and (pending or button.get("clickable") == "true"),
                f"Stare incorectă pentru „{label}”.")


def receive_post(client):
    # Read and discard the fixed-length body so an unexpected EOF or another
    # request remains detectable on the same connection. Never send a byte.
    client.settimeout(2)
    with client.makefile("rb", buffering=0) as stream:
        require(stream.readline(256).startswith(b"POST /api/v1/auth/email-verifications HTTP/"),
                "Cererea nu este confirmarea emailului.")
        length = None
        for _ in range(64):
            line = stream.readline(4096)
            if line == b"\r\n":
                break
            require(line.endswith(b"\r\n"), "Antet HTTP incomplet.")
            if line.lower().startswith(b"content-length:"):
                length = int(line.split(b":", 1)[1])
        else:
            raise rotation.Failure("Prea multe antete HTTP.")
        require(length and 0 < length <= 4096, "Lungime neașteptată a cererii.")
        while length:
            count = len(stream.read(length))
            require(count, "Cererea a fost întreruptă înainte de starea pending.")
            length -= count


def hold(listener, button):
    original = activity()
    require(b"mInputShown=false" in local.shell("dumpsys", "input_method"),
            "Tastatura poate intercepta Înapoi.")
    link.quiet(listener)
    deadline = monotonic() + 11.5  # SarbatoApi.readTimeout = 12 s.
    rotation.tap(button)
    listener.settimeout(4)
    client, _ = listener.accept()
    with client:
        receive_post(client)
        check_page(rotation.snapshot(), pending=True)
        local.shell("input", "keyevent", "KEYCODE_BACK")
        sleep(.35)
        require(activity() == original, "Înapoi a închis sau a înlocuit activitatea în așteptare.")
        check_page(rotation.snapshot(), pending=True)

        local.shell("cmd", "uimode", "night", "yes")
        sleep(.8)
        check_page(rotation.snapshot(), pending=True)
        recreated = activity()
        require(recreated[0] == original[0] and recreated[1] != original[1]
                and local.shell("cmd", "uimode", "night").split()[-1:] == [b"yes"],
                "Recrearea în același proces nu s-a confirmat.")
        require(not select.select([listener, client], [], [], 0)[0],
                "Conexiune închisă prematur sau cerere suplimentară.")
        require(monotonic() < deadline, "Fereastra de verificare înainte de timeout a expirat.")
    # Only now close the connection without a response.
    return recreated


def run():
    require(local.PKG == link.PKG == "ro.sarbato.mobile.localqa"
            and local.SERIAL == privacy.local.SERIAL == "emulator-5580"
            and not os.getenv("ADB_TRACE"), "Este necesar localQa pe Sarbato fără ADB_TRACE.")
    # rotation.preflight() touches NestJS and Mailpit. Use the offline checks only.
    privacy.preflight()
    require(local.shell("cmd", "uimode", "night").split()[-1:] == [b"no"],
            "Este necesară tema luminoasă la pornire.")
    marker = secrets.token_urlsafe(32)
    try:
        with socket.create_server(("127.0.0.1", 0), backlog=2) as listener, \
                rotation.reverse(listener.getsockname()[1]):
            link.private_share(link.ORIGIN + "/verify-email?token=" + marker + "&email=pending%40example.test")
            recreated = hold(listener, link.preview(ADDRESS))
            check_page(rotation.await_screen(link.qa.OFFLINE), pending=False)
            require(activity() == recreated, "Eroarea nu a revenit în activitatea recreată.")
            link.quiet(listener)
            link.check_history(marker)
            link.quiet(listener)
        privacy.offline()
    finally:
        try:
            local.shell("am", "force-stop", link.PKG)
        finally:
            local.shell("cmd", "uimode", "night", "no")
    print("PASS M007 — un POST, ambele butoane inactive, Back blocat, recreare, "
          "conexiune întreruptă, eroare offline și butoane reactivate.", flush=True)


if __name__ == "__main__":
    signal.signal(signal.SIGTERM, signal.default_int_handler)
    try:
        run()
    except (rotation.Failure, privacy.Failure, link.intents.Failure, local.VerificationError) as error:
        sys.exit(f"FAIL M007 — {error}")
    except (Exception, KeyboardInterrupt):
        sys.exit("FAIL M007 — test întrerupt sau infrastructură Android indisponibilă.")
