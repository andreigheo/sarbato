#!/usr/bin/env python3
"""M033 localQa — un POST real, proces nou în același task, pauză păstrată."""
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

sys.dont_write_bytecode = True
spec = spec_from_file_location("background", Path(__file__).with_name("android-clock-background.py"))
background = module_from_spec(spec)
spec.loader.exec_module(background)
sent, storage, magic = background.sent, background.storage, background.magic
membership = background.limit.membership
actions, login, qa = membership.actions, membership.login, background.qa
local, rotation, roles, require = qa.local, qa.rotation, background.roles, background.require
# Instanță privată a android-magic-sent.py. Verificăm exclusiv adresa QA generată,
# fără alegerea automată a adresei din planșă sau acceptarea unui rezultat DB necunoscut.
ADDRESS = sent.FALLBACK = "r" + secrets.token_hex(6) + "@qa.test"
stage = "precondiții"


def absent():
    require(sent.account_exists(ADDRESS) is False and sent.empty_inbox(ADDRESS),
            "Destinatarul nu este confirmat liber în DB și Mailpit.")


def stop_in_background(listener, process, task, instance, accepted):
    roles.key("HOME")
    deadline = min(monotonic() + 6, accepted + 50)
    while not background.stopped(instance):
        require(monotonic() < deadline, "M033 nu s-a oprit în fundal.")
        sleep(.15)
    qa.quiet(listener)
    require(storage.pid() == process and storage.task() == task and background.stopped(instance)
            and monotonic() < accepted + 50, "Ținta sau fereastra de oprire s-a schimbat.")
    local.shell("am", "kill", "--user", "current", local.PKG)
    deadline = min(monotonic() + 6, accepted + 55)
    while storage.pid():
        require(monotonic() < deadline, "Procesul localQa nu s-a oprit.")
        sleep(.15)
    # O pauză înghețată cât procesul lipsește trebuie să depășească toleranța de măsurare.
    require(not select.select([listener], [], [], 4)[0] and not storage.pid()
            and storage.task() == task and monotonic() < accepted + 58,
            "Cerere, repornire automată, task pierdut sau termen depășit.")
    qa.no_saved_session()


def check_pause(listener, nodes, instance, accepted):
    button = actions.button(nodes, actions.RESEND_LINK)
    qa.quiet(listener)
    tapped = monotonic()
    require(tapped - accepted < 58, "Pauza nu mai poate fi verificată în timp util.")
    rotation.tap(button)
    released = monotonic()
    qa.quiet(listener)
    close, dialog = qa.intents.wait_for(local, "Button", "Am înțeles")
    seconds = [int(match[1]) for n in dialog if n.get("class") == "android.widget.TextView"
               and (match := re.fullmatch(r"Poți retrimite linkul peste ([1-9]\d?) s\.", n.get("text", "")))]
    # Contorul rotunjește în sus. Comparăm cu 202, nu cu relansarea sau citirea UI.
    require(len(seconds) == 1 and 0 < seconds[0] <= 60
            and 59 - (released - accepted) <= seconds[0] <= 62 - (tapped - accepted)
            and not rotation.fields(dialog) and actions.active_entry() == instance,
            "Pauza inițială nu a continuat în procesul nou.")
    rotation.tap(close)
    qa.quiet(listener)
    restored = actions.reset_sent(ADDRESS, instance)
    print(f"M033 — la {tapped - accepted:.1f} s după 202, dialogul indică {seconds[0]} s rămase.",
          flush=True)
    return restored


