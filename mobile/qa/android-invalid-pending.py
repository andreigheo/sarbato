#!/usr/bin/env python3
"""M037 localQa. Recreare în timpul confirmării, cu refuz real NestJS reținut în RAM."""
from concurrent.futures import ThreadPoolExecutor, TimeoutError as WaitTimeout
from contextlib import redirect_stdout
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
from types import SimpleNamespace
from urllib.parse import urlencode

sys.dont_write_bytecode = True
import verification_ui
from android_profiles import _load

spec = spec_from_file_location("resend", Path(__file__).with_name("android-verification-resend.py"))
qa = module_from_spec(spec)
spec.loader.exec_module(qa)
local, rotation, require = qa.local, qa.rotation, qa.require
privacy = _load("privacy")
PENDING = "Se verifică…"
BUDGET = 9.5  # From the tap, leaving a margin below SarbatoApi's 12 s read timeout.


def no_mail():
    query = urlencode({"query": "to:" + local.EMAIL, "limit": 1})
    require(local.mail("search?" + query)["messages"] == [], "Mailpit nu este gol pentru adresa QA.")


def refusal(client, code):
    """Only the expected verification POST can reach NestJS. Return its original response bytes."""
    client.settimeout(3)
    raw = bytearray()
    request, data = qa.forward_json(client, SimpleNamespace(sendall=raw.extend))
    require(request.startswith(b"POST /api/v1/auth/email-verifications HTTP/")
            and b"\r\ncookie:" not in request.lower()
            and data == {"email": local.EMAIL, "code": code}, "Cerere de confirmare neașteptată.")
    header = re.sub(rb"(?im)^connection:[^\r\n]*\r\n", b"", request)
    reply = bytearray()
    with socket.create_connection(rotation.API, timeout=2) as api:
        api.settimeout(4)
        api.sendall(header[:-2] + b"Connection: close\r\n\r\n" + raw[len(request):])
        response, problem = qa.forward_json(api, SimpleNamespace(sendall=reply.extend))
    require(response.split(b" ", 2)[1] == b"400" and problem.get("code") == "TOKEN_INVALID"
            and b"\r\nset-cookie:" not in response.lower(), "Lipsește HTTP 400 TOKEN_INVALID fără cookie.")
    return reply


def empty_page(nodes, *, pending):
    fields = rotation.fields(nodes)
    texts = [n.get("text") for n in nodes if n.get("class") == "android.widget.TextView"]
    require(local.VERIFY_TITLE in texts
            and any(" ".join(t.split()) == f"Deschide linkul trimis la {local.EMAIL} sau introdu codul."
                    for t in texts if t)
            and len(fields) == 1 and fields[0].get("content-desc") == local.VERIFY_CODE
            and fields[0].get("text") == "", "M006 nu a păstrat adresa cu editorul gol.")
    require(texts.count(qa.INVALID_CODE) == (0 if pending else 1)
            and all(n.get("text") not in (qa.RETRY, qa.INVALID, qa.OFFLINE, qa.RESEND_OFFLINE)
                    for n in nodes), "Mesaj prematur, acțiune M037 sau eroare incorectă.")
    buttons = {n.get("text"): n for n in nodes if n.get("class") == "android.widget.Button"}
    primary = PENDING if pending else local.VERIFY_CONFIRM
    require(set(buttons) == {primary, local.VERIFY_CHANGE, local.VERIFY_RESEND}
            and buttons[primary].get("enabled") == "false", "Acțiuni incorecte pentru M006 fără cod.")
    enabled = "false" if pending else "true"
    require(all(n.get("enabled") == enabled for n in
                (fields[0], buttons[local.VERIFY_CHANGE], buttons[local.VERIFY_RESEND])),
            "Editorul sau comenzile M006 nu corespund stării cererii.")


