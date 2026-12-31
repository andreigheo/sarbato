#!/usr/bin/env python3
"""M032 localQa — un POST oprit înainte de server pentru fiecare tip de întrerupere."""
from importlib.util import module_from_spec, spec_from_file_location
import os
from pathlib import Path
import re
import secrets
import signal
import socket
import sys
from time import monotonic, sleep
from types import SimpleNamespace

sys.dont_write_bytecode = True
spec = spec_from_file_location("pending", Path(__file__).with_name("android-magic-pending.py"))
pending = module_from_spec(spec)
spec.loader.exec_module(pending)
actions = pending.actions  # android-confirmed-actions.py
storage, magic, qa = pending.storage, pending.magic, pending.qa
ui, ime, roles, require = pending.ui, pending.ime, pending.roles, pending.require
WAIT = re.compile(r"Nu am putut confirma rezultatul\. Verifică mesajele sau încearcă din nou peste "
                  r"([1-9]|[1-5][0-9]|60) s\.")
stage = "precondiții"


def prepare(listener, address):
    nodes, _ = magic.entry.open_login()
    _, instance, form = actions.open_reset(listener, actions.button(nodes, actions.RESET_OPEN), "")
    # Adresa nu există în Intent. După oprirea procesului trebuie restaurată din M032.
    field, = qa.rotation.fields(form)
    qa.local.type_at(*qa.intents.center(field), address)
    form = actions.reset_form(address)
    ime.ime(False)
    process, task = storage.pid(), storage.task()
    require(process.isdigit() and actions.active_entry(editor_id=321) == instance,
            "Proces sau instanță M032 instabilă.")
    actions.quiet(listener)
    return actions.button(form, actions.RESET_SEND), process, task, instance


def waiting(address):
    nodes = qa.rotation.snapshot()  # Include și controalele dezactivate.
    fields = qa.rotation.fields(nodes)
    require(len(fields) == 1 and fields[0].get("content-desc") == "Email"
            and fields[0].get("text") == address and fields[0].get("password") == "false"
            and fields[0].get("enabled") == "false", "Editor activ sau modificat.")
    buttons = [n for n in nodes if n.get("class") == "android.widget.Button"]
    require(len(buttons) == 2 and {n.get("text") for n in buttons} == {"Se trimite…", actions.RESET_BACK}
            and all(n.get("enabled") == "false" for n in buttons), "Acțiuni M032 incorecte.")
    for label in (actions.RESET_OPEN, actions.RESET_HINT):
        require(sum(n.get("text") == label for n in nodes) == 1, "Conținut M032 incomplet.")


def recreate(instance, deadline):
    ime.ime(False)
    roles.key("BACK")
    require(actions.active_entry(editor_id=321) == instance, "Înapoi a închis M032.")
    ime.shell("cmd", "uimode", "night", "yes")
    while monotonic() < deadline:
        sleep(.15)
        try:
            current = actions.active_entry(editor_id=321)
        except actions.rotation.Failure:
            continue
        if current != instance and magic.access.night() == "yes":
            return current
    raise TimeoutError("Recrearea M032 nu s-a confirmat.")


def retry_during_pause(listener, form, address, instance, pause_start):
    earliest, latest = pause_start
    send = actions.button(form, actions.RESET_SEND)
    tapped = monotonic()
    require(tapped - earliest < 58, "Pauza nu mai poate fi verificată în timp util.")
    qa.rotation.tap(send)
    released = monotonic()
    actions.quiet(listener)
    close, dialog = qa.intents.wait_for(qa.local, "Button", "Am înțeles")
    matches = [match for n in dialog if n.get("class") == "android.widget.TextView"
               and (match := WAIT.fullmatch(n.get("text", "")))]
    require(len(matches) == 1 and not qa.rotation.fields(dialog) and actions.active_entry() == instance,
            "Dialogul de retrimitere incertă lipsește sau este incorect.")
    seconds = int(matches[0][1])
    # Android rotunjește în sus. Tolerăm încă o secundă pentru livrarea evenimentelor.
    require(59 - (released - earliest) <= seconds <= 62 - (tapped - latest),
            "Pauza de 60 s nu corespunde momentului de început așteptat.")
    actions.quiet(listener)
    qa.rotation.tap(close)
    actions.reset_form(address)
    require(actions.active_entry(editor_id=321) == instance, "Dialogul a înlocuit M032.")
    qa.no_saved_session()
    actions.quiet(listener)
    return seconds


