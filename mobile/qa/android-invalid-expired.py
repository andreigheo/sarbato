#!/usr/bin/env python3
"""M037 localQa, opțional. SARBATO_EXPIRED_QA_EMAIL indică un cont QA deja creat."""
from datetime import datetime, timedelta, timezone
from importlib.util import module_from_spec, spec_from_file_location
import os
from pathlib import Path
import re
import signal
import socket
import sys
from urllib.parse import quote, urlencode

sys.dont_write_bytecode = True
import verification_ui
from android_profiles import _load

spec = spec_from_file_location("resend", Path(__file__).with_name("android-verification-resend.py"))
qa = module_from_spec(spec)
spec.loader.exec_module(qa)
local, rotation, require = qa.local, qa.rotation, qa.require
privacy = _load("privacy")
EXPIRED = "Codul a expirat. Cere un cod nou."


def expired_message():
    # Two results are enough to reject an ambiguous inbox, even with pagination.
    query = urlencode({"query": "to:" + local.EMAIL, "limit": 2})
    messages = local.mail("search?" + query)["messages"]
    require(len(messages) == 1, "Este necesar exact un mesaj în Mailpit pentru adresa QA.")
    message = messages[0]
    require([p["Address"] for p in message["To"]] == [local.EMAIL]
            and "Confirmă adresa de email" in message["Subject"],
            "Destinatar sau tip de mesaj incorect.")
    created = datetime.fromisoformat(message["Created"].replace("Z", "+00:00"))
    require(created.tzinfo is not None and datetime.now(timezone.utc) - created >= timedelta(minutes=30),
            "Mesajul trebuie să aibă cel puțin 30 de minute în Mailpit.")
    return message["ID"]


def verify_expired(listener, field, message_id):
    require(expired_message() == message_id, "Mesajul de test s-a schimbat.")
    message = local.mail("message/" + quote(message_id, safe=""))
    require([p["Address"] for p in message["To"]] == [local.EMAIL], "Destinatar diferit.")
    codes = re.findall(r"Codul tău este ([0-9]{6})\b", message["Text"])
    require(len(codes) == 1, "Mesajul nu conține un singur cod de confirmare.")
    code = codes[0]
    # type_at sends the value over stdin. Never pass it to a label or a diagnostic.
    local.type_at(*qa.intents.center(field), code)
    button, nodes = qa.intents.wait_for(local, "Button", local.VERIFY_CONFIRM)
    require(local.verification(nodes)[0].get("text") == code, "Editorul nu corespunde mesajului.")
    qa.quiet(listener)
    rotation.tap(button)
    result = qa.exchange(listener, "email-verifications", {"email": local.EMAIL, "code": code}, 410)
    require(result.get("code") == "TOKEN_EXPIRED", "Lipsește HTTP 410 TOKEN_EXPIRED.")
    nodes = qa.inline(local, EXPIRED)
    qa.ime.ime(False)
    editor = privacy.control(nodes, "EditText", local.VERIFY_CODE)
    require(editor.get("text") == code and editor.get("focused") == "false"
            and any("Introdu codul primit la" in n.get("text", "") and local.EMAIL in n.get("text", "")
                    for n in nodes)
            and all(n.get("text") not in (local.VERIFY_CONFIRM, qa.INVALID_CODE) for n in nodes),
            "Starea M037 după expirare este incorectă.")
    privacy.control(nodes, "TextView", EXPIRED)
    for label in (qa.RETRY, local.VERIFY_RESEND):
        privacy.control(nodes, "Button", label)
    qa.no_saved_session()
    qa.quiet(listener)
    return privacy.control(nodes, "Button", local.VERIFY_CHANGE)


def change_address(button):
    privacy.tap(button)
    nodes = rotation.await_screen(local.REOPEN)
    email = privacy.control(nodes, "EditText", "Email")
    require(email.get("focused") == "true" and email.get("text") == local.EMAIL
            and any(n.get("text") == "Creează un cont" for n in nodes),
            "M003 nu a păstrat adresa și focusul pe Email.")
    # A single keystroke, without tapping the editor, proves full selection.
    verification_ui.roles.key("X")
    privacy.check_email(rotation.snapshot(), "x", checked=False, editing=True)


def run():
    address = os.environ.get("SARBATO_EXPIRED_QA_EMAIL", "")
    require(re.fullmatch(r"a[0-9a-f]{6}@qa\.test", address), "SARBATO_EXPIRED_QA_EMAIL absent sau invalid.")
    require(not os.getenv("ADB_TRACE") and rotation.API == ("127.0.0.1", 4000)
            and local.PKG == verification_ui.local.PKG == "ro.sarbato.mobile.localqa"
            and local.SERIAL == verification_ui.local.SERIAL == "emulator-5580",
            "Este necesar localQa pe Sarbato, fără ADB_TRACE.")
    local.EMAIL = verification_ui.ADDRESS = address
    message_id = expired_message()
    rotation.preflight()
    privacy.offline()
    qa.no_saved_session()
    try:
        field, _, seconds = local.verification(verification_ui.open_page())
        require(not field.get("text") and not seconds, "Recuperarea offline M003 nu a deschis M006 gol.")
        privacy.offline()
        with socket.create_server(("127.0.0.1", 0), backlog=2) as listener, \
                rotation.reverse(listener.getsockname()[1]):
            change_address(verify_expired(listener, field, message_id))
            qa.quiet(listener)
        qa.no_saved_session()
        require(expired_message() == message_id, "Mesaj schimbat după refuz.")
    finally:
        local.shell("am", "force-stop", local.PKG)
    print("PASS M037 — 410 TOKEN_EXPIRED, eroare inline, fără sesiune salvată sau email nou, "
          "adresă păstrată și selectată integral în M003.")


if __name__ == "__main__":
    signal.signal(signal.SIGTERM, signal.default_int_handler)
    try:
        run()
    except (rotation.Failure, privacy.Failure, qa.intents.Failure, local.VerificationError) as error:
        sys.exit(f"FAIL M037 — {error}")
    except (Exception, KeyboardInterrupt) as error:
        sys.exit(f"FAIL M037 — {type(error).__name__}")
