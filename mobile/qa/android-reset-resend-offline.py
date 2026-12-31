#!/usr/bin/env python3
"""M033 localQa — retrimitere întreruptă prin pierderea conexiunii sau oprirea procesului."""
from importlib.util import module_from_spec, spec_from_file_location
import os
from pathlib import Path
import re
import select
import signal
import socket
import sys
from time import monotonic
from types import SimpleNamespace

sys.dont_write_bytecode = True
spec = spec_from_file_location("reset_resume", Path(__file__).with_name("android-reset-resume.py"))
reset = module_from_spec(spec)
spec.loader.exec_module(reset)
magic, storage, membership = reset.magic, reset.storage, reset.membership
local, rotation, qa, actions = reset.local, reset.rotation, reset.qa, reset.actions
ADDRESS, require = reset.ADDRESS, reset.require
ROUTE = "auth/" + actions.RESET_ROUTE
SUCCESS = "Am primit cererea. Verifică emailul."
WAIT = re.compile(r"Nu am putut confirma rezultatul\. Verifică mesajele sau încearcă din nou peste "
                  r"([1-9]|[1-5][0-9]|60) s\.")
RESEND_WAIT = re.compile(r"Poți retrimite linkul peste ([1-9]|[1-5][0-9]|60) s\.")
stage = "precondiții"


def interrupt(listener, button, instance, process, task, kill):
    global stage
    stage = "POST de retrimitere"
    qa.quiet(listener)
    started = monotonic()
    rotation.tap(button)
    listener.settimeout(8)
    client, _ = listener.accept()
    accepted = monotonic()
    with client:
        client.settimeout(2)
        # Nicio conexiune upstream și niciun răspuns către Android pentru acest POST.
        header, data = qa.forward_json(client, SimpleNamespace(sendall=lambda _: None))
        require(header.startswith(f"POST /api/v1/{ROUTE} HTTP/".encode()) and data == {"email": ADDRESS}
                and not re.search(rb"(?im)^(cookie|authorization):", header), "Contract POST incorect.")
        stage = "Se retrimite… și acțiuni blocate"
        nodes = rotation.snapshot()
        require(not any(" ".join(n.get("text", "").split()) == SUCCESS for n in nodes),
                "Succes prematur în așteptarea răspunsului.")
        buttons = [n for n in nodes if n.get("class") == "android.widget.Button"]
        require([n.get("text") for n in buttons] == [actions.OPEN_MAIL, "Se retrimite…"]
                and all(n.get("enabled") == "false" for n in buttons)
                and not rotation.fields(nodes) and actions.active_entry() == instance,
                "Starea de așteptare M033 este incorectă.")
        # Separăm apăsarea de eroare cu mai mult decât toleranța contorului.
        # Monitorizăm ambele socketuri până la închidere, înainte de timeoutul de 12 s.
        require(not select.select([listener, client], [], [], max(0, accepted + 4 - monotonic()))[0],
                "Conexiune suplimentară, date noi sau închidere prematură.")
        reset.sent.pending.held(listener, client, started + 11)
        if kill:
            stage = "HOME și oprire proces în timpul retrimiterii"
            reset.sent.pending.interrupt_process(listener, client, started + 11, process, task, instance)
    closed = monotonic()
    require(closed < started + 11, "Întreruperea nu se poate distinge de timeout.")
    qa.quiet(listener)
    # Procesul oprit nu primește eroarea. Trimiterea precedă acceptarea conexiunii.
    return (started, accepted) if kill else (closed, closed)


def retry(listener, instance, form, pause_start, route, previous=None, *, receipt=False):
    global stage
    earliest, latest = pause_start
    stage = f"{route} — trimitere în pauza incertă"
    send = actions.button(form, actions.RESEND_LINK if receipt else actions.RESET_SEND)
    tapped = monotonic()
    require(tapped - earliest < 58, "Fereastra de 60 s nu mai poate fi verificată.")
    rotation.tap(send)
    released = monotonic()
    qa.quiet(listener)
    close, dialog = qa.intents.wait_for(local, "Button", "Am înțeles")
    texts = [n.get("text") for n in dialog if n.get("class") == "android.widget.TextView" and n.get("text")]
    pattern = RESEND_WAIT if receipt else WAIT
    match = pattern.fullmatch(texts[0]) if len(texts) == 1 else None
    require(match and not rotation.fields(dialog) and actions.active_entry() == instance,
            "Lipsește dialogul exact pentru retrimiterea cu rezultat incert.")
    seconds = int(match[1])
    # Includem durata apăsării, propagarea evenimentelor și rotunjirea în sus.
    event = "închidere" if earliest == latest else "trimitere"
    require(59 - (released - earliest) <= seconds <= 62 - (tapped - latest),
            f"Contorul nu corespunde celor 60 s de la {event}.")
    require(previous is None or seconds < previous, "Contorul nu a scăzut la revenirea în M032.")
    qa.quiet(listener)
    rotation.tap(close)
    if receipt:
        nodes = actions.reset_sent(ADDRESS, instance)
    else:
        nodes = actions.reset_form(ADDRESS)
        require(actions.active_entry(editor_id=321) == instance, "Dialogul nu a păstrat M032.")
    qa.quiet(listener)
    print(f"PASS {route} — la {tapped - earliest:.1f} s de la {event}, {seconds} s rămase, fără alt POST.",
          flush=True)
    return nodes, seconds


