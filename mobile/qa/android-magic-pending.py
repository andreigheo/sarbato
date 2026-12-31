#!/usr/bin/env python3
"""M029 localQa — câte un POST oprit local la recreare și la pierderea procesului."""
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

sys.dont_write_bytecode = True
spec = spec_from_file_location("magic", Path(__file__).with_name("android-magic.py"))
magic = module_from_spec(spec)
spec.loader.exec_module(magic)
storage = magic.entry.errors.load("confirmed-persistence")
actions = storage.actions  # android-confirmed-actions.py
ui, ime, roles, qa, require = magic.ui, magic.ime, magic.roles, magic.qa, magic.require
PENDING = "Se verifică…"
INTERRUPTED = "Nu am putut confirma rezultatul. Verifică mesajele înainte de a încerca din nou."
stage = "precondiții"


def prepare(listener, address):
    nodes, _ = magic.entry.open_login()
    _, form = actions.open_magic(listener, magic.login.control(nodes, "Button", magic.login.MAGIC), "")
    # Introducem adresa abia pe M029. Intentul inițial nu o poate furniza la restaurare.
    field, = qa.rotation.fields(form)
    qa.local.type_at(*qa.intents.center(field), address)
    _, items, _ = magic.frame(address)
    require(items.keys() == magic.EXPECTED, "Formular M029 incomplet înainte de trimitere.")
    ime.ime(False)
    process, task, instance = storage.pid(), storage.task(), actions.active_entry()
    require(process.isdigit(), "Proces localQa ambiguu.")
    actions.quiet(listener)
    return items[magic.SEND], process, task, instance


def pending(address):
    # Include controalele dezactivate. Nu folosim snapshot-ul IME care le filtrează.
    nodes = qa.rotation.snapshot()
    fields = qa.rotation.fields(nodes)
    require(len(fields) == 1 and fields[0].get("content-desc") == magic.EMAIL
            and fields[0].get("text") == address and fields[0].get("password") == "false"
            and fields[0].get("enabled") == "false", "Email modificat sau activ în timpul cererii.")
    buttons = [n for n in nodes if n.get("class") == "android.widget.Button"]
    require(len(buttons) == 2 and {n.get("text") for n in buttons} == {PENDING, magic.USE}
            and all(n.get("enabled") == "false" for n in buttons),
            "Starea «Se verifică…» sau blocarea acțiunilor M029 lipsește.")


def held(listener, client, deadline):
    require(monotonic() < deadline, "Fereastra de 11 s pentru POST a expirat.")
    require(not select.select([listener, client], [], [], 0)[0],
            "Conexiune suplimentară, date noi sau socket închis prematur.")


def recreate(listener, client, deadline, address, process, task, instance):
    ime.ime(False)
    roles.key("BACK")
    require(actions.active_entry() == instance, "Înapoi a închis sau a schimbat M029.")
    held(listener, client, deadline)
    ime.shell("cmd", "uimode", "night", "yes")
    while monotonic() < deadline:
        sleep(.15)
        try:
            current = actions.active_entry()
        except qa.rotation.Failure:
            continue
        if current != instance and magic.access.night() == "yes":
            require(storage.pid() == process and storage.task() == task, "Proces sau task schimbat la recreare.")
            pending(address)
            require(actions.active_entry() == current, "M029 instabil după recreare.")
            held(listener, client, deadline)
            return current
    raise RuntimeError("Recrearea nu s-a confirmat înainte de timeout.")


