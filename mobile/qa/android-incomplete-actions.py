#!/usr/bin/env python3
"""M036 localQa. Validare fără trafic, revenire, corectare și înregistrare locală reală."""
from importlib.util import module_from_spec, spec_from_file_location
import os
from pathlib import Path
import select
import signal
import socket
import sys
from time import sleep
from types import SimpleNamespace

sys.dont_write_bytecode = True
from android_profiles import _load

spec = spec_from_file_location("resend", Path(__file__).with_name("android-verification-resend.py"))
qa = module_from_spec(spec)
spec.loader.exec_module(qa)
rotation, intents, local, require = qa.rotation, qa.intents, qa.local, qa.require
roles, privacy, form = map(_load, ("roles", "privacy", "errors"))
ROLE, INTENT = intents.CASES[0]
INCOMPLETE = local.EMAIL.partition("@")[0] + "@"
ADDRESS_ERROR = "Introdu o adresă completă."
MISMATCH = "Parolele nu coincid."
BOTH = (ADDRESS_ERROR, MISMATCH)


def quiet(listener):
    # No accept/read in the invalid phase. Even a connection closed by Android
    # stays queued and fails the check. No forwarding to NestJS in this phase.
    require(not select.select([listener], [], [], .6)[0], "Conexiune API neașteptată.")


def check(address, *, checked, matched, errors, enabled, focus=None):
    nodes = rotation.snapshot()  # Includes disabled buttons, unlike ime.snapshot().
    fields = rotation.fields(nodes)
    require([n.get("content-desc") for n in fields] == list(form.ui.FIELDS)
            and all(n.get("enabled") == "true" for n in fields), "Editori M036 indisponibili.")
    require([n.get("text") for n in fields[:3]] == ["Test", "Mobil", address],
            "Prenumele, numele sau adresa s-au schimbat.")
    if focus:
        require([n.get("content-desc") for n in fields if n.get("focused") == "true"] == [focus],
                "Focus incorect la validare sau editare.")
    for editor, extra in zip(fields[3:], (0, 0 if matched else 1)):
        require(editor.get("password") == "true" and editor.get("text") in
                {glyph * (len(local.PASSWORD) + extra) for glyph in "•●*"},
                "Parola sau confirmarea s-a golit, s-a schimbat ori nu este mascată.")
    privacy.control(nodes, "Button", ROLE)
    consent = privacy.control(nodes, "CheckBox")
    require(consent.get("checked") == str(checked).lower(), "Stare incorectă a acordului.")
    messages = [n for n in nodes if n.get("class") == "android.widget.TextView"
                and n.get("text") in (*BOTH, "Introdu o adresă de email validă.")]
    require([n.get("text") for n in messages] == list(errors), "Mesaje inline M036 incorecte.")
    for message in messages:
        x, y, right, bottom = form.ui.bounds(message.attrib)
        require(0 <= x < right <= 500 and 0 <= y < bottom <= 1025, "Eroare M036 în afara ecranului.")
    button = rotation.label(nodes, form.SUBMIT)
    require(button.get("class") == "android.widget.Button"
            and button.get("enabled") == str(enabled).lower()
            and (not enabled or button.get("clickable") == "true"), "Stare incorectă la Creează contul.")
    return nodes, button


def prepare():
    require(b"Status: ok" in local.shell("am", "start", "-S", "-W", *roles.LAUNCH),
            "Lansarea localQa a eșuat.")
    sleep(2)
    welcome, _ = intents.wait_for(local, "Button", "Creează un cont")
    rotation.tap(welcome)
    intents.select_role(local, ROLE)
    nodes = form.ui.snapshot()
    form.check_form(nodes)
    # Fill confirmation before M005 moves it. Correct only its final extra
    # character later, without retyping the original password.
    for label, value in ((form.FIRST, "Test"), (form.LAST, "Mobil"), (form.EMAIL, INCOMPLETE),
                         (form.CONFIRM, local.PASSWORD + "X"), (form.PASSWORD, local.PASSWORD)):
        form.enter(nodes, label, value)
    sleep(1.7)
    rotation.tap(privacy.control(rotation.snapshot(), "CheckBox"))
    nodes, button = check(INCOMPLETE, checked=True, matched=False, errors=(), enabled=True)
    require(rotation.fields(nodes)[2].get("focused") != "true", "Email avea deja focus.")
    rotation.tap(button)