def exercise(listener):
    global stage
    stage = "M018 → M032"
    nodes, _ = magic.entry.open_login()
    _, instance, form = actions.open_reset(listener, actions.button(nodes, actions.RESET_OPEN), "")
    # Intentul M032 nu conține adresa pe care procesul nou trebuie să o restaureze.
    field, = rotation.fields(form)
    local.type_at(*qa.intents.center(field), ADDRESS)
    send = actions.button(actions.reset_form(ADDRESS), actions.RESET_SEND)
    process, task = storage.pid(), storage.task()
    require(process.isdigit() and actions.active_entry(editor_id=321) == instance, "M032 instabil.")
    stage = "destinatar absent și POST 202"
    absent()
    qa.quiet(listener)
    rotation.tap(send)
    actions.exchange(listener, "POST", "auth/" + actions.RESET_ROUTE, 202, {"email": ADDRESS})
    accepted = monotonic()
    stage = "M033 în instanța inițială"
    actions.reset_sent(ADDRESS, instance)
    require(storage.pid() == process and storage.task() == task and sent.empty_inbox(ADDRESS),
            "Proces, task sau livrare neașteptată după 202.")
    stage = "HOME și oprire controlată"
    stop_in_background(listener, process, task, instance, accepted)
    stage = "relansare în același task"
    require(b"Status: ok" in local.shell("am", "start", "-W", *roles.LAUNCH), "Relansare eșuată.")
    qa.quiet(listener)
    # MAIN poate reveni înainte ca EntryActivity din taskul restaurat să fie resumed.
    deadline = min(monotonic() + 8, accepted + 58)
    while monotonic() < deadline:
        try:
            restored = actions.active_entry()
            break
        except rotation.Failure:
            sleep(.15)
    else:
        raise TimeoutError("Instanța restaurată nu a devenit activă.")
    current = storage.pid()
    require(current.isdigit() and current != process and storage.task() == task, "Restaurare neconfirmată.")
    nodes = actions.reset_sent(ADDRESS, restored)
    stage = "pauza inițială de 60 s"
    nodes = check_pause(listener, nodes, restored, accepted)
    stage = "Înapoi la M032 cu adresa păstrată"
    actions.back_from_reset_sent(listener, nodes, ADDRESS, restored, system=True)
    require(storage.pid() == current and storage.task() == task, "Proces sau task schimbat la revenire.")
    qa.no_saved_session()
    qa.quiet(listener)


def run():
    global stage
    require(not os.getenv("ADB_TRACE") and local.PKG == magic.ui.PKG == roles.local.PKG == "ro.sarbato.mobile.localqa"
            and local.SERIAL == magic.ui.SERIAL == roles.local.SERIAL == "emulator-5580"
            and actions.rotation is membership.rotation is rotation
            and re.fullmatch(r"r[0-9a-f]{12}@qa\.test", ADDRESS), "Configurare localQa incorectă.")
    magic.privacy.preflight()
    require(magic.ui.display() == magic.login.draft.BASE and not magic.access.bound(), "Profil incorect.")
    qa.no_saved_session()
    stage = "NestJS privat"
    with membership.private_api():
        host, port = rotation.API
        require(host == "127.0.0.1" and port != 4000 and membership.api._BASE == f"http://{host}:{port}/api/v1",
                "Instanța privată nu a fost confirmată.")
        with socket.create_server(("127.0.0.1", 0), backlog=4) as listener, \
                rotation.reverse(listener.getsockname()[1]):
            listener.settimeout(12)
            try:
                exercise(listener)
            finally:
                login.stop_localqa()
            qa.quiet(listener)
        stage = "absența livrării și a sesiunii"
        absent()
        qa.no_saved_session()
    magic.privacy.offline()
    print("PASS M033 — un POST 202, proces nou în același task, pauză păstrată, "
          "Înapoi la M032 cu aceeași adresă, fără retrimitere, livrare sau sesiune.")


if __name__ == "__main__":
    if len(sys.argv) != 1:
        sys.exit("Utilizare — python3 -B mobile/qa/android-reset-resume.py")
    signal.signal(signal.SIGTERM, signal.default_int_handler)
    try:
        run()
    except (Exception, KeyboardInterrupt, SystemExit) as error:
        sys.exit(f"FAIL M033 — {stage} ({type(error).__name__})")
