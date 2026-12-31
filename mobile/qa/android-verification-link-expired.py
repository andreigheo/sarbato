#!/usr/bin/env python3
"""M047 localQa. Run --baseline first. Recovery consumes the expired M037 fixture."""
import argparse
from importlib.util import module_from_spec, spec_from_file_location
import os
from pathlib import Path
import re
import signal
import socket
import sys
from time import monotonic
from urllib.parse import urlencode

sys.dont_write_bytecode = True


def load(name):
    spec = spec_from_file_location(name, Path(__file__).with_name(f"android-{name}.py"))
    module = module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


link = load("verification-link")
expired = load("invalid-expired")
qa, local, rotation, require = link.qa, link.local, link.rotation, link.require
GENERIC = "Nu am putut valida datele. Verifică informațiile și încearcă din nou."
EXPIRED = "Linkul a expirat. Cere un email nou."
RESEND = "Retrimite mesajul"


def inbox():
    # Include unrelated subjects in the count. A third result already disproves uniqueness.
    query = urlencode({"query": "to:" + local.EMAIL, "limit": 3})
    messages = local.mail("search?" + query)["messages"]
    require(len(messages) in (1, 2) and all(
        [p["Address"] for p in m["To"]] == [local.EMAIL]
        and "Confirmă adresa de email" in m["Subject"] for m in messages),
        "Număr, destinatar sau tip de mesaje Mailpit neașteptat.")
    return {m["ID"] for m in messages}


def fresh_link(original):
    # Scope original_link's single-message reader to the real Mailpit delta.
    # This separate module instance leaves the full inbox available for the final check.
    reader = load("verification-link")
    reader.local.EMAIL = local.EMAIL
    reader.local.delivery_ids = lambda: inbox() - original
    url, token, new = reader.original_link()
    require(len(new) == 1 and inbox() == original | new,
            "Retrimiterea nu a păstrat originalul și exact o livrare nouă.")
    return url, token, new


def confirm(listener, url, token, status):
    link.private_share(url, separate_task=status == 200)
    button = link.preview(local.EMAIL)
    link.check_history(token)
    qa.no_saved_session()
    link.quiet(listener)
    rotation.tap(button)
    result = qa.exchange(listener, "email-verifications", {"email": local.EMAIL, "token": token}, status)
    if status == 410:
        require(result.get("code") == "TOKEN_EXPIRED", "Lipsește HTTP 410 TOKEN_EXPIRED.")
    else:
        require(result["data"]["verified"] is True, "Confirmarea linkului nou a fost refuzată.")


def link_page(message):
    nodes = qa.inline(local, message)
    texts = {n.get("text") for n in nodes if n.get("class") == "android.widget.TextView"}
    require(local.VERIFY_TITLE in texts and local.EMAIL in texts and not rotation.fields(nodes)
            and texts.intersection((GENERIC, EXPIRED, qa.SUCCESS, local.CONFIRMED)) == {message}
            and b"mResumed=true" in local.shell("dumpsys", "activity", link.TARGET),
            "Mesajul sau destinatarul nu corespunde în ecranul linkului.")
    if message == GENERIC:
        require(not any(n.get(key, "").startswith("Retrimite") for n in nodes
                        for key in ("text", "content-desc")), "Există deja o acțiune de retrimitere.")
    buttons = [n for n in nodes if n.get("class") == "android.widget.Button" and n.get("text") != "Înapoi"]
    require(len(buttons) == 1, "Ecranul linkului trebuie să aibă o singură acțiune principală.")
    return buttons[0]


def countdown(received):
    # UI Automator can sample anywhere inside the dump interval. Allow for
    # rounding up to seconds and the once-per-second label refresh.
    before = monotonic()
    button = link_page(qa.SUCCESS)
    match = re.fullmatch(r"Retrimite în ([1-9][0-9]?) s", button.get("text", ""))
    require(match and int(match[1]) <= 60 and button.get("enabled") == "false",
            "Numărătoarea de retrimitere lipsește sau butonul este activ.")
    seconds = int(match[1])
    require(before + seconds - 2.5 <= received + 60 <= monotonic() + seconds + 1,
            "Numărătoarea nu corespunde pauzei de 60 s.")
    return seconds