def interrupt_process(listener, client, deadline, process, task, instance):
    roles.key("HOME")
    # M018 și M029 sunt ambele EntryActivity. Verificăm exact instanța care a trimis POST.
    marker = b"Local Activity " + instance + b" State:"
    while monotonic() < deadline:
        blocks = re.split(rb"(?m)^[ \t]*ACTIVITY[ \t]+", roles.shell("dumpsys", "activity", roles.ENTRY))[1:]
        if any(marker in block and b"mStopped=true" in block and b"mResumed=false" in block
               for block in blocks) and not any(b"mResumed=true" in block for block in blocks):
            break
        sleep(.15)
    else:
        raise RuntimeError("M029 nu s-a oprit în fundal. Procesul nu a fost întrerupt.")
    require(storage.pid() == process and storage.task() == task, "Țintă schimbată înainte de întrerupere.")
    held(listener, client, deadline)
    ime.shell("am", "kill", "--user", "current", ui.PKG)
    while storage.pid():
        require(monotonic() < deadline, "Android a păstrat procesul până la termen.")
        sleep(.15)
    require(monotonic() < deadline, "Procesul nu a dispărut înainte de timeout.")


def exercise(listener, kill):
    global stage
    stage = "deschidere M029"
    address = "a" + secrets.token_hex(3) + "@qa.test"
    send, process, task, instance = prepare(listener, address)
    stage = "POST local"
    # SarbatoApi — conectare 8 s, citire 12 s. Cronometrăm dinainte de apăsare.
    listener.settimeout(8)
    deadline = monotonic() + 11
    qa.rotation.tap(send)
    client, _ = listener.accept()
    with client:
        client.settimeout(min(2, max(.01, deadline - monotonic())))
        # Destinația consumă octeții numai în memorie. Niciun upstream sau răspuns HTTP.
        header, payload = qa.forward_json(client, SimpleNamespace(sendall=lambda _: None))
        require(header.startswith(b"POST /api/v1/auth/magic-link-requests HTTP/")
                and not re.search(rb"(?im)^(cookie|authorization):", header)
                and payload == {"email": address}, "Contract POST M029 incorect.")
        stage = "controale în așteptare"
        pending(address)
        held(listener, client, deadline)
        if kill:
            stage = "HOME și oprire proces"
            interrupt_process(listener, client, deadline, process, task, instance)
        else:
            stage = "Înapoi și recreare"
            instance = recreate(listener, client, deadline, address, process, task, instance)
    require(monotonic() < deadline, "Închidere prea târzie pentru a distinge întreruperea de timeout.")
    actions.quiet(listener)
    if kill:
        stage = "relansare în taskul inițial"
        require("Status: ok" in ime.shell("am", "start", "-W", *roles.LAUNCH), "Relansare eșuată.")
    stage = "dialog incert și revenire"
    actions.dismiss(INTERRUPTED if kill else magic.entry.errors.UNCERTAIN)
    form = actions.magic_form(address)
    require(actions.button(form, magic.SEND).get("enabled") == "true", "Trimiterea nu s-a reactivat.")
    current = storage.pid()
    require(storage.task() == task and current.isdigit() and
            (current != process if kill else current == process and actions.active_entry() == instance),
            "Procesul, taskul sau instanța M029 nu corespunde revenirii.")
    qa.no_saved_session()
    actions.quiet(listener)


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
                exercise(listener, kill)
            finally:
                try:
                    ime.shell("am", "force-stop", ui.PKG)
                finally:
                    if not kill:
                        ime.shell("cmd", "uimode", "night", "no")
            actions.quiet(listener)
        magic.privacy.offline()
        qa.no_saved_session()
        require(ui.display() == magic.login.draft.BASE, "Profilul inițial nu a fost restaurat.")
        case = "HOME și proces nou" if kill else "Înapoi și recreare prin temă"
        print(f"PASS M029 — {case}, un POST local, controale blocate, dialog incert, "
              "adresă păstrată, fără repetare sau sesiune.", flush=True)


if __name__ == "__main__":
    if len(sys.argv) != 1:
        sys.exit("Utilizare — python3 mobile/qa/android-magic-pending.py")
    signal.signal(signal.SIGTERM, signal.default_int_handler)
    try:
        run()
    except (RuntimeError, magic.privacy.Failure, qa.rotation.Failure, qa.intents.Failure,
            qa.local.VerificationError) as error:
        sys.exit(f"FAIL M029 — {stage} — {error}")
    except (Exception, KeyboardInterrupt) as error:
        sys.exit(f"FAIL M029 — {stage} — {type(error).__name__}")
