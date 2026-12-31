#!/usr/bin/env python3
"""M029 localQa — recreare cu eroare inline, apoi cu dialogul de rezultat incert."""
from importlib.util import module_from_spec, spec_from_file_location
import os
from pathlib import Path
import re
import signal
import socket
import sys
from time import monotonic, sleep

sys.dont_write_bytecode = True
spec = spec_from_file_location("pending", Path(__file__).with_name("android-magic-pending.py"))
pending = module_from_spec(spec)
spec.loader.exec_module(pending)
magic, storage = pending.magic, pending.storage
errors = magic.entry.errors.load("magic-errors")
ui, ime, roles, qa, require = magic.ui, magic.ime, magic.roles, magic.qa, magic.require
INVALID, ADDRESS = magic.entry.errors.INVALID, errors.ADDRESS
stage = "precondiții"


def recreate(listener, night, previous, process, task):
    qa.quiet(listener)
    require(magic.active_entry() == previous and magic.access.night() != night,
            "Instanță sau temă inițială incorectă.")
    ime.shell("cmd", "uimode", "night", night)
    deadline = monotonic() + 8
    while monotonic() < deadline:
        sleep(.2)
        try:
            current = magic.active_entry()
        except qa.rotation.Failure:
            continue
        if current != previous and magic.access.night() == night:
            require(storage.pid() == process and storage.task() == task,
                    "Procesul sau taskul s-a schimbat la recreare.")
            qa.quiet(listener)
            return current
    raise RuntimeError("Schimbarea temei nu a recreat activitatea M029.")


def inline(instance, *, first=False):
    nodes = ui.snapshot()
    field = magic.login.control(nodes, "EditText", magic.EMAIL)
    send = magic.login.control(nodes, "Button", magic.SEND)
    messages = [n for n in nodes if n["class"] == "android.widget.TextView" and n["text"] == errors.INVALID]
    require(magic.active_entry() == instance and qa.rotation.fields(nodes) == [field]
            and field["text"] == INVALID and field["password"] == "false"
            and (not first or field["focused"] == "true"), "Adresă, editor sau focus inițial incorect.")
    viewport = ui.bounds(ui.find(nodes, "ScrollView"))
    require(viewport[3] == magic.entry.keyboard.FULL and len(messages) == 1
            and all(roles.inside(n, viewport) for n in (field, messages[0], send))
            and ui.bounds(field)[3] < ui.bounds(messages[0])[1]
            and ui.bounds(messages[0])[3] < ui.bounds(send)[1],
            "Mesajul inline lipsește, este duplicat, tăiat sau suprapus.")
    return field


def dialog(listener, instance):
    message, nodes = qa.intents.wait_for(qa.local, "TextView", errors.UNCERTAIN)
    require(message.get("text") == errors.UNCERTAIN and not qa.rotation.fields(nodes)
            and magic.active_entry() == instance, "Dialogul de rezultat incert nu corespunde instanței M029.")
    dismiss = pending.actions.button(nodes, "Am înțeles")
    require(dismiss.get("enabled") == dismiss.get("clickable") == "true", "Dialogul nu poate fi închis.")
    qa.quiet(listener)
    return dismiss


def home(listener, instance, process, task):
    roles.key("HOME")
    marker = b"Local Activity " + instance + b" State:"
    for _ in range(20):
        dump = roles.shell("dumpsys", "activity", roles.ENTRY)
        blocks = re.split(rb"(?m)^[ \t]*ACTIVITY[ \t]+", dump)[1:]
        if b"mResumed=true" not in dump and any(marker in block and b"mStopped=true" in block
                                                and b"mResumed=false" in block for block in blocks):
            break
        sleep(.15)
    else:
        raise RuntimeError("HOME nu a oprit în fundal instanța M029 verificată.")
    qa.quiet(listener)
    require("Status: ok" in ime.shell("am", "start", "-W", *roles.LAUNCH), "Relansare eșuată.")
    sleep(.7)
    errors.ready(instance, ADDRESS)
    require(storage.pid() == process and storage.task() == task, "HOME a schimbat procesul sau taskul.")
    qa.quiet(listener)


