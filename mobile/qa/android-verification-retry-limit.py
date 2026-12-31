#!/usr/bin/env python3
"""M047 localQa — link respins de NestJS, retrimitere limitată pe o instanță izolată."""
from importlib.util import module_from_spec, spec_from_file_location
import os
from pathlib import Path
import re
import secrets
import select
import signal
import socket
import subprocess
import sys
from time import monotonic, sleep
from urllib.parse import quote, urlencode

sys.dont_write_bytecode = True
from android_profiles import _load

spec = spec_from_file_location("retry", Path(__file__).with_name("android-verification-retry.py"))
retry = module_from_spec(spec)
spec.loader.exec_module(retry)
link, pending, privacy = retry.link, retry.pending, retry.privacy
qa, local, rotation, require = retry.qa, retry.local, retry.rotation, retry.require
limit = _load("limit")


def inbox():
    # Compare all subjects for this synthetic recipient, including any earlier messages.
    query = urlencode({"query": "to:" + retry.ADDRESS, "limit": 100})
    messages = local.mail("search?" + query)["messages"]
    require(len(messages) < 100, "Rezultatele Mailpit pot fi trunchiate.")
    return {m["ID"] for m in messages}


def reject(listener, marker):
    url = link.ORIGIN + "/verify-email?token=" + marker + "&email=" + quote(retry.ADDRESS, safe="")
    link.private_share(url)
    confirm = link.preview(retry.ADDRESS)
    link.check_history(marker)
    retry.double_confirm(listener, confirm, marker)
    button, _ = link.intents.wait_for(local, "Button", retry.RETRY)
    retry.rejected_page()
    qa.no_saved_session()
    qa.quiet(listener)
    print("PASS M047 — HTTP 400 TOKEN_INVALID, un singur POST, retrimitere disponibilă.", flush=True)
    return button


def throttle(listener, service, button):
    info = limit.event(service)
    port = info["port"]
    require(info["limit"] == 3 and info["remaining"] == 0 and 0 < port <= 65535
            and port not in (4000, listener.getsockname()[1]), "Limitator de retrimitere incorect.")
    qa.quiet(listener)
    # Keep the same listener throughout. Only the explicit resend goes to --resend.
    original = rotation.API
    try:
        rotation.API = ("127.0.0.1", port)
        rotation.tap(button)
        problem = qa.exchange(listener, "email-verification-requests", {"email": retry.ADDRESS}, 429)
        received = monotonic()
    finally:
        rotation.API = original
    event = limit.event(service)
    seconds = event["retryAfterSeconds"]
    require(problem.get("code") == "RATE_LIMITED" and event["status"] == 429 and 0 < seconds <= 60,
            "Lipsește HTTP 429 RATE_LIMITED cu Retry-After.")
    return seconds, received + seconds


def check_page(deadline, *, initial=False, expired=False):
    # intents.wait_for treats the rate-limit message as a failure. Here it is required.
    start = monotonic()
    nodes = rotation.await_screen(link.intents.LIMIT) if initial else rotation.snapshot()
    end = monotonic()
    texts = {n.get("text") for n in nodes if n.get("class") == "android.widget.TextView"}
    require({local.VERIFY_TITLE, retry.NOTICE, retry.ADDRESS} <= texts and not rotation.fields(nodes)
            and not texts.intersection((qa.SUCCESS, qa.RESEND_OFFLINE, qa.OFFLINE, local.CONFIRMED)),
            "Destinatarul sau starea de recuperare a linkului s-a schimbat.")
    privacy.control(nodes, "Button", retry.BACK)
    primary = [n for n in nodes if n.get("class") == "android.widget.Button"
               and n.get("text") != retry.BACK]
    require(len(primary) == 1, "Acțiunea principală lipsește sau este ambiguă.")
    button = primary[0]
    if expired:
        require(start >= deadline and button.get("text") == retry.RETRY
                and button.get("enabled") == button.get("clickable") == "true",
                "Retrimiterea nu s-a reactivat la expirarea termenului.")
        return
    match = re.fullmatch(r"Retrimite în ([1-9][0-9]?) s", button.get("text", ""))
    require(link.intents.LIMIT in texts and match and button.get("enabled") == "false",
            "Lipsește mesajul inline 429 sau numărătoarea inactivă.")
    seconds = int(match[1])
    # The snapshot is taken between start and end. Allow for rounding and one UI tick.
    require(start + seconds <= deadline + 2.5 and end + seconds >= deadline - 1,
            "Contorul nu respectă termenul inițial Retry-After.")
    return seconds


