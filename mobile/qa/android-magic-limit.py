#!/usr/bin/env python3
"""M029/M030 localQa — patru adrese distincte, o singură cotă NestJS privată."""
from importlib.util import module_from_spec, spec_from_file_location
import os
from pathlib import Path
import re
import secrets
import signal
import socket
import sys
from time import monotonic
from types import SimpleNamespace

sys.dont_write_bytecode = True
spec = spec_from_file_location("membership", Path(__file__).with_name("android-login-membership.py"))
membership = module_from_spec(spec)
spec.loader.exec_module(membership)
login, actions, require = membership.login, membership.actions, membership.require
local, rotation, intents, qa = login.local, login.rotation, login.intents, login.qa
ADDRESSES = tuple(f"m{i}{secrets.token_hex(3)}@qa.test" for i in range(4))
UPDATED = "b" + ADDRESSES[-1]
ROUTE = b"POST /api/v1/auth/magic-link-requests HTTP/"


def number(header, name):
    values = re.findall(rb"(?im)^" + name + rb":[ \t]*(\d+)[ \t]*\r?$", header)
    require(len(values) == 1, "Antet de limitare absent sau ambiguu.")
    return int(values[0])


def exchange(listener, attempt, address):
    # Keep the actual throttler headers; forward the response unchanged.
    client, _ = listener.accept()
    with client:
        client.settimeout(10)
        raw = bytearray()
        request, data = qa.forward_json(client, SimpleNamespace(sendall=raw.extend))
        require(request.startswith(ROUTE) and data == {"email": address}
                and not re.search(rb"(?im)^(cookie|authorization):", request),
                "Rută, adresă sau autentificare neașteptată la POST.")
        header = re.sub(rb"(?im)^connection:[^\r\n]*\r\n", b"", request)
        with socket.create_connection(rotation.API, timeout=3) as api:
            api.settimeout(10)
            api.sendall(header[:-2] + b"Connection: close\r\n\r\n" + raw[len(request):])
            response, result = qa.forward_json(api, client)
    status = response.split(b" ", 2)[1]
    require(b"\r\nset-cookie:" not in response.lower(), "Cookie emis la cererea de link.")
    if attempt <= 3:
        require(status == b"202" and result.get("data") == {"accepted": True}
                and result["data"]["accepted"] is True, "Lipsește răspunsul neutru HTTP 202.")
        reset = number(response, b"X-RateLimit-Reset")
        require(number(response, b"X-RateLimit-Limit") == 3
                and number(response, b"X-RateLimit-Remaining") == 3 - attempt
                and 0 < reset <= 60 and (attempt != 1 or reset == 60),
                "Cota NestJS nu corespunde celor 3 cereri pe minut.")
        return
    require(status == b"429" and result.get("status") == 429 and result.get("code") == "RATE_LIMITED"
            and 0 < number(response, b"Retry-After") <= 60, "Lipsește 429 RATE_LIMITED cu Retry-After.")


def dismiss_limit():
    # intents.wait_for treats this exact notice as an unexpected rate limit.
    nodes = rotation.await_screen(intents.LIMIT)
    require(not rotation.fields(nodes) and any(n.get("class") == "android.widget.TextView"
            and n.get("text") == intents.LIMIT for n in nodes), "Lipsește dialogul de limitare.")
    rotation.tap(actions.button(nodes, "Am înțeles"))
    rotation.await_screen(actions.MAGIC_TITLE)


def enter_address(nodes, address):
    field, = rotation.fields(nodes)
    previous = field.get("text", "")
    if previous:
        rotation.tap(field)
        local.shell("input", "keyevent", "KEYCODE_MOVE_END", *(["KEYCODE_DEL"] * len(previous)))
        field, = rotation.fields(actions.magic_form(""))
    local.type_at(*intents.center(field), address)
    return actions.magic_form(address)


def no_delivery():
    require(not any(membership.inbox(address) for address in (*ADDRESSES, UPDATED)),
            "Indexul Mailpit trebuie să rămână gol pentru toate adresele sintetice.")


