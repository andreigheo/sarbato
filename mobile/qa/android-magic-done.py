#!/usr/bin/env python3
"""M030 localQa — Gata în Gboard, recreare, Înapoi și pauza aceleiași adrese."""
from importlib.util import module_from_spec, spec_from_file_location
import os
from pathlib import Path
import re
import signal
import socket
import sys
from time import monotonic

sys.dont_write_bytecode = True
spec = spec_from_file_location("sent", Path(__file__).with_name("android-magic-sent.py"))
sent = module_from_spec(spec)
spec.loader.exec_module(sent)
magic, storage, limit = sent.magic, sent.storage, sent.limit
recreation = magic.entry.errors.load("magic-recreate")
form = recreation.errors
ui, ime, roles, qa, require = magic.ui, magic.ime, magic.roles, magic.qa, magic.require
stage = "precondiții"


def done(listener, instance, address, field, *, repeat=False):
    if repeat:
        roles.click(field)
    else:
        # Spre deosebire de type_at, enter lasă tastatura deschisă.
        qa.rotation.enter(field, address)
    ime.wait_for_ime(magic.entry.keyboard.FULL)
    nodes = form.editor(instance, address)  # Gboard, Email 291, IME_ACTION_DONE
    if not repeat:
        exists = sent.account_exists(address)
        require((exists is False or (address == sent.FALLBACK and exists is None))
                and sent.empty_inbox(address), "Destinatar indisponibil pentru QA.")
    magic.entry.tap_key(listener, nodes)


def cooldown(listener, items, instance, started, visible):
    before = monotonic()
    require(before - started < 57, "Pauza de 60 s nu mai poate fi verificată.")
    roles.click(items[sent.RESEND])
    qa.quiet(listener)
    nodes = ui.snapshot()
    values = [int(match[1]) for n in nodes if n["class"] == "android.widget.TextView"
              and (match := re.fullmatch(r"Poți retrimite linkul peste ([1-9]\d?) s\.", n["text"]))]
    # Termenul începe între trimiterea inițială și prima afișare M030.
    require(len(values) == 1 and 0 < values[0] <= 60 and
            59 - (monotonic() - started) <= values[0] <= 62 - (before - visible)
            and magic.active_entry() == instance, "Pauza lipsește sau a fost resetată.")
    dismiss = sent.pending.actions.button(nodes, "Am înțeles")
    require(dismiss["enabled"] == "true", "Dialogul pauzei nu poate fi închis.")
    roles.click(dismiss)
    qa.quiet(listener)
    print(f"PASS M030 — pauză păstrată, {values[0]} s rămase, fără alt POST.", flush=True)


def exercise(listener, address):
    global stage
    stage = "M018 → M029 gol"
    nodes, _ = magic.entry.open_login()
    trigger = magic.login.control(nodes, "Button", magic.login.MAGIC)
    sent.pending.actions.open_magic(listener, trigger, "")
    instance, process, task = magic.active_entry(), storage.pid(), storage.task()
    require(process.isdigit(), "Proces localQa ambiguu.")
    field = form.ready(instance, "")[magic.EMAIL]
    stage = "Gata → un POST 202"
    done(listener, instance, address, field)
    started = monotonic()
    require(limit.rotation.API[0] == "127.0.0.1" and limit.rotation.API[1] != 4000,
            "Instanța NestJS izolată nu este confirmată.")
    limit.exchange(listener, 1, address)
    qa.quiet(listener)
    stage = "M030 fără IME"
    sent.page(address, instance)
    visible = monotonic()
    require(sent.empty_inbox(address), "Livrare Mailpit după cererea inițială.")
    print("PASS M029 → M030 — Gata în Gboard, HTTP 202, aceeași instanță, IME închis.", flush=True)

    stage = "recreare M030 și Înapoi din sistem"
    instance = recreation.recreate(listener, "yes", instance, process, task)
    sent.page(address, instance)
    roles.key("BACK")
    field = form.ready(instance, address)[magic.EMAIL]
    stage = "Gata pe aceeași adresă în pauza locală"
    done(listener, instance, address, field, repeat=True)
    qa.quiet(listener)
    items = sent.page(address, instance)
    cooldown(listener, items, instance, started, visible)

    stage = "săgeată M030 → M029 și revenire la tema inițială"
    roles.click(sent.page(address, instance)[sent.BACK])
    form.ready(instance, address)
    instance = recreation.recreate(listener, "no", instance, process, task)
    form.ready(instance, address)
    qa.quiet(listener)
    qa.no_saved_session()


def run():
    global stage
    require(not os.getenv("ADB_TRACE") and ui.PKG == ime.PKG == limit.local.PKG == "ro.sarbato.mobile.localqa"
            and ui.SERIAL == ime.SERIAL == limit.local.SERIAL == "emulator-5580", "Țintă localQa incorectă.")
    magic.privacy.preflight()
    base = magic.login.draft.BASE
    require(ui.display() == base and not magic.access.bound()
            and magic.access.get("secure", "default_input_method").startswith(magic.GBOARD),
            "Profil inițial incorect, TalkBack activ sau Gboard indisponibil.")
    qa.no_saved_session()
    with limit.membership.private_api():
        stage = "destinatar QA"
        address = sent.recipient()
        with socket.create_server(("127.0.0.1", 0), backlog=4) as listener, \
                qa.rotation.reverse(listener.getsockname()[1]), \
                magic.login.draft.setting("secure", ime.SETTING, "1"):
            listener.settimeout(12)
            try:
                exercise(listener, address)
            finally:
                try:
                    limit.login.stop_localqa()
                finally:
                    ime.shell("cmd", "uimode", "night", base[3])
                    require(sent.empty_inbox(address), "Livrare Mailpit neașteptată la final.")
            qa.quiet(listener)
    magic.privacy.offline()
    qa.no_saved_session()
    require(ui.display() == base, "Profilul inițial nu a fost restaurat.")
    print("PASS M030 — recreare, Înapoi din sistem și săgeată, adresă păstrată, zero livrări Mailpit.")


if __name__ == "__main__":
    if len(sys.argv) != 1:
        sys.exit("Utilizare — python3 -B mobile/qa/android-magic-done.py")
    signal.signal(signal.SIGTERM, signal.default_int_handler)
    try:
        run()
    except (RuntimeError, magic.privacy.Failure, qa.rotation.Failure, qa.intents.Failure,
            qa.local.VerificationError) as error:
        sys.exit(f"FAIL M030 — {stage} — {error}")
    except (Exception, KeyboardInterrupt) as error:
        sys.exit(f"FAIL M030 — {stage} — {type(error).__name__}")