def recreate(original, deadline):
    local.shell("cmd", "uimode", "night", "yes")
    while monotonic() < deadline:
        sleep(.2)
        try:
            current = rotation.activity()
        except rotation.Failure:
            continue  # No resumed activity during the configuration transition.
        require(current[0] == original[0], "Procesul s-a schimbat în timpul confirmării.")
        if current[1] != original[1]:
            break
    else:
        raise rotation.Failure("Nu s-a observat o instanță nouă înainte de răspuns.")
    require(local.shell("cmd", "uimode", "night").split()[-1:] == [b"yes"], "Tema nu s-a schimbat.")
    # EntryActivity posts the restored dialog after creating the form.
    sleep(.4)
    nodes = rotation.snapshot()
    while not any(n.get("text") == local.VERIFY_TITLE for n in nodes) and monotonic() < deadline - 2:
        nodes = rotation.snapshot()
    empty_page(nodes, pending=True)
    require(rotation.activity() == current, "Instanță schimbată în timpul verificării M006.")
    return current


def exercise(listener, field):
    code = f"{secrets.randbelow(1_000_000):06d}"
    local.type_at(*qa.intents.center(field), code)
    button, nodes = qa.intents.wait_for(local, "Button", local.VERIFY_CONFIRM)
    require(local.verification(nodes)[0].get("text") == code, "Introducere incompletă.")
    no_mail()
    qa.quiet(listener)
    original = rotation.activity()
    listener.settimeout(4)
    deadline = monotonic() + BUDGET
    rotation.tap(button)
    client, _ = listener.accept()
    with client, ThreadPoolExecutor(max_workers=1) as pool:
        reply = refusal(client, code)
        # Release even if a slow UIAutomator dump outlives the allowed hold.
        try:
            require(monotonic() < deadline, "Refuzul a sosit prea târziu pentru recreare.")
            worker = pool.submit(recreate, original, deadline)
            current = worker.result(timeout=max(0, deadline - monotonic()))
            require(monotonic() < deadline and not select.select([listener, client], [], [], 0)[0],
                    "Termen depășit, conexiune închisă sau cerere suplimentară la recreare.")
        except WaitTimeout:
            raise rotation.Failure("Recrearea nu s-a confirmat înainte de eliberarea refuzului.") from None
        finally:
            client.sendall(reply)
    print("PASS M037 — HTTP 400 TOKEN_INVALID reținut, instanță nouă în același proces, "
          "M006 fără cod în timpul cererii.", flush=True)

    nodes = qa.inline(local, qa.INVALID_CODE)
    empty_page(nodes, pending=False)
    require(rotation.activity() == current, "Mesajul nu a ajuns în activitatea recreată.")
    qa.no_saved_session()
    no_mail()
    qa.quiet(listener)


def run():
    require(not os.getenv("ADB_TRACE") and rotation.API == ("127.0.0.1", 4000)
            and local.PKG == verification_ui.local.PKG == "ro.sarbato.mobile.localqa"
            and local.SERIAL == verification_ui.local.SERIAL == "emulator-5580",
            "Este necesar localQa pe Sarbato, fără ADB_TRACE.")
    rotation.preflight()
    privacy.offline()
    qa.no_saved_session()
    local.EMAIL = verification_ui.ADDRESS = "a" + secrets.token_hex(6) + "@qa.test"
    no_mail()
    try:
        with redirect_stdout(None):
            nodes = verification_ui.open_page()
        field, _, seconds = local.verification(nodes)
        require(not field.get("text") and not seconds, "Recuperarea offline nu a deschis M006 gol.")
        privacy.offline()
        with socket.create_server(("127.0.0.1", 0), backlog=4) as listener, \
                rotation.reverse(listener.getsockname()[1]):
            exercise(listener, field)
    finally:
        try:
            local.shell("am", "force-stop", local.PKG)
        finally:
            local.shell("cmd", "uimode", "night", "no")
            require(local.shell("cmd", "uimode", "night").split()[-1:] == [b"no"],
                    "Tema inițială nu s-a restaurat.")
    privacy.offline()
    print("PASS M037 — un singur POST, mesaj informativ în M006, adresă păstrată, "
          "fără cod, reîncercare, sesiune salvată sau email.", flush=True)


if __name__ == "__main__":
    signal.signal(signal.SIGTERM, signal.default_int_handler)
    try:
        run()
    except (rotation.Failure, qa.intents.Failure, local.VerificationError, privacy.Failure, RuntimeError) as error:
        sys.exit(f"FAIL M037 — {error}")
    except (Exception, KeyboardInterrupt) as error:
        sys.exit(f"FAIL M037 — {type(error).__name__}")
