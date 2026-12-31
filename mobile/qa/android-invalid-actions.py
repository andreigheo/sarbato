#!/usr/bin/env python3
"""M037 localQa. Refuzuri reale, corectare, retrimitere și confirmare fără capturi."""
from importlib.util import module_from_spec, spec_from_file_location
import os
from pathlib import Path
import secrets
import signal
import socket
import sys
from time import monotonic, sleep

sys.dont_write_bytecode = True
from android_profiles import _access

spec = spec_from_file_location("resend", Path(__file__).with_name("android-verification-resend.py"))
qa = module_from_spec(spec)
spec.loader.exec_module(qa)
ime, intents, local, rotation, require = qa.ime, qa.intents, qa.local, qa.rotation, qa.require
local.EMAIL = "a" + secrets.token_hex(3) + "@qa.test"


def register():
    with rotation.reverse(rotation.API[1]):
        qa.start(local)
        deadline = qa.registration_deadline()
    issued = local.verify_mail()
    ids = local.delivery_ids()
    require(len(ids) == 1, "Înregistrarea nu a produs exact un email de confirmare.")
    # Never submit the issued credential as a negative example.
    wrong = []
    while len(wrong) < 3:
        candidate = f"{secrets.randbelow(1_000_000):06d}"
        if candidate != issued and candidate not in wrong:
            wrong.append(candidate)
    return deadline, ids, wrong


def corrections(listener, wrong):
    field, _, _, _ = qa.rejected_code(listener, rotation.snapshot(), wrong[0])
    _access.put("secure", ime.SETTING, "1")
    sleep(.5)
    qa.select_rejected(listener, field, wrong[0], keyboard=True)
    confirm = qa.replace_selection(listener, wrong[1])
    print("PASS M037 — atingerea editorului păstrează eroarea până la prima cifră, apoi revine M007.", flush=True)

    _, retry, _, _ = qa.reject(listener, confirm, wrong[1])
    qa.select_rejected(listener, retry, wrong[1], retry=True, keyboard=True)
    # Even a direct touch on the stale six-digit confirmation must not submit.
    disabled = qa.editing(rotation.snapshot(), wrong[1], awaiting_edit=True)
    x, y, right, bottom = ime.bounds(disabled.attrib)
    require(0 <= x < right <= 500 and 0 <= y < bottom <= ime.ime_top(),
            "Confirmarea inactivă nu este vizibilă deasupra Gboard.")
    local.tap((x + right) // 2, (y + bottom) // 2)
    qa.quiet(listener)
    confirm = qa.replace_selection(listener, wrong[2])
    print("PASS M037 — Încearcă din nou, confirmare inactivă fără POST până la editare, "
          "selecție înlocuită și confirmare activă la șase cifre.", flush=True)
    qa.reject(listener, confirm, wrong[2])


def resend(listener, value, deadline, ids):
    # The three refusals must not restart the registration cooldown.
    sleep(max(0, deadline - monotonic()))
    _, _, button, seconds = qa.invalid_controls(rotation.snapshot(), value)
    require(seconds == 0 and local.delivery_ids() == ids,
            "Retrimitere încă blocată sau email suplimentar după refuz.")
    nodes = qa.offline_resend(listener, local, button, value, ids, invalid=True)
    _, _, button, _ = qa.invalid_controls(nodes, value)
    print("PASS M037 — Se retrimite…, comenzi inactive, Înapoi blocat, cod și eroare păstrate "
          "cu avertisment suplimentar după întrerupere, fără email.", flush=True)
    qa.quiet(listener)
    started = monotonic()
    rotation.tap(button)
    response = qa.exchange(listener, "email-verification-requests", {"email": local.EMAIL}, 202)
    require(response["data"]["accepted"] is True, "Retrimitere neacceptată.")
    nodes = qa.inline(local, qa.SUCCESS)
    qa.countdown(nodes, started=started)
    field, _, _ = local.verification(nodes)
    require(not field.get("text") and rotation.label(nodes, local.VERIFY_CONFIRM).get("enabled") == "false"
            and all(n.get("text") not in (qa.INVALID_CODE, qa.RETRY, qa.RESEND_OFFLINE) for n in nodes)
            and any(n.get("content-desc") == "Deschide emailul" for n in nodes),
            "Retrimiterea nu a restabilit M006 cu editor gol și confirmare inactivă.")
    qa.no_saved_session()
    fresh = local.verify_mail(exclude=ids)
    updated = local.delivery_ids()
    require(ids < updated and len(updated) == 2, "Mailpit nu conține exact un email nou.")
    qa.quiet(listener)
    print("PASS M037 — POST 202, M006 gol, mesaj de succes, pauză și un email nou.", flush=True)

    local.type_at(*intents.center(field), fresh)
    confirm, filled = intents.wait_for(local, "Button", local.VERIFY_CONFIRM)
    require(local.verification(filled)[0].get("text") == fresh, "Codul nou nu este complet.")
    qa.confirm(listener, confirm, fresh)
    require(local.delivery_ids() == updated, "Mesaj suplimentar după confirmare.")
    print("PASS M037 — confirmare 200 cu noul cod, conectare afișată fără sesiune.", flush=True)


def run():
    require(not os.getenv("ADB_TRACE") and local.PKG == ime.PKG == "ro.sarbato.mobile.localqa"
            and local.SERIAL == ime.SERIAL == "emulator-5580" and rotation.API == ("127.0.0.1", 4000),
            "Este necesar localQa pe Sarbato, fără ADB_TRACE.")
    rotation.preflight()
    saved = _access.get("secure", ime.SETTING)
    require(saved == "0" and float(_access.get("system", "font_scale")) == 1
            and _access.get("secure", "default_input_method").startswith("com.google.android.inputmethod.latin/"),
            "Sunt necesare font 100%, tastatura fizică și Gboard implicit.")
    qa.no_saved_session()
    try:
        deadline, ids, wrong = register()
        with socket.create_server(("127.0.0.1", 0), backlog=4) as listener, \
                rotation.reverse(listener.getsockname()[1]):
            corrections(listener, wrong)
            _access.put("secure", ime.SETTING, saved)
            resend(listener, wrong[-1], deadline, ids)
    finally:
        try:
            local.shell("am", "force-stop", local.PKG)
        finally:
            _access.put("secure", ime.SETTING, saved)
            require(_access.get("secure", ime.SETTING) == saved, "Setarea Gboard nu s-a restaurat.")


if __name__ == "__main__":
    signal.signal(signal.SIGTERM, signal.default_int_handler)
    try:
        run()
    except (rotation.Failure, intents.Failure, local.VerificationError, RuntimeError) as error:
        sys.exit(f"FAIL M037 — {error}")
    except (Exception, KeyboardInterrupt) as error:
        sys.exit(f"FAIL M037 — {type(error).__name__}")