def exercise(listener, kill):
    global stage
    stage = "M018 → M032"
    address = "a" + secrets.token_hex(3) + "@qa.test"
    send, process, task, instance = prepare(listener, address)
    stage = "POST local"
    listener.settimeout(8)
    started = monotonic()
    deadline = started + 11  # SarbatoApi are termen de citire de 12 s.
    qa.rotation.tap(send)
    client, _ = listener.accept()
    with client:
        client.settimeout(min(2, max(.01, deadline - monotonic())))
        # Citim exclusiv în memorie, fără conexiune upstream și fără răspuns HTTP.
        header, payload = qa.forward_json(client, SimpleNamespace(sendall=lambda _: None))
        received = monotonic()
        require(header.startswith(f"POST /api/v1/auth/{actions.RESET_ROUTE} HTTP/".encode())
                and not re.search(rb"(?im)^(cookie|authorization):", header)
                and payload == {"email": address}, "Contract POST M032 incorect.")
        stage = "Se trimite…"
        waiting(address)
        require(actions.active_entry(editor_id=321) == instance, "Instanța M032 s-a schimbat.")
        pending.held(listener, client, deadline)
        if kill:
            stage = "HOME și oprire proces"
            pending.interrupt_process(listener, client, deadline, process, task, instance)
        else:
            stage = "Înapoi și recreare prin temă"
            instance = recreate(instance, deadline)
            waiting(address)
            require(storage.pid() == process and storage.task() == task
                    and actions.active_entry(editor_id=321) == instance, "Recreare instabilă.")
            pending.held(listener, client, deadline)
    closed = monotonic()
    require(closed < deadline, "Întreruperea nu se poate distinge de timeout.")
    # Procesul oprit nu primește eroarea. Trimiterea se situează între tap și POST.
    # Procesul rămas activ află de eșec abia la închiderea socketului local.
    pause_start = (started, received) if kill else (closed, closed)
    actions.quiet(listener)
    if kill:
        stage = "relansare în taskul inițial"
        require("Status: ok" in ime.shell("am", "start", "-W", *roles.LAUNCH), "Relansare eșuată.")
    stage = "dialog după pierderea procesului" if kill else "dialog UNCERTAIN"
    actions.dismiss(pending.INTERRUPTED if kill else magic.entry.errors.UNCERTAIN)
    stage = "restaurare M032 fără retrimitere"
    form = actions.reset_form(address)
    current, active = storage.pid(), actions.active_entry(editor_id=321)
    require(storage.task() == task and current.isdigit()
            and (current != process if kill else current == process and active == instance),
            "Proces, task sau instanță incorectă la revenire.")
    qa.no_saved_session()
    actions.quiet(listener)
    stage = "reîncercare după oprirea procesului" if kill else "reîncercare după pierderea răspunsului"
    seconds = retry_during_pause(listener, form, address, active, pause_start)
    require(storage.pid() == current and storage.task() == task, "Proces sau task schimbat la reîncercare.")
    return seconds


def run():
    require(not os.getenv("ADB_TRACE") and ui.PKG == ime.PKG == qa.local.PKG == "ro.sarbato.mobile.localqa"
            and ui.SERIAL == ime.SERIAL == qa.local.SERIAL == "emulator-5580", "Țintă localQa incorectă.")
    magic.privacy.preflight()
    require(ui.display() == magic.login.draft.BASE and not magic.access.bound(), "Profil inițial incorect.")
    for kill in (False, True):
        qa.no_saved_session()
        with socket.create_server(("127.0.0.1", 0), backlog=4) as listener, \
                qa.rotation.reverse(listener.getsockname()[1]):
            try:
                seconds = exercise(listener, kill)
            finally:
                try:
                    ime.shell("am", "force-stop", ui.PKG)
                finally:
                    if not kill:
                        ime.shell("cmd", "uimode", "night", "no")
            actions.quiet(listener)
        magic.privacy.offline()
        qa.no_saved_session()
        require(ui.display() == magic.login.draft.BASE, "Profil inițial nerestaurat.")
        case = "HOME și proces nou, pauză de la trimitere" if kill else "Înapoi și recreare, pauză de la eroare"
        print(f"PASS M032 — {case}, un POST local, controale blocate, dialog incert, "
              f"aceeași adresă, pauză rămasă {seconds} s, fără al doilea POST sau sesiune.", flush=True)


if __name__ == "__main__":
    if len(sys.argv) != 1:
        sys.exit("Utilizare — python3 mobile/qa/android-reset-interrupted.py")
    signal.signal(signal.SIGTERM, signal.default_int_handler)
    try:
        run()
    except (Exception, KeyboardInterrupt) as error:
        sys.exit(f"FAIL M032 — {stage} — {type(error).__name__}")