def exercise(listener, original, url, token, baseline):
    confirm(listener, url, token, 410)
    button = link_page(GENERIC if baseline else EXPIRED)
    qa.no_saved_session()
    link.quiet(listener)
    require(expired.expired_message() in original, "Mesaj modificat înainte de retrimitere.")
    if baseline:
        require(button.get("text") == local.VERIFY_CONFIRM and button.get("enabled") == "true",
                "Versiunea inițială nu a păstrat butonul de confirmare.")
        return

    require(button.get("text") == RESEND and button.get("enabled") == "true"
            and button.get("clickable") == "true", "Lipsește acțiunea de recuperare după HTTP 410.")
    print("PASS M047 — HTTP 410 TOKEN_EXPIRED, mesaj de expirare și retrimitere explicită.", flush=True)
    link.quiet(listener)
    rotation.tap(button)
    result = qa.exchange(listener, "email-verification-requests", {"email": local.EMAIL}, 202)
    received = monotonic()
    require(result["data"]["accepted"] is True, "Retrimiterea nu a fost acceptată.")
    first = countdown(received)
    qa.no_saved_session()
    link.quiet(listener)
    fresh, marker, new = fresh_link(original)
    require(marker != token, "Linkul nou reutilizează tokenul expirat.")
    try:
        require(countdown(received) < first, "Numărătoarea nu scade.")
        link.quiet(listener)
        print("PASS M047 — un POST 202, mesaj de succes, contor inactiv în scădere și o livrare nouă.",
              flush=True)
        confirm(listener, fresh, marker, 200)
        _, nodes = link.intents.wait_for(local, "TextView", local.CONFIRMED, timeout=25)
        local.confirmed_form(nodes)
        require(any(n.get("text") == "Bine ai revenit" for n in nodes), "Lipsește titlul M008.")
        qa.no_saved_session()
        link.quiet(listener)
        require(inbox() == original | new, "Livrări suplimentare după confirmare.")
    finally:
        link.check_history(marker)


def run(baseline):
    address = os.environ.get("SARBATO_EXPIRED_QA_EMAIL", "")
    require(re.fullmatch(r"a[0-9a-f]{6}@qa\.test", address), "SARBATO_EXPIRED_QA_EMAIL absent sau invalid.")
    require(not os.getenv("ADB_TRACE") and local.PKG == link.PKG == "ro.sarbato.mobile.localqa"
            and local.SERIAL == "emulator-5580" and rotation.API == ("127.0.0.1", 4000)
            and link.ORIGIN == "http://127.0.0.1:3000", "Este necesar Sarbato localQa fără ADB_TRACE.")
    local.EMAIL = expired.local.EMAIL = address
    message_id = expired.expired_message()
    url, token, original = link.original_link()
    require(original == {message_id}, "Linkul nu aparține mesajului expirat M037.")
    rotation.preflight()
    require(float(local.shell("settings", "get", "system", "font_scale")) == 1,
            "Este necesar font 100%.")
    qa.no_saved_session()
    try:
        with socket.create_server(("127.0.0.1", 0), backlog=4) as listener, \
                rotation.reverse(listener.getsockname()[1]):
            exercise(listener, original, url, token, baseline)
            link.quiet(listener)
    finally:
        local.shell("am", "force-stop", local.PKG)
        link.check_history(token)
    if baseline:
        require(expired.expired_message() == message_id, "Livrare suplimentară în proba inițială.")
        print("PASS M047 — HTTP 410 TOKEN_EXPIRED, mesaj generic, fără retrimitere, sesiune sau email nou.")
    else:
        print("PASS M047 — link nou confirmat prin HTTP 200, M008 fără sesiune sau conectare automată.")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(allow_abbrev=False)
    parser.add_argument("--baseline", action="store_true", help="Verifică doar refuzul pe APK-ul vechi.")
    args = parser.parse_args()
    signal.signal(signal.SIGTERM, signal.default_int_handler)
    try:
        run(args.baseline)
    except (rotation.Failure, expired.rotation.Failure, link.intents.Failure, local.VerificationError) as error:
        sys.exit(f"FAIL M047 — {error}")
    except (Exception, KeyboardInterrupt) as error:
        sys.exit(f"FAIL M047 — {type(error).__name__}")