def invalid(listener):
    prepare()
    quiet(listener)
    _, button = check(INCOMPLETE, checked=True, matched=False, errors=BOTH,
                      enabled=False, focus=form.EMAIL)
    # Exercise a physical tap even if the disabled button is no longer clickable.
    x, y, right, bottom = form.ui.bounds(button.attrib)
    require(0 <= x < right <= 500 and 0 <= y < bottom <= 1025, "Buton M036 inaccesibil.")
    local.tap((x + right) // 2, (y + bottom) // 2)
    quiet(listener)
    original = rotation.activity()
    roles.key("HOME")
    require(b"mResumed=false" in local.shell("dumpsys", "activity", roles.ENTRY),
            "Formularul nu a trecut în fundal.")
    require(b"Status: ok" in local.shell("am", "start", "-W", *roles.LAUNCH),
            "Revenirea din launcher a eșuat.")
    nodes, _ = check(INCOMPLETE, checked=True, matched=False, errors=BOTH, enabled=False)
    require(rotation.activity() == original, "HOME a înlocuit activitatea.")
    quiet(listener)
    print("PASS M036 — două erori, focus Email, trimitere blocată după validare, HOME.", flush=True)

    rotation.tap(rotation.fields(nodes)[2])
    local.shell("input", "keyevent", "KEYCODE_MOVE_END")
    # Only the constant synthetic domain is sent as a command argument.
    local.shell("input", "text", "example.test")
    nodes, _ = check(local.EMAIL, checked=False, matched=False, errors=(MISMATCH,),
                     enabled=False, focus=form.EMAIL)
    rotation.tap(privacy.control(nodes, "CheckBox"))
    nodes, _ = check(local.EMAIL, checked=True, matched=False, errors=(MISMATCH,), enabled=False)
    rotation.tap(rotation.fields(nodes)[4])
    local.shell("input", "keyevent", "KEYCODE_MOVE_END", "KEYCODE_DEL")
    sleep(1.7)
    check(local.EMAIL, checked=True, matched=True, errors=(), enabled=True, focus=form.CONFIRM)
    quiet(listener)
    print("PASS M036 — acord reînnoit, ultima eroare corectată, buton activ, zero conexiuni API.",
          flush=True)


def offline():
    privacy.offline()
    _, button = check(local.EMAIL, checked=True, matched=True, errors=(), enabled=True)
    rotation.tap(button)
    for _ in range(5):
        nodes = privacy.snapshot()
        if any(n.get("text") == privacy.UNCERTAIN for n in nodes):
            break
        sleep(.3)
    else:
        raise rotation.Failure("Lipsește dialogul de rezultat incert fără server.")
    rotation.tap(rotation.label(nodes, "Înapoi"))
    check(local.EMAIL, checked=True, matched=True, errors=(), enabled=True)
    privacy.offline()
    print("PASS M036 — încercare fără server, date și rol păstrate după Înapoi.", flush=True)


def post(listener, path, expected, status):
    # Validate in memory before forwarding. Only one request per connection.
    client, _ = listener.accept()
    with client:
        client.settimeout(10)
        raw = bytearray()
        header, payload = qa.forward_json(client, SimpleNamespace(sendall=raw.extend))
        require(header.startswith(f"POST /api/v1/auth/{path} HTTP/".encode())
                and payload == expected and payload.get("marketingConsent", False) is False,
                "Rută sau date diferite de formular. Cererea nu a fost transmisă.")
        with socket.create_connection(rotation.API, timeout=3) as api:
            api.settimeout(12)
            api.sendall(raw)
            del raw, payload
            response, result = qa.forward_json(api, client)
            require(response.split(b" ", 2)[1] == str(status).encode()
                    and b"\r\nset-cookie:" not in response.lower(),
                    "Status HTTP neașteptat sau sesiune emisă la confirmare.")
            return result["data"]


def register(listener):
    listener.settimeout(12)
    _, button = check(local.EMAIL, checked=True, matched=True, errors=(), enabled=True)
    quiet(listener)
    rotation.tap(button)
    response = post(listener, "registrations", {
        "firstName": "Test", "lastName": "Mobil", "email": local.EMAIL, "password": local.PASSWORD,
        "registrationIntent": INTENT, "acceptedTermsVersion": "2026-07-18", "marketingConsent": False,
    }, 201)
    require(response["emailVerificationRequired"] is True, "Confirmarea nu a fost solicitată.")
    _, dialog = intents.wait_for(local, "TextView", local.VERIFY_TITLE, timeout=25)
    local.verification(dialog)
    dialog = intents.reopen_confirmation(local, ROLE)
    code = local.verify_mail()
    quiet(listener)
    local.confirm_email(dialog, code)
    result = post(listener, "email-verifications", {"email": local.EMAIL, "code": code}, 200)
    del code
    require(result["verified"] is True and result["registrationIntent"] == INTENT,
            "Confirmarea nu a păstrat intenția selectată.")
    _, nodes = intents.wait_for(local, "TextView", local.CONFIRMED, timeout=25)
    local.confirmed_form(nodes)
    qa.no_saved_session()
    require(local.delivery_count() == 1, "Număr incorect de mesaje în Mailpit.")
    quiet(listener)


def run():
    require(not os.getenv("ADB_TRACE") and rotation.API == ("127.0.0.1", 4000)
            and local.PKG == privacy.local.PKG == "ro.sarbato.mobile.localqa"
            and local.SERIAL == privacy.local.SERIAL == form.ui.SERIAL == "emulator-5580",
            "Este necesar localQa pe Sarbato fără ADB_TRACE.")
    privacy.preflight()
    qa.no_saved_session()
    try:
        with socket.create_server(("127.0.0.1", 0), backlog=4) as guard, \
                rotation.reverse(guard.getsockname()[1]):
            invalid(guard)
        offline()
        require(not local.delivery_ids(), "Există deja un mesaj pentru identitatea de test.")
        with socket.create_server(("127.0.0.1", 0), backlog=4) as listener, \
                rotation.reverse(listener.getsockname()[1]):
            register(listener)
        intents.verify_new_account(local.EMAIL, local.PASSWORD, INTENT)
        print("PASS M036 — un POST 201, un email, confirmare 200, rol recitit în NestJS.", flush=True)
    finally:
        local.shell("am", "force-stop", local.PKG)


if __name__ == "__main__":
    signal.signal(signal.SIGTERM, signal.default_int_handler)
    try:
        run()
    except (rotation.Failure, intents.Failure, privacy.Failure, local.VerificationError, RuntimeError) as error:
        sys.exit(f"FAIL M036 — {error}")
    except (Exception, KeyboardInterrupt) as error:
        sys.exit(f"FAIL M036 — {type(error).__name__}")
