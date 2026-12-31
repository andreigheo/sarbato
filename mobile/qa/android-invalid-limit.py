#!/usr/bin/env python3
"""M037 localQa — refuz real, retrimitere limitată de NestJS și revenire la M003."""
from importlib.util import module_from_spec, spec_from_file_location
import os
from pathlib import Path
import re
import select
import signal
import socket
import subprocess
import sys
from time import monotonic
from urllib.parse import urlencode

sys.dont_write_bytecode = True
import verification_ui
from android_profiles import _load
from confirmed_ui import ADDRESS, intents, local, qa, require, roles, rotation

spec = spec_from_file_location("limits", Path(__file__).with_name("android-verification-limits.py"))
limits = module_from_spec(spec)
spec.loader.exec_module(limits)
limit, privacy = limits.limit, _load("privacy")
PUBLIC = "482615"


def empty_inbox():
    query = urlencode({"query": "to:" + ADDRESS, "limit": 1})
    require(local.mail("search?" + query)["messages"] == [],
            "Mailpit conține un mesaj pentru identitatea de test.")


def resend(listener, service, button):
    info = limit.event(service)
    port = info["port"]
    require(info["limit"] == 3 and info["remaining"] == 0 and 0 < port <= 65535
            and port not in (4000, listener.getsockname()[1]), "Limitator izolat incorect.")
    qa.quiet(listener)
    # Același releu urmărește inclusiv cererile către alte rute. Doar acest
    # schimb este transmis instanței NestJS pornite cu --resend.
    original = rotation.API
    try:
        rotation.API = ("127.0.0.1", port)
        rotation.tap(button)
        problem = qa.exchange(listener, "email-verification-requests", {"email": ADDRESS}, 429)
    finally:
        rotation.API = original
    response = limit.event(service)
    retry = response["retryAfterSeconds"]
    require(problem.get("code") == "RATE_LIMITED" and response["status"] == 429 and 0 < retry <= 60,
            "Se aștepta HTTP 429 RATE_LIMITED cu Retry-After.")
    return retry, monotonic() + retry


def state(deadline, *, initial=False, expired=False):
    start = monotonic()
    # intents.wait_for oprește în mod normal proba la 429. Aici îl așteptăm.
    nodes = ([n for n in local.expect(limits.MESSAGE) if n.get("package") == local.PKG]
             if initial else rotation.snapshot())
    end = monotonic()
    field, _, button, seconds = qa.invalid_controls(nodes, PUBLIC)
    privacy.control(nodes, "TextView", limits.MESSAGE)
    privacy.control(nodes, "ImageButton", "Deschide emailul")
    require(field.get("focused") == "false" and all(
        n.get("text") not in (qa.SUCCESS, qa.RESENDING, qa.RESEND_OFFLINE, qa.OFFLINE) for n in nodes
    ), "Starea M037 s-a schimbat după refuzul retrimiterii.")
    qa.ime.ime(False)
    if expired:
        require(not seconds and button.get("clickable") == "true",
                "Retrimiterea nu s-a reactivat după Retry-After.")
    else:
        # Arborele se citește între start și end. Contorul rotunjește în sus
        # și se reîmprospătează o dată pe secundă.
        require(seconds > 0 and start + seconds <= deadline + 2.5 and end + seconds >= deadline - 1,
                "Pauza de retrimitere nu corespunde antetului Retry-After.")
    return seconds


def observe(listener, service, button):
    retry, deadline = resend(listener, service, button)
    before = state(deadline, initial=True)
    require(before <= retry, "Contorul depășește Retry-After.")
    print(f"PASS M037 — HTTP 429, Retry-After {retry} s, ambele mesaje și codul respins păstrate.",
          flush=True)
    for offset in (-7, 1.5):
        require(not select.select([listener], [], [], max(0, deadline + offset - monotonic()))[0],
                "Apel automat în timpul pauzei sau la expirare.")
        if offset < 0:
            after = state(deadline)
            require(after < before, "Contorul nu a scăzut.")
            print(f"PASS M037 — retrimitere dezactivată, contor {before} → {after} s.", flush=True)
        else:
            state(deadline, expired=True)
    require(service.wait(timeout=8) == 0 and not service.stdout.read(),
            "Instanța izolată s-a oprit cu eroare sau a primit cereri suplimentare.")
    qa.quiet(listener)
    empty_inbox()
    print("PASS M037 — retrimitere reactivată, fără apel automat sau email.", flush=True)


def run():
    require(not os.getenv("ADB_TRACE") and rotation.API == ("127.0.0.1", 4000)
            and local.PKG == verification_ui.local.PKG == "ro.sarbato.mobile.localqa"
            and local.SERIAL == verification_ui.local.SERIAL == "emulator-5580"
            and local.EMAIL == ADDRESS and re.fullmatch(r"a[0-9a-f]{6}@qa\.test", ADDRESS),
            "Configurație sau identitate localQa incorectă.")
    rotation.preflight()
    privacy.offline()
    qa.no_saved_session()
    empty_inbox()
    verification_ui.ADDRESS = ADDRESS
    try:
        nodes = verification_ui.open_page()
        field, _, seconds = local.verification(nodes)
        require(not field.get("text") and not seconds, "Recuperarea offline nu a deschis M006 fără pauză.")
        privacy.offline()
        empty_inbox()
        with socket.create_server(("127.0.0.1", 0), backlog=4) as listener, \
                rotation.reverse(listener.getsockname()[1]):
            _, _, button, seconds = qa.rejected_code(listener, nodes, PUBLIC)
            require(not seconds, "Refuzul codului a pornit o pauză de retrimitere.")
            empty_inbox()
            script = Path(limit.__file__).with_suffix(".cjs")
            with subprocess.Popen(["node", str(script), "--resend"], stdout=subprocess.PIPE,
                                  stderr=subprocess.DEVNULL) as service:
                try:
                    observe(listener, service, button)
                finally:
                    if service.poll() is None:
                        service.terminate()
            roles.key("BACK")
            nodes = rotation.await_screen(local.REOPEN)
            privacy.control(nodes, "Button", local.REOPEN)
            require(privacy.control(nodes, "EditText", "Email").get("text") == ADDRESS
                    and all(n.get("content-desc") != local.VERIFY_CODE for n in nodes),
                    "Înapoi nu a restabilit M003 cu adresa păstrată.")
            qa.quiet(listener)
        empty_inbox()
        qa.no_saved_session()
        print("PASS M037 → M003 — Înapoi, adresă păstrată, fără sesiune sau email.", flush=True)
    finally:
        local.shell("am", "force-stop", local.PKG)


if __name__ == "__main__":
    signal.signal(signal.SIGTERM, signal.default_int_handler)
    try:
        run()
    except (rotation.Failure, intents.Failure, local.VerificationError, privacy.Failure, RuntimeError) as error:
        sys.exit(f"FAIL M037 — {error}")
    except (Exception, KeyboardInterrupt) as error:
        sys.exit(f"FAIL M037 — {type(error).__name__}")