def exercise(listener, kill=False):
    global stage
    stage = "M018 → M032"
    nodes, _ = magic.entry.open_login()
    origin, instance, form = actions.open_reset(listener, actions.button(nodes, actions.RESET_OPEN), "")
    field, = rotation.fields(form)
    local.type_at(*qa.intents.center(field), ADDRESS)
    send = actions.button(actions.reset_form(ADDRESS), actions.RESET_SEND)
    process, task = storage.pid(), storage.task()
    require(process.isdigit() and actions.active_entry(editor_id=321) == instance, "M032 instabil.")

    stage = "destinatar absent și primul POST 202"
    reset.absent()
    qa.quiet(listener)
    rotation.tap(send)
    actions.exchange(listener, "POST", ROUTE, 202, {"email": ADDRESS})
    accepted = monotonic()
    actions.reset_sent(ADDRESS, instance)
    stage = "M033 — expirarea pauzei inițiale"
    print("M033 — 202 real, aștept expirarea celor 60 s fără cereri automate.", flush=True)
    require(not select.select([listener], [], [], max(0, accepted + 61.5 - monotonic()))[0],
            "Cerere automată înainte de retrimitere.")
    reset.absent()
    nodes = actions.reset_sent(ADDRESS, instance)
    pause_start = interrupt(listener, actions.button(nodes, actions.RESEND_LINK), instance, process, task, kill)

    if kill:
        stage = "relansare în taskul inițial"
        require(not storage.pid() and storage.task() == task, "Repornire automată sau task pierdut.")
        qa.no_saved_session()
        require(b"Status: ok" in local.shell("am", "start", "-W", *reset.roles.LAUNCH), "Relansare eșuată.")
        qa.quiet(listener)
        stage = "dialog de întrerupere și restaurare M033"
        actions.dismiss(reset.sent.pending.INTERRUPTED)
        current, instance = storage.pid(), actions.active_entry()
        require(current.isdigit() and current != process and storage.task() == task,
                "Procesul nou în taskul inițial nu a fost confirmat.")
        process = current
    else:
        stage = "dialog UNCERTAIN și reactivare M033"
        actions.dismiss(magic.entry.errors.UNCERTAIN)
    nodes = actions.reset_sent(ADDRESS, instance)
    remaining = None
    if kill:
        qa.quiet(listener)
        nodes, remaining = retry(listener, instance, nodes, pause_start, "M033 restaurat", receipt=True)
    stage = "Înapoi din sistem spre M032 cu adresa păstrată"
    form = actions.back_from_reset_sent(listener, nodes, ADDRESS, instance, system=True)
    form, seconds = retry(listener, instance, form, pause_start, "M033 → M032", remaining)
    if not kill:
        stage = "Înapoi la conectare"
        actions.return_from_reset(listener, origin, instance, form, ADDRESS, remember=True, confirmed=False)
        stage = "redeschidere M032 din M018 cu aceeași adresă"
        trigger = actions.button(rotation.snapshot(), actions.RESET_OPEN)
        parent, reopened, form = actions.open_reset(listener, trigger, ADDRESS)
        require(parent == origin and reopened != instance, "M032 nu s-a redeschis din instanța inițială M018.")
        form, _ = retry(listener, reopened, form, pause_start, "M018 → M032 redeschis", seconds)
        stage = "revenire finală în M018"
        actions.return_from_reset(listener, origin, reopened, form, ADDRESS, remember=True, confirmed=False)
    require(storage.pid() == process and storage.task() == task, "Proces sau task schimbat.")
    qa.no_saved_session()
    qa.quiet(listener)


def run(kill=False):
    global stage
    require(not os.getenv("ADB_TRACE") and local.PKG == magic.ui.PKG == "ro.sarbato.mobile.localqa"
            and local.SERIAL == magic.ui.SERIAL == "emulator-5580"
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
                exercise(listener, kill)
            finally:
                reset.login.stop_localqa()
            qa.quiet(listener)
        reset.absent()
        qa.no_saved_session()
    magic.privacy.offline()
    if kill:
        print("PASS M033 — un POST 202, proces oprit în timpul retrimiterii, dialog de întrerupere, "
              "M033 activ în același task, pauză de la trimitere păstrată în M032, fără alt POST, livrare sau sesiune.")
    else:
        print("PASS M033 — un POST 202, retrimitere întreruptă fără succes prematur, dialog incert, "
              "aceeași pauză după redeschiderea M032 din M018, fără alt POST, livrare sau sesiune.")


if __name__ == "__main__":
    if sys.argv[1:] not in ([], ["--kill"]):
        sys.exit("Utilizare — python3 -B mobile/qa/android-reset-resend-offline.py [--kill]")
    signal.signal(signal.SIGTERM, signal.default_int_handler)
    try:
        run(kill=sys.argv[1:] == ["--kill"])
    except (Exception, KeyboardInterrupt, SystemExit) as error:
        sys.exit(f"FAIL M033 — {stage} ({type(error).__name__})")
