#!/usr/bin/env python3
"""M032 localQa — Enter fizic și cursor restaurat, fără capturi sau trafic extern."""
from importlib.util import module_from_spec, spec_from_file_location
import os
from pathlib import Path
import signal
import socket
import sys

sys.dont_write_bytecode = True
spec = spec_from_file_location("recovery", Path(__file__).with_name("android-magic-recreate.py"))
recovery = module_from_spec(spec)
spec.loader.exec_module(recovery)
magic, storage, actions = recovery.magic, recovery.storage, recovery.pending.actions
ui, ime, roles, qa, require = recovery.ui, recovery.ime, recovery.roles, recovery.qa, recovery.require
INVALID, ADDRESS = recovery.INVALID, recovery.ADDRESS
# Instanță privată a android-magic-errors.py. interrupt verifică și adresa după inserție.
transport = recovery.errors
transport.PAGE, transport.ROUTE, transport.ADDRESS = "M032", actions.RESET_ROUTE.encode(), "b" + ADDRESS
stage = "precondiții"


def editor(instance, address, *, invalid=False):
    # Verificare pasivă, fără Back sau retap chiar dacă bara IME este activă.
    nodes = magic.entry.errors.full_form(after_png=True)
    field = magic.login.control(nodes, "EditText", magic.EMAIL)
    require(actions.active_entry(editor_id=321) == instance and qa.rotation.fields(nodes) == [field]
            and field["focused"] == "true" and field["password"] == "false" and field["text"] == address,
            "Instanța, focusul sau textul din Email 321 nu corespunde.")
    messages = [n for n in nodes if n["class"] == "android.widget.TextView"
                and n["text"] == transport.INVALID]
    require(len(messages) == int(invalid), "Eroarea inline lipsește, este duplicată sau a rămas la editare.")
    if invalid:
        send = magic.login.control(nodes, "Button", actions.RESET_SEND)
        viewport = ui.bounds(ui.find(nodes, "ScrollView"))
        require(all(roles.inside(n, viewport) for n in (field, messages[0], send))
                and ui.bounds(field)[3] < ui.bounds(messages[0])[1]
                and ui.bounds(messages[0])[3] < ui.bounds(send)[1],
                "Eroarea inline este tăiată sau suprapusă.")


def exercise(listener):
    global stage
    stage = "M002 → M018 → M032"
    nodes, _ = magic.entry.open_login()
    _, instance, form = actions.open_reset(listener, actions.button(nodes, actions.RESET_OPEN), "")
    field, = qa.rotation.fields(form)
    require(field.get("focused") == "false", "Focus automat la deschidere.")
    qa.rotation.tap(field)
    editor(instance, "")
    stage = "Email incomplet și Enter fizic"
    ime.shell("input", "keyboard", "text", INVALID)
    editor(instance, INVALID)
    roles.key("ENTER")
    editor(instance, INVALID, invalid=True)
    qa.quiet(listener)

    stage = "corectare în același editor"
    ime.shell("input", "keyboard", "text", ADDRESS[len(INVALID):])
    editor(instance, ADDRESS)
    roles.key("MOVE_HOME")
    stage = "recreare cu cursor la început"
    instance = recovery.recreate(listener, "yes", instance, storage.pid(), storage.task())
    editor(instance, ADDRESS)
    stage = "inserție fără retap"
    roles.key("B")
    editor(instance, transport.ADDRESS)
    qa.quiet(listener)

    stage = "Enter fizic și POST local unic"
    roles.key("ENTER")
    transport.interrupt(listener)
    stage = "dialog de rezultat incert"
    actions.dismiss(transport.UNCERTAIN)
    actions.reset_form(transport.ADDRESS)
    require(actions.active_entry(editor_id=321) == instance, "Dialogul a înlocuit instanța M032.")
    qa.quiet(listener)


def run():
    require(not os.getenv("ADB_TRACE") and ui.PKG == ime.PKG == qa.local.PKG == "ro.sarbato.mobile.localqa"
            and ui.SERIAL == ime.SERIAL == qa.local.SERIAL == "emulator-5580"
            and INVALID == "ana@" and ADDRESS == "ana@example.com", "Configurare localQa incorectă.")
    magic.privacy.preflight()
    base = magic.login.draft.BASE
    require(ui.display() == base and not magic.access.bound() and magic.access.get("secure", ime.SETTING) == "0",
            "Profil incorect sau tastatură fizică indisponibilă.")
    qa.no_saved_session()
    with socket.create_server(("127.0.0.1", 0), backlog=4) as listener, \
            qa.rotation.reverse(listener.getsockname()[1]):
        try:
            exercise(listener)
        finally:
            try:
                ime.shell("am", "force-stop", ui.PKG)
            finally:
                ime.shell("cmd", "uimode", "night", base[3])
        qa.quiet(listener)
    magic.privacy.offline()
    qa.no_saved_session()
    require(ui.display() == base and magic.access.get("secure", ime.SETTING) == "0",
            "Profilul inițial nu a fost restaurat.")
    print("PASS M032 — Enter fizic, eroare inline unică, focus și cursor restaurate, "
          "un POST întrerupt local și dialog de rezultat incert.")


if __name__ == "__main__":
    if len(sys.argv) != 1:
        sys.exit("Utilizare — python3 -B mobile/qa/android-reset-editor.py")
    signal.signal(signal.SIGTERM, signal.default_int_handler)
    try:
        run()
    except (RuntimeError, magic.privacy.Failure, qa.rotation.Failure, qa.intents.Failure,
            qa.local.VerificationError) as error:
        sys.exit(f"FAIL M032 — {stage} — {error}")
    except (Exception, KeyboardInterrupt) as error:
        sys.exit(f"FAIL M032 — {stage} — {type(error).__name__}")