def wait_quiet(listener, until):
    require(not select.select([listener], [], [], max(0, until - monotonic()))[0],
            "Cerere automată în timpul pauzei sau la expirare.")


def observe(listener, service, button):
    pid, instance = pending.activity()
    seconds, deadline = throttle(listener, service, button)
    before = check_page(deadline, initial=True)
    require(before <= seconds, "Contorul depășește Retry-After.")
    print(f"PASS M047 — HTTP 429, Retry-After {seconds} s, mesaj inline și retrimitere blocată.", flush=True)
    wait_quiet(listener, monotonic() + 2)
    local.shell("cmd", "uimode", "night", "yes")
    sleep(1.2)
    after = check_page(deadline)
    recreated = pending.activity()
    require(recreated[0] == pid and recreated[1] != instance and after < before
            and local.shell("cmd", "uimode", "night").split()[-1:] == [b"yes"],
            "Recrearea în același proces cu numărătoare descrescătoare nu s-a confirmat.")
    wait_quiet(listener, deadline - 7)
    last = check_page(deadline)
    require(last < after, "Contorul nu a continuat să scadă după recreare.")
    print(f"PASS M047 — {before} s înainte de recreare, {after} s după, apoi {last} s.", flush=True)
    wait_quiet(listener, deadline + 1.5)
    check_page(deadline, expired=True)
    require(pending.activity() == recreated, "Reactivarea a schimbat activitatea.")
    require(service.wait(timeout=8) == 0 and not service.stdout.read(),
            "Eroare sau cerere suplimentară pe instanța izolată.")
    qa.quiet(listener)


def run():
    require(not os.getenv("ADB_TRACE") and local.PKG == link.PKG == "ro.sarbato.mobile.localqa"
            and local.SERIAL == privacy.local.SERIAL == "emulator-5580"
            and rotation.API == ("127.0.0.1", 4000) and link.ORIGIN == "http://127.0.0.1:3000"
            and retry.ADDRESS == "probe@example.test", "Este necesar localQa pe Sarbato fără ADB_TRACE.")
    privacy.preflight()
    require(local.shell("cmd", "uimode", "night").split()[-1:] == [b"no"], "Este necesar night no.")
    qa.no_saved_session()
    original = inbox()
    marker = secrets.token_urlsafe(32)
    try:
        with socket.create_server(("127.0.0.1", 0), backlog=4) as listener, \
                rotation.reverse(listener.getsockname()[1]):
            button = reject(listener, marker)
            script = Path(limit.__file__).with_suffix(".cjs")
            with subprocess.Popen(["node", str(script), "--resend"], stdout=subprocess.PIPE,
                                  stderr=subprocess.DEVNULL) as service:
                try:
                    observe(listener, service, button)
                finally:
                    if service.poll() is None:
                        service.terminate()
            qa.no_saved_session()
            link.check_history(marker)
            require(inbox() == original, "Mailpit s-a schimbat pentru destinatarul sintetic.")
            qa.quiet(listener)
    finally:
        try:
            local.shell("am", "force-stop", link.PKG)
        finally:
            local.shell("cmd", "uimode", "night", "no")
    print("PASS M047 — retrimitere reactivată, fără cereri automate, sesiune sau email nou.")


if __name__ == "__main__":
    signal.signal(signal.SIGTERM, signal.default_int_handler)
    try:
        run()
    except (rotation.Failure, privacy.Failure, link.intents.Failure, local.VerificationError, RuntimeError) as error:
        sys.exit(f"FAIL M047 — {error}")
    except (Exception, KeyboardInterrupt) as error:
        sys.exit(f"FAIL M047 — {type(error).__name__}")
