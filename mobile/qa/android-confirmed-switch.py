#!/usr/bin/env python3
"""M008 localQa. A → B → logout B → A, un singur task și două sesiuni volatile."""
from importlib.util import module_from_spec, spec_from_file_location
import os
from pathlib import Path
import re
import secrets
import signal
import socket
import sys
from time import sleep

sys.dont_write_bytecode = True
from confirmed_ui import qa, open_confirmed, local, rotation, intents, require, roles


def load(name):
    spec = spec_from_file_location(name, Path(__file__).with_name(f"android-{name}.py"))
    module = module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


share = load("verification-link")
persistence = load("confirmed-persistence")
actions = persistence.actions


def volatile_only():
    qa.no_saved_session()
    require(not persistence.preference(), "Sesiune sau identificator salvat pentru remember=false.")


def activity():
    # Două EntryActivity pot coexista. Asociem mResumed cu propria instanță Java.
    dump = local.shell("dumpsys", "activity", roles.ENTRY)
    active = []
    for block in re.split(rb"(?m)^[ \t]*ACTIVITY[ \t]+", dump)[1:]:
        header = block.split(b"\n", 1)[0]
        if not header.startswith(roles.ENTRY.encode() + b" ") or b"mResumed=true" not in block:
            continue
        pid = re.search(rb"\bpid=(\d+)", header)
        instance = re.search(rb"Local Activity ([0-9a-fA-F]+) State:", block)
        require(pid and instance, "Identitate EntryActivity incompletă.")
        active.append((pid[1], instance[1]))
    require(len(active) == 1, "EntryActivity activă absentă sau ambiguă.")
    return persistence.task(), *active[0]


def login(account, session):
    _, nodes = intents.wait_for(account, "TextView", account.CONFIRMED, timeout=20)
    field = account.confirmed_form(nodes)[1]
    remember = rotation.label(nodes, "Ține-mă conectat")
    require(remember.get("checked") == "true", "Opțiunea inițială nu este bifată.")
    rotation.tap(remember)
    account.type_at(*intents.center(field), account.PASSWORD)
    sleep(1.7)
    nodes = rotation.snapshot()
    fields = rotation.fields(nodes)
    require(len(fields) == 2 and fields[0].get("text") == account.EMAIL
            and fields[1].get("password") == "true"
            and fields[1].get("text") in {mask * len(account.PASSWORD) for mask in "•●*"},
            "Identitate sau mască incorectă înainte de login.")
    require(rotation.label(nodes, "Ține-mă conectat").get("checked") == "false",
            "Memorarea sesiunii nu a fost dezactivată.")
    actions.quiet(session)
    rotation.tap(actions.button(nodes, actions.LOGIN))
    actions.exchange(session, "POST", "auth/sessions", 200,
                     {"email": account.EMAIL, "password": account.PASSWORD, "remember": False})
    require(session.cookie, "Cookie HttpOnly lipsă la login.")
    # Session verifică implicit o amprentă persistentă la primul GET. Aici verificăm
    # absența ei înainte și după GET, păstrând comparația strictă a cookie-ului.
    volatile_only()
    session.saved = True
    logout = persistence.events(session)
    volatile_only()
    return logout


def exercise(listener, link, marker, first, second):
    login(local, first)
    original = activity()
    print("PASS M008 — A, login 200 fără memorare și GET /workspaces 200.", flush=True)

    share.private_share(link, keep_task=True)
    confirm = share.preview(share.local.EMAIL)
    actions.quiet(listener)
    rotation.tap(confirm)
    share.confirm_request(listener, marker, used=False)
    logout = login(share.local, second)
    require(not secrets.compare_digest(first.cookie, second.cookie), "A și B au aceeași sesiune.")
    current = activity()
    require(current[:2] == original[:2] and current[2] != original[2],
            "B nu este o instanță distinctă în același task și proces.")
    print("PASS M008 — B, link valid, sesiune distinctă, GET 200, același task și proces.", flush=True)

    # Același listener rămâne activ pe întreaga revenire, inclusiv în timpul DELETE.
    actions.quiet(listener)
    rotation.tap(logout)
    actions.exchange(second, "GET", "auth/csrf", 200)
    actions.exchange(second, "DELETE", "auth/session", 204)
    second.revoked = True
    _, nodes = intents.wait_for(local, "TextView", local.CONFIRMED, timeout=15)
    fields = local.confirmed_form(nodes)
    require(activity() == original and not any(n.get("text") in
            ("Evenimentele mele", "Deconectare", share.local.EMAIL) for n in nodes),
            "Nu a revenit formularul A inițial sau lista anterioară este încă vizibilă.")
    require(rotation.label(nodes, "Ține-mă conectat").get("checked") == "false"
            and all(n.get("enabled") == "true" for n in [*fields, actions.button(nodes, actions.LOGIN)]),
            "Formularul A este blocat sau memorarea s-a reactivat.")
    volatile_only()
    actions.quiet(listener)
    print("PASS M008 — logout B 204, instanța A inițială, formular gol de parolă, fără reconectare.",
          flush=True)


def run(scenario=exercise):
    require(local.PKG == share.PKG == "ro.sarbato.mobile.localqa"
            and local.SERIAL == share.local.SERIAL == "emulator-5580"
            and local.EMAIL != share.local.EMAIL and not os.getenv("ADB_TRACE"),
            "Sunt necesare două identități sintetice izolate pe Sarbato.")
    rotation.preflight()
    volatile_only()
    link, marker, _ = share.register()
    try:
        open_confirmed()
        with socket.create_server(("127.0.0.1", 0), backlog=4) as listener, \
                rotation.reverse(listener.getsockname()[1]):
            listener.settimeout(15)
            first, second = persistence.Session(listener), persistence.Session(listener)
            try:
                scenario(listener, link, marker, first, second)
            finally:
                # A a fost înlocuită local, dar poate fi încă validă pe server.
                failed = False
                for session in (second, first):
                    try:
                        if session.cookie and not session.revoked:
                            session.revoke()
                    except Exception:
                        failed = True
                    finally:
                        session.cookie = session.saved = None
                require(not failed, "Revocarea sesiunilor de test nu a putut fi confirmată.")
            actions.quiet(listener)
    finally:
        local.shell("am", "force-stop", local.PKG)
        share.check_history(marker)


if __name__ == "__main__":
    signal.signal(signal.SIGTERM, signal.default_int_handler)
    try:
        run()
    except (rotation.Failure, intents.Failure, local.VerificationError,
            share.rotation.Failure, share.intents.Failure, share.local.VerificationError) as error:
        sys.exit(f"FAIL M008 — {error}")
    except (Exception, KeyboardInterrupt) as error:
        sys.exit(f"FAIL M008 — {type(error).__name__}")
