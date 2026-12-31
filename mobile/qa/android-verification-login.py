#!/usr/bin/env python3
"""M006 din login cu adresă neverificată. Exclusiv localQa, NestJS și Mailpit locale."""
from concurrent.futures import ThreadPoolExecutor
from importlib.util import module_from_spec, spec_from_file_location
from pathlib import Path
import signal
import socket
import sys
from time import sleep

sys.dont_write_bytecode = True
spec = spec_from_file_location("resend", Path(__file__).with_name("android-verification-resend.py"))
qa = module_from_spec(spec)
spec.loader.exec_module(qa)
local, rotation, intents, require = qa.local, qa.rotation, qa.intents, qa.require
LOGIN, SUBMIT = "Bine ai revenit", "Conectează-te"


def login_form(*, changing=False):
    _, nodes = intents.wait_for(local, "TextView", LOGIN, timeout=25)
    fields = rotation.fields(nodes)
    require(len(fields) == 2 and [n.get("content-desc") for n in fields] == ["Email", "Parolă"],
            "Nu s-a deschis formularul de conectare.")
    email, password = fields
    require(password.get("password") == "true" and not password.get("text")
            and any(n.get("content-desc") == "Arată parola" for n in nodes),
            "Parola nu este goală și mascată la revenirea în login.")
    if changing:
        require(email.get("text") == local.EMAIL and email.get("focused") == "true",
                "Schimbă adresa nu a păstrat adresa de login și focusul pe Email.")
    qa.no_saved_session()
    return email, password


def restart_at_welcome():
    result = local.shell("am", "start", "-S", "-W", "-n",
                         local.PKG + "/ro.sarbato.mobile.LaunchActivity")
    require(b"Status: ok" in result, "Repornirea localQa a eșuat.")
    button, nodes = intents.wait_for(local, "Button", SUBMIT)
    require({"Creează un cont", "Am o invitație"} <= {n.get("text") for n in nodes}
            and not rotation.fields(nodes), "Ecranul de bun venit nu a fost confirmat.")
    qa.no_saved_session()
    local.tap(*intents.center(button))
    email, password = login_form()
    require(not email.get("text"), "Loginul inițial conține o adresă neașteptată.")
    local.type_at(*intents.center(email), local.EMAIL)
    return password


def check_exchange(listener, code):
    # Forward the app's single request and the real NestJS answer unchanged.
    # Only the result of the checks leaves this worker.
    listener.settimeout(30)
    client, _ = listener.accept()
    with client, socket.create_connection(rotation.API, timeout=3) as api:
        client.settimeout(10)
        api.settimeout(12)
        request, payload = qa.forward_json(client, api)
        if code is None:
            require(request.startswith(b"POST /api/v1/auth/sessions HTTP/")
                    and payload.get("email") == local.EMAIL and payload.get("password") == local.PASSWORD,
                    "Cererea de login nu corespunde contului înregistrat.")
        else:
            require(request.startswith(b"POST /api/v1/auth/email-verifications HTTP/")
                    and payload == {"email": local.EMAIL, "code": code},
                    "Confirmarea nu folosește adresa și codul inițial.")
        del payload
        response, body = qa.forward_json(api, client)
        status = response.split(b" ", 2)[1]
        require(b"\r\nset-cookie:" not in response.lower(), "Cookie neașteptat în răspuns.")
        if code is None:
            require(status == b"403" and body.get("code") == "EMAIL_NOT_VERIFIED",
                    "NestJS nu a respins conectarea cu EMAIL_NOT_VERIFIED.")
        else:
            require(status == b"200" and body["data"]["verified"] is True,
                    "NestJS nu a confirmat adresa.")


def submit(action, *, code=None):
    with socket.create_server(("127.0.0.1", 0), backlog=1) as listener, \
            ThreadPoolExecutor(max_workers=1) as pool, rotation.reverse(listener.getsockname()[1]):
        worker = pool.submit(check_exchange, listener, code)
        action()
        worker.result()


def verification(initial_ids):
    _, nodes = intents.wait_for(local, "TextView", local.VERIFY_TITLE, timeout=25)
    field, _, _ = local.verification(nodes)
    require(not field.get("text"), "Cod prezent înainte de confirmare.")
    require(local.delivery_ids() == initial_ids, "Mesajul inițial nu mai este singurul mesaj.")
    qa.no_saved_session()
    return nodes


def login(password, initial_ids):
    # After "Schimbă adresa", never refill the email on behalf of the app.
    local.type_at(*intents.center(password), local.PASSWORD)
    sleep(2)
    button, nodes = intents.wait_for(local, "Button", SUBMIT)
    fields = rotation.fields(nodes)
    require(len(fields) == 2 and fields[0].get("text") == local.EMAIL
            and fields[1].get("password") == "true"
            and fields[1].get("text") in {glyph * len(local.PASSWORD) for glyph in "•●*"},
            "Adresa sau mascarea parolei nu corespunde înainte de conectare.")
    submit(lambda: local.tap(*intents.center(button)))
    return verification(initial_ids)


def change_address(nodes):
    change = rotation.label(nodes, local.VERIFY_CHANGE)
    rotation.tap(change)
    _, password = login_form(changing=True)
    print("PASS M006 — Schimbă adresa, login cu adresa păstrată, parola goală și mascată.", flush=True)
    return password


def exercise():
    with rotation.reverse(rotation.API[1]):
        qa.start(local)
        intents.submit(local, intents.DEFAULT)
        code = local.verify_mail()
        initial_ids = local.delivery_ids()
        require(len(initial_ids) == 1, "Înregistrarea trebuie să producă exact un mesaj.")
        qa.no_saved_session()

    nodes = login(restart_at_welcome(), initial_ids)
    password = change_address(nodes)
    login(password, initial_ids)
    pid, instance = rotation.activity()
    local.shell("cmd", "uimode", "night", "yes")
    sleep(1.2)
    nodes = verification(initial_ids)
    new_pid, new_instance = rotation.activity()
    require(pid == new_pid and instance != new_instance, "Recrearea EntryActivity nu s-a confirmat.")
    print("PASS M006 — recreare din login, aceeași adresă în dialog, fără sesiune.", flush=True)

    password = change_address(nodes)
    nodes = login(password, initial_ids)
    submit(lambda: local.confirm_email(nodes, code), code=code)
    login_form()
    local.confirmed_form(local.expect(local.CONFIRMED))
    require(local.delivery_ids() == initial_ids, "A apărut alt mesaj de confirmare.")
    print("PASS M006 — HTTP 403 EMAIL_NOT_VERIFIED, cod inițial acceptat, revenire la login.", flush=True)


def run():
    rotation.preflight()
    require(float(local.shell("settings", "get", "system", "font_scale")) == 1,
            "Este necesar font 100%.")
    qa.no_saved_session()
    try:
        exercise()
    finally:
        try:
            local.shell("am", "force-stop", local.PKG)
        finally:
            local.shell("cmd", "uimode", "night", "no")


if __name__ == "__main__":
    signal.signal(signal.SIGTERM, signal.default_int_handler)
    try:
        run()
    except (rotation.Failure, intents.Failure, local.VerificationError) as error:
        sys.exit(f"FAIL M006 — {error}")
    except (Exception, KeyboardInterrupt):
        sys.exit("FAIL M006 — test întrerupt sau infrastructură locală indisponibilă.")
