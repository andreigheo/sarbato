#!/usr/bin/env python3
"""M037 localQa. Confirmare acceptată de NestJS, fără livrarea răspunsului către Android."""
from importlib.util import module_from_spec, spec_from_file_location
import os
from pathlib import Path
import re
import secrets
import select
import signal
import socket
import sys
from time import monotonic
from types import SimpleNamespace

sys.dont_write_bytecode = True
from registration_readback import verify_new_account

spec = spec_from_file_location("resend", Path(__file__).with_name("android-verification-resend.py"))
qa = module_from_spec(spec)
spec.loader.exec_module(qa)
local, rotation, require = qa.local, qa.rotation, qa.require
NOTICE = "Nu am putut verifica rezultatul. Încearcă să te conectezi sau introdu codul din nou."


def register(listener):
    # Keep android-local's fresh identity, also required by the independent readback.
    qa.start(local)
    button, _ = qa.intents.wait_for(local, "Button", "Creează contul")
    qa.quiet(listener)
    rotation.tap(button)
    result = qa.exchange(listener, "registrations", {
        "firstName": "Test", "lastName": "Mobil", "email": local.EMAIL, "password": local.PASSWORD,
        "registrationIntent": "EVENT_ORGANIZER", "acceptedTermsVersion": "2026-07-18",
        "marketingConsent": False,
    }, 201)
    require(result["data"]["emailVerificationRequired"] is True, "Confirmarea nu a fost solicitată.")
    _, nodes = qa.intents.wait_for(local, "TextView", local.VERIFY_TITLE, timeout=25)
    code = local.verify_mail()
    ids = local.delivery_ids()
    require(len(ids) == 1, "Mailpit nu conține exact un mesaj de confirmare.")
    qa.no_saved_session()
    qa.quiet(listener)
    return nodes, code, ids


def lose_response(listener, button, code):
    qa.quiet(listener)
    listener.settimeout(5)
    started = monotonic()
    rotation.tap(button)
    client, _ = listener.accept()
    with client:
        client.settimeout(4)
        raw = bytearray()
        request, payload = qa.forward_json(client, SimpleNamespace(sendall=raw.extend))
        require(request.startswith(b"POST /api/v1/auth/email-verifications HTTP/")
                and b"\r\ncookie:" not in request.lower()
                and payload == {"email": local.EMAIL, "code": code},
                "Cererea corectată nu corespunde contului și codului propriu.")
        header = re.sub(rb"(?im)^connection:[^\r\n]*\r\n", b"", request)
        with socket.create_connection(rotation.API, timeout=3) as api:
            api.settimeout(8)
            api.sendall(header[:-2] + b"Connection: close\r\n\r\n" + raw[len(request):])
            # Consume the complete real response locally. Never write to the Android socket.
            response, result = qa.forward_json(api, SimpleNamespace(sendall=lambda _: None))
        require(response.split(b" ", 2)[1] == b"200" and result["data"]["verified"] is True
                and b"\r\nset-cookie:" not in response.lower(),
                "Confirmarea reală nu a produs HTTP 200 verified=true fără cookie.")
        require(monotonic() - started < 11.5 and not select.select([client, listener], [], [], 0)[0],
                "Timeout, conexiune închisă prematur sau cerere suplimentară la confirmare.")
    print("PASS M037 — confirmare 200 acceptată, conexiune închisă fără răspuns către Android.", flush=True)


def uncertain(listener, code, ids):
    nodes = rotation.await_screen(NOTICE)
    field, _, _ = local.verification(nodes)
    texts = [n.get("text") for n in nodes]
    require(field.get("text") in ("", code) and texts.count(NOTICE) == 1
            and any(n.get("class") == "android.widget.TextView" and n.get("text") == NOTICE
                    for n in nodes)
            and not set(texts).intersection((qa.INVALID_CODE, qa.RETRY, qa.OFFLINE, qa.RESEND_OFFLINE,
                                             local.CONFIRMED, "Bine ai revenit", "Evenimentele mele")),
            "Rezultatul incert nu a rămas informativ în ecranul de verificare.")
    qa.no_saved_session()
    qa.quiet(listener)
    require(local.delivery_ids() == ids, "Mesaj suplimentar după pierderea răspunsului.")


def exercise(listener):
    nodes, code, ids = register(listener)
    wrong = f"{secrets.randbelow(1_000_000):06d}"
    while wrong == code:
        wrong = f"{secrets.randbelow(1_000_000):06d}"
    field, _, _, _ = qa.rejected_code(listener, nodes, wrong)
    qa.select_rejected(listener, field, wrong)
    button = qa.replace_selection(listener, code)
    require(local.delivery_ids() == ids, "Mesajul inițial s-a schimbat înainte de corectare.")
    lose_response(listener, button, code)
    try:
        uncertain(listener, code, ids)
    finally:
        # A UI failure after a proven 200 must not skip the independent account check.
        # Its in-memory cookie jar never shares a session with the Android client.
        verify_new_account(local.EMAIL, local.PASSWORD, "EVENT_ORGANIZER")
    uncertain(listener, code, ids)
    print("PASS M037 — mesaj informativ, fără POST repetat sau conectare Android. "
          "Cont recitit prin API local, sesiunea proprie închisă.", flush=True)


def run():
    require(not os.getenv("ADB_TRACE") and local.PKG == "ro.sarbato.mobile.localqa"
            and local.SERIAL == "emulator-5580" and rotation.API == ("127.0.0.1", 4000)
            and re.fullmatch(r"mobile[0-9a-f]{10}@example\.test", local.EMAIL)
            and re.fullmatch(r"Test9[0-9a-f]{16}", local.PASSWORD),
            "Sunt necesare localQa pe Sarbato și o identitate sintetică nouă, fără ADB_TRACE.")
    rotation.preflight()
    require(float(local.shell("settings", "get", "system", "font_scale")) == 1,
            "Este necesar font 100%.")
    qa.no_saved_session()
    try:
        with socket.create_server(("127.0.0.1", 0), backlog=4) as listener, \
                rotation.reverse(listener.getsockname()[1]):
            exercise(listener)
    finally:
        local.shell("am", "force-stop", local.PKG)


if __name__ == "__main__":
    signal.signal(signal.SIGTERM, signal.default_int_handler)
    try:
        run()
    except (rotation.Failure, qa.intents.Failure, local.VerificationError, RuntimeError) as error:
        sys.exit(f"FAIL M037 — {error}")
    except (Exception, KeyboardInterrupt) as error:
        sys.exit(f"FAIL M037 — {type(error).__name__}")
