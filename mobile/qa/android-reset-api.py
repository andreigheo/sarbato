#!/usr/bin/env python3
"""M033 localQa. Patru adrese, un cont sintetic, fără login sau citirea linkurilor."""
from http.cookiejar import CookieJar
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
from urllib.request import HTTPHandler, HTTPCookieProcessor, OpenerDirector

sys.dont_write_bytecode = True
spec = spec_from_file_location("limit", Path(__file__).with_name("android-magic-limit.py"))
limit = module_from_spec(spec)
spec.loader.exec_module(limit)
membership, login, actions, require = limit.membership, limit.login, limit.actions, limit.require
local, rotation, intents, qa = limit.local, limit.rotation, limit.intents, limit.qa
BASE = "r" + secrets.token_hex(5) + "@qa.test"
ADDRESSES = tuple(prefix + BASE for prefix in ("", "b", "cb", "dcb"))
ADDRESS = ADDRESSES[1]  # Only the second request targets a registered account.
VERIFY = "Confirmă adresa de email Sarbato"
ROUTE = f"POST /api/v1/auth/{actions.RESET_ROUTE} HTTP/".encode("ascii")
stage = "precondiții localQa"


def inbox():
    return membership.inbox(ADDRESS)


def no_other_delivery():
    require(not any(membership.inbox(address) for address in ADDRESSES if address != ADDRESS),
            "Email neașteptat pentru o adresă fără cont.")


def register():
    # A duplicate registration also returns 201, but never sends a verification
    # message. Require a fresh delivery, not just the neutral registration body.
    no_other_delivery()
    require(not inbox(), "Adresa de înregistrare are deja mesaje.")
    jar = CookieJar()
    opener = OpenerDirector()
    opener.add_handler(HTTPHandler())
    opener.add_handler(HTTPCookieProcessor(jar))
    data = membership.api._request(opener, "/auth/registrations", method="POST", expected=201, body={
        "firstName": "Test", "lastName": "Mobil", "email": ADDRESS, "password": local.PASSWORD,
        "registrationIntent": "EVENT_ORGANIZER", "acceptedTermsVersion": "2026-07-18",
        "marketingConsent": False,
    })
    require(data["emailVerificationRequired"] is True and not jar, "Cont nou sau sesiune neașteptată.")
    return actions.wait_delivery({}, VERIFY, inbox=inbox)


def open_form(listener):
    require(b"Status: ok" in local.shell("am", "start", "-S", "-W", *login.roles.LAUNCH),
            "Lansarea localQa a eșuat.")
    rotation.tap(login.welcome())
    login.enter_email()
    _, password, check = actions.form()
    rotation.tap(check)
    draft = "Qa7" + secrets.token_hex(4)
    local.type_at(*intents.center(password), draft)
    sleep(1.6)
    nodes, password, _ = actions.form(remember=False)
    require(password.get("text") in {mask * len(draft) for mask in "•●*"}
            and all(n.get("text") != actions.BANNER for n in nodes), "Stare inițială M018 incorectă.")
    origin, instance, nodes = actions.open_reset(listener, actions.button(nodes, actions.RESET_OPEN), local.EMAIL)
    # Only the edited address can be used for the POST and returned to M018.
    rotation.tap(rotation.fields(nodes)[0])
    local.shell("input", "keyevent", "KEYCODE_MOVE_END", *(["KEYCODE_DEL"] * len(local.EMAIL)))
    field, = rotation.fields(actions.reset_form(""))
    local.type_at(*intents.center(field), BASE)
    nodes = actions.reset_form(BASE)
    require(actions.active_entry() == instance, "Instanță M032 schimbată la editare.")
    actions.quiet(listener)
    return origin, instance, nodes


def next_address(nodes, instance, previous, address):
    # One physical key per change. Never resubmit the same address during its pause.
    field, = rotation.fields(nodes)
    require(field.get("text") == previous and address[1:] == previous and address[0] in "bcd",
            "Succesiune de adrese M032 incorectă.")
    rotation.tap(field)
    local.shell("input", "keyevent", "KEYCODE_MOVE_HOME", "KEYCODE_" + address[0].upper())
    nodes = actions.reset_form(address)
    require(actions.active_entry() == instance, "Schimbarea adresei a înlocuit M032.")
    return nodes