def exercise(listener):
    global stage
    stage = "M002 → M018 → M029 și validare prin buton"
    # M029 primește un Intent fără adresă. Valoarea incompletă este introdusă aici.
    send, process, task, instance = pending.prepare(listener, INVALID)
    ime.ime(False)
    roles.click(send)
    inline(instance, first=True)
    stage = "recreare cu eroare inline"
    instance = recreate(listener, "yes", instance, process, task)
    field = inline(instance)
    qa.quiet(listener)
    stage = "prima editare și corectare"
    roles.click(field)
    ime.shell("input", "keyevent", "KEYCODE_MOVE_END", "KEYCODE_E")
    # Adresa este încă invalidă. frame refuză orice mesaj de eroare rămas în arbore.
    _, items, _ = magic.frame(INVALID + "e")
    require(magic.active_entry() == instance and magic.EMAIL in items
            and items[magic.EMAIL]["focused"] == "true", "Editarea nu a păstrat focusul pe Email.")
    roles.click(items[magic.EMAIL], ADDRESS[len(INVALID) + 1:])
    items = errors.ready(instance, ADDRESS)
    qa.quiet(listener)
    print("PASS M029 — adresa și eroarea au supraviețuit recreării, eroarea a dispărut "
          "la prima editare, zero conexiuni.", flush=True)

    stage = "POST întrerupt fără răspuns"
    roles.click(items[magic.SEND])
    errors.interrupt(listener)
    dialog(listener, instance)
    stage = "recreare cu dialog deschis"
    instance = recreate(listener, "no", instance, process, task)
    dismiss = dialog(listener, instance)
    stage = "închidere dialog"
    qa.rotation.tap(dismiss)
    qa.intents.wait_for(qa.local, "Button", magic.USE)
    errors.ready(instance, ADDRESS)
    qa.quiet(listener)
    stage = "HOME și revenire fără dialog"
    home(listener, instance, process, task)
    qa.no_saved_session()


def run():
    require(not os.getenv("ADB_TRACE") and ui.PKG == ime.PKG == qa.local.PKG == "ro.sarbato.mobile.localqa"
            and ui.SERIAL == ime.SERIAL == qa.local.SERIAL == "emulator-5580"
            and INVALID == "ana@" and ADDRESS == "ana@example.com", "Configurare localQa incorectă.")
    magic.privacy.preflight()
    require(ui.display() == magic.login.draft.BASE and not magic.access.bound(), "Profil inițial incorect.")
    qa.no_saved_session()
    with socket.create_server(("127.0.0.1", 0), backlog=4) as listener, \
            qa.rotation.reverse(listener.getsockname()[1]):
        try:
            exercise(listener)
        finally:
            try:
                ime.shell("am", "force-stop", ui.PKG)
            finally:
                ime.shell("cmd", "uimode", "night", magic.login.draft.BASE[3])
        qa.quiet(listener)
    magic.privacy.offline()
    qa.no_saved_session()
    require(ui.display() == magic.login.draft.BASE, "Profilul inițial nu a fost restaurat.")
    print("PASS M029 — un POST întrerupt local, dialog păstrat la recreare, "
          "închidere și revenire după HOME fără dialog, retrimitere sau sesiune.")


if __name__ == "__main__":
    if len(sys.argv) != 1:
        sys.exit("Utilizare — python3 -B mobile/qa/android-magic-recreate.py")
    signal.signal(signal.SIGTERM, signal.default_int_handler)
    try:
        run()
    except (RuntimeError, magic.privacy.Failure, qa.rotation.Failure, qa.intents.Failure,
            qa.local.VerificationError) as error:
        sys.exit(f"FAIL M029 — {stage} — {error}")
    except (Exception, KeyboardInterrupt) as error:
        sys.exit(f"FAIL M029 — {stage} — {type(error).__name__}")
