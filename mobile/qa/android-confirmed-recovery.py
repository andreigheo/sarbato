#!/usr/bin/env python3
"""M008 localQa. Login real, întrerupere GET, reîncărcare și logout fără persistență."""
from concurrent.futures import ThreadPoolExecutor
from importlib.util import module_from_spec, spec_from_file_location
from pathlib import Path
import secrets
import select
import signal
import socket
import sys
from time import monotonic, sleep

sys.dont_write_bytecode = True
spec = spec_from_file_location("actions", Path(__file__).with_name("android-confirmed-actions.py"))
actions = module_from_spec(spec)
spec.loader.exec_module(actions)
local, rotation, intents, qa = actions.local, actions.rotation, actions.intents, actions.qa
require = rotation.require
ERROR = "Nu ai conexiune"
GUIDANCE = "Verifică internetul și încearcă din nou."
RELOAD = "Încearcă din nou"
EVENTS = "Evenimentele mele"
EMPTY = "Te-ai conectat. Nu ai încă evenimente în acest cont."
LOGOUT = "Deconectare"


def interrupt_get(listener, expected_cookie):
    # Read the request, never forward it or write any HTTP response to the client.
    client, _ = listener.accept()
    with client:
        client.settimeout(4)
        with client.makefile("rb") as stream:
            require(stream.readline(512).startswith(b"GET /api/v1/workspaces HTTP/"),
                    "După login se aștepta doar GET /workspaces.")
            cookie = False
            remaining = 32768
            while True:
                line = stream.readline(remaining + 1)
                remaining -= len(line)
                require(remaining >= 0 and line.endswith(b"\r\n"), "Antet GET incomplet.")
                if line == b"\r\n":
                    break
                if line[:7].lower() == b"cookie:":
                    require(not cookie and secrets.compare_digest(line[7:].strip(), expected_cookie),
                            "Cookie duplicat sau schimbat la GET /workspaces întrerupt.")
                    cookie = True
            require(cookie, "GET /workspaces fără cookie de sesiune.")


def reload_control():
    deadline = monotonic() + 18
    while monotonic() < deadline:
        nodes = rotation.snapshot()
        if not any(n.get("class") == "android.widget.TextView" and n.get("text") == ERROR
                   for n in nodes):
            sleep(.2)
            continue
        texts = sorted(n.get("text") for n in nodes if n.get("text"))
        require(not rotation.fields(nodes) and texts == sorted((ERROR, GUIDANCE, RELOAD)),
                "M041 incomplet sau date de cont vizibile înainte de recitire.")
        reload_button = actions.button(nodes, RELOAD)
        require(reload_button.get("enabled") == reload_button.get("clickable") == "true",
                "Butonul Încearcă din nou nu este disponibil.")
        return reload_button
    raise rotation.Failure("Nu s-a afișat eroarea de încărcare a evenimentelor.")


def interrupted(listener, cookie):
    interrupt_get(listener, cookie)
    dropped = 1
    # A slow UIAutomator dump must not leave the optional transport retry
    # unanswered until Android's read timeout. Only the main thread owns the socket.
    with ThreadPoolExecutor(max_workers=1) as pool:
        control = pool.submit(reload_control)
        while not control.done():
            if select.select([listener], [], [], .1)[0]:
                require(dropped == 1 and not control.done(),
                        "Cerere suplimentară înainte de reluarea explicită.")
                interrupt_get(listener, cookie)
                dropped += 1
        reload_button = control.result()
    qa.no_saved_session()
    actions.quiet(listener)
    print(f"PASS M008 — POST login 200, remember=false, {dropped} GET /workspaces fără răspuns, "
          "fără GET /me, M041 și Încearcă din nou.", flush=True)
    return reload_button


def events_dialog(listener):
    _, nodes = intents.wait_for(local, "TextView", EVENTS, timeout=15)
    logout = actions.button(nodes, LOGOUT)
    require(any(n.get("class") == "android.widget.TextView" and n.get("text") == EMPTY
                for n in nodes) and logout.get("enabled") == logout.get("clickable") == "true"
            and not any(n.get("text", "").casefold() in (ERROR.casefold(), GUIDANCE.casefold(), RELOAD.casefold())
                        for n in nodes), "Dialogul de evenimente nu a înlocuit starea de eroare.")
    qa.no_saved_session()
    actions.quiet(listener)
    return logout


def recover(listener):
    _, _, check = actions.form()
    rotation.tap(check)
    # The only accepted POST on this mapping. Every subsequent exchange validates
    # the method and path before forwarding, with no pending connections between steps.
    cookie = actions.login(listener, local.PASSWORD, remember=False, status=200)
    rotation.tap(interrupted(listener, cookie))
    actions.account_reads(listener, cookie)
    events_dialog(listener)
    print("PASS M008 — Încearcă din nou a produs GET /workspaces 200 apoi GET /me 200 "
          "cu aceeași sesiune, dialogul este activ.", flush=True)

    pid, instance = rotation.activity()
    local.shell("cmd", "uimode", "night", "yes")
    deadline = monotonic() + 10
    while monotonic() < deadline:
        sleep(.25)
        try:
            new_pid, new_instance = rotation.activity()
        except rotation.Failure:
            continue  # Activity may be between onStop and onResume.
        require(new_pid == pid, "Proces schimbat în timpul recreării.")
        if new_instance != instance and local.shell("cmd", "uimode", "night").split()[-1:] == [b"yes"]:
            break
    else:
        raise rotation.Failure("Recrearea activității în același proces nu s-a confirmat.")
    logout = events_dialog(listener)
    print("PASS M008 — dialog recuperat după recreare, fără cereri sau sesiune în preferințe.",
          flush=True)

    rotation.tap(logout)
    actions.exchange(listener, "GET", "auth/csrf", 200, cookie=cookie)
    actions.exchange(listener, "DELETE", "auth/session", 204, cookie=cookie)
    _, nodes = intents.wait_for(local, "Button", "Am o invitație")
    require({"Creează un cont", actions.LOGIN} <= {n.get("text") for n in nodes}
            and not rotation.fields(nodes), "Deconectarea nu a readus M002.")
    qa.no_saved_session()
    actions.quiet(listener)


def run():
    actions.open_confirmed()
    with socket.create_server(("127.0.0.1", 0), backlog=4) as listener, \
            rotation.reverse(listener.getsockname()[1]):
        listener.settimeout(12)
        try:
            recover(listener)
        finally:
            local.shell("cmd", "uimode", "night", "no")
            require(local.shell("cmd", "uimode", "night").split()[-1:] == [b"no"],
                    "Tema inițială nu s-a restaurat.")
        actions.quiet(listener)
    print("PASS M008 — logout 204, revenire M002, un singur POST de login.", flush=True)


if __name__ == "__main__":
    signal.signal(signal.SIGTERM, signal.default_int_handler)
    try:
        run()
    except (rotation.Failure, intents.Failure, local.VerificationError, RuntimeError) as error:
        sys.exit(f"FAIL M008 — {error}")
    except (Exception, KeyboardInterrupt) as error:
        sys.exit(f"FAIL M008 — {type(error).__name__}")