def repeat_tap(listener, client, instance):
    # Keep the first request pending until the second tap has been observed.
    nodes = rotation.snapshot()
    field, = rotation.fields(nodes)
    busy = actions.button(nodes, "Se trimite…")
    back = actions.button(nodes, actions.RESET_BACK)
    require(field.get("text") == ADDRESS and actions.active_entry() == instance
            and all(n.get("enabled") == "false" for n in (field, busy, back)),
            "Acțiuni active în timpul cererii M032.")
    left, top, right, bottom = map(int, re.findall(r"-?\d+", busy.get("bounds", "")))
    require(0 <= left < right <= 500 and 0 <= top < bottom <= 1055, "Buton M032 inaccesibil.")
    local.tap((left + right) // 2, (top + bottom) // 2)
    require(not select.select([listener, client], [], [], .6)[0],
            "Cerere dublată sau întreruptă la a doua apăsare.")


def exchange(listener, instance, attempt, address):
    client, _ = listener.accept()
    with client:
        client.settimeout(10)
        raw = bytearray()
        header, data = qa.forward_json(client, SimpleNamespace(sendall=raw.extend))
        require(header.startswith(ROUTE) and data == {"email": address}
                and not re.search(rb"(?im)^(cookie|authorization):", header),
                "Rută, autentificare sau corp POST incorect.")
        if attempt == 2:
            repeat_tap(listener, client, instance)
        request = re.sub(rb"(?im)^connection:[^\r\n]*\r\n", b"", header)
        with socket.create_connection(rotation.API, timeout=3) as api:
            api.settimeout(10)
            api.sendall(request[:-2] + b"Connection: close\r\n\r\n" + raw[len(header):])
            response, result = qa.forward_json(api, client)
    status = response.split(b" ", 2)[1]
    require(b"\r\nset-cookie:" not in response.lower(), "Cookie emis la resetare.")
    if attempt <= 3:
        require(status == b"202" and set(result) == {"data", "meta"}
                and set(result["meta"]) <= {"requestId"} and result["data"] == {"accepted": True}
                and result["data"]["accepted"] is True, "Răspuns de resetare diferit de cel neutru.")
        require(limit.number(response, b"X-RateLimit-Limit") == 3
                and limit.number(response, b"X-RateLimit-Remaining") == 3 - attempt
                and 0 < limit.number(response, b"X-RateLimit-Reset") <= 60, "Cotă M032 incorectă.")
    else:
        require(status == b"429" and result.get("status") == 429 and result.get("code") == "RATE_LIMITED"
                and 0 < limit.number(response, b"Retry-After") <= 60, "Lipsește 429 cu Retry-After.")


def dismiss_limit(instance, address):
    # intents.wait_for treats the rate limit as an unexpected error.
    nodes = rotation.await_screen(intents.LIMIT)
    require(actions.active_entry() == instance and not rotation.fields(nodes)
            and [n.get("text") for n in nodes if n.get("class") == "android.widget.TextView"
                 and n.get("text")] == [intents.LIMIT], "Dialog M032 incorect la 429.")
    rotation.tap(actions.button(nodes, "Am înțeles"))
    qa.no_saved_session()
    nodes = actions.reset_form(address)
    require(actions.active_entry() == instance, "Dialogul a înlocuit M032.")
    return nodes


def exercise(listener):
    global stage
    stage = "înregistrare sintetică înainte de fereastra de limitare, fără login"
    initial = register()
    stage = "M018 → M032, adresă precompletată și editare fără cerere"
    origin, instance, nodes = open_form(listener)
    require(inbox() == initial, "Livrare înainte de trimitere.")
    for attempt, address in enumerate(ADDRESSES, 1):
        stage = ("cont absent", "cont prezent și apăsare dublă", "al doilea cont absent", "limitare 429")[attempt - 1]
        if attempt > 1:
            nodes = next_address(nodes, instance, ADDRESSES[attempt - 2], address)
        actions.quiet(listener)
        if attempt == 1:
            started = monotonic()
        rotation.tap(actions.button(nodes, actions.RESET_SEND))
        exchange(listener, instance, attempt, address)
        if attempt == 4:
            require(monotonic() - started < 60, "Fereastra de limitare a fost depășită.")
            nodes = dismiss_limit(instance, address)
        else:
            sent = actions.reset_sent(address, instance)
            nodes = actions.back_from_reset_sent(listener, sent, address, instance, system=attempt == 2)
            if attempt == 1:
                require(inbox() == initial, "Livrare pentru alt destinatar.")
                no_other_delivery()
    # Wait only for the registered address, outside the four-request window.
    stage = "livrare unică de resetare"
    actions.quiet(listener)
    delivered = actions.wait_delivery(initial, actions.RESET, inbox=inbox)
    stage = "revenire M018 cu adresa editată, parola goală și memorarea debifată"
    actions.return_from_reset(listener, origin, instance, nodes, ADDRESSES[-1], remember=False, confirmed=False)
    no_other_delivery()
    require(inbox() == delivered and not membership.p.preference(),
            "Livrare suplimentară sau sesiune persistentă.")
    actions.quiet(listener)


def run():
    global stage
    require(not os.getenv("ADB_TRACE") and local.PKG == "ro.sarbato.mobile.localqa"
            and local.SERIAL == "emulator-5580" and actions.rotation is rotation is qa.rotation
            and local.EMAIL == actions.ADDRESS and re.fullmatch(r"a[0-9a-f]{6}@qa\.test", local.EMAIL)
            and re.fullmatch(r"Test9[0-9a-f]{16}", local.PASSWORD)
            and float(local.shell("settings", "get", "system", "font_scale")) == 1,
            "Profil localQa incorect.")
    stage = "pornire NestJS privat"
    with membership.private_api():
        stage = "verificare destinație și profil Android"
        host, port = rotation.API
        require(host == "127.0.0.1" and port != 4000 and membership.api._BASE == f"http://{host}:{port}/api/v1",
                "NestJS privat neconfirmat.")
        rotation.preflight()
        qa.no_saved_session()
        with socket.create_server(("127.0.0.1", 0), backlog=4) as listener, \
                rotation.reverse(listener.getsockname()[1]):
            listener.settimeout(12)
            try:
                exercise(listener)
            finally:
                login.stop_localqa()
    print("PASS M033 — 3 POST cu 202, același ecran neutru cu și fără cont, ambele reveniri la M032, "
          "dublă apăsare blocată, un email de resetare, al patrulea POST 429 cu Retry-After, M018 fără sesiune.")


if __name__ == "__main__":
    if len(sys.argv) != 1:
        sys.exit("Utilizare — python3 -B mobile/qa/android-reset-api.py")
    signal.signal(signal.SIGTERM, signal.default_int_handler)
    try:
        run()
    except (Exception, KeyboardInterrupt, SystemExit) as error:
        sys.exit(f"FAIL M033 — {stage} ({type(error).__name__})")