def exercise(listener):
    require(b"Status: ok" in local.shell("am", "start", "-S", "-W", *login.roles.LAUNCH),
            "Pornirea localQa a eșuat.")
    rotation.tap(login.welcome())
    _, nodes = intents.wait_for(local, "TextView", login.TITLE)
    fields = rotation.fields(nodes)
    require(len(fields) == 2 and not any(n.get("text") for n in fields)
            and all(n.get("text") != local.CONFIRMED for n in nodes), "M018 trebuie să pornească gol.")
    origin, nodes = actions.open_magic(listener, actions.button(nodes, actions.MAGIC_OPEN), "")
    current = actions.active_entry()
    for attempt, address in enumerate(ADDRESSES, 1):
        nodes = enter_address(nodes, address)
        actions.quiet(listener)
        if attempt == 1:
            started = monotonic()
        rotation.tap(actions.button(nodes, actions.MAGIC_SEND))
        exchange(listener, attempt, address)
        if attempt <= 3:
            nodes = actions.change_magic_address(listener, address, current)
        else:
            require(monotonic() - started < 60, "Cele patru POST-uri au depășit un minut.")
            dismiss_limit()
            nodes = actions.magic_form(address)
        require(actions.active_entry() == current, "M029 a fost înlocuit după trimitere.")
        qa.no_saved_session()
        require(not membership.inbox(address), "Livrare Mailpit neașteptată.")

    # Prove the editor still accepts changes and return the edited address only.
    rotation.tap(rotation.fields(nodes)[0])
    local.shell("input", "keyevent", "KEYCODE_MOVE_HOME", "KEYCODE_B")
    nodes = actions.magic_form(UPDATED)
    actions.quiet(listener)
    rotation.tap(actions.button(nodes, actions.USE_PASSWORD))
    _, nodes = intents.wait_for(local, "TextView", login.TITLE)
    fields = rotation.fields(nodes)
    require(actions.active_entry() == origin
            and [n.get("content-desc") for n in fields] == ["Email", "Parolă"]
            and fields[0].get("text") == UPDATED and not fields[1].get("text")
            and fields[1].get("password") == "true" and all(n.get("enabled") == "true" for n in fields)
            and actions.button(nodes, actions.LOGIN).get("enabled") == "true"
            and actions.button(nodes, actions.MAGIC_OPEN).get("enabled") == "true"
            and all(n.get("text") != local.CONFIRMED for n in nodes),
            "Întoarcerea în M018 cu adresa actuală și parola goală a eșuat.")
    qa.no_saved_session()
    actions.quiet(listener)
    no_delivery()
    actions.quiet(listener)


def run():
    require(not os.getenv("ADB_TRACE") and local.PKG == "ro.sarbato.mobile.localqa"
            and local.SERIAL == "emulator-5580" and actions.rotation is rotation is qa.rotation
            and float(local.shell("settings", "get", "system", "font_scale")) == 1,
            "Este necesar profilul localQa Sarbato, font 100%, fără ADB_TRACE.")
    with membership.private_api():
        require(rotation.API[0] == "127.0.0.1" and rotation.API[1] != 4000, "API privat neconfirmat.")
        rotation.preflight()
        qa.no_saved_session()
        no_delivery()
        with socket.create_server(("127.0.0.1", 0), backlog=4) as listener, \
                rotation.reverse(listener.getsockname()[1]):
            listener.settimeout(12)
            try:
                exercise(listener)
            finally:
                login.stop_localqa()
    print("PASS M029/M030 — 4 adrese distincte, 3 răspunsuri 202 cu Schimbă adresa în 60 s, "
          "apoi 429 RATE_LIMITED cu Retry-After, "
          "dialog, editor păstrat, adresa editată în M018, fără livrare Mailpit sau sesiune.")


if __name__ == "__main__":
    if len(sys.argv) != 1:
        sys.exit("Utilizare — python3 -B mobile/qa/android-magic-limit.py")
    signal.signal(signal.SIGTERM, signal.default_int_handler)
    try:
        run()
    except (rotation.Failure, intents.Failure, local.VerificationError) as error:
        sys.exit(f"FAIL M029 — {error}")
    except (Exception, KeyboardInterrupt) as error:
        sys.exit(f"FAIL M029 — {type(error).__name__}")
