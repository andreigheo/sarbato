#!/usr/bin/env python3
"""M038 localQa — un singur refuz NestJS real, fără creare de cont."""
from importlib.util import module_from_spec, spec_from_file_location
from pathlib import Path
import secrets
import signal
import struct
import subprocess
import sys
from time import monotonic, sleep
import traceback
from types import SimpleNamespace

sys.dont_write_bytecode = True
from android_changed_actions import _isolated

spec = spec_from_file_location("reset", Path(__file__).with_name("android-password-reset-api.py"))
reset = module_from_spec(spec)
spec.loader.exec_module(reset)
local, rotation, require, qa = reset.local, reset.rotation, reset.require, reset.qa
actions, roles = reset.actions, reset.login.roles
ADDRESS = "ana@example.com"
ERROR = "Emailul sau parola nu sunt corecte."
MASKS = {glyph * 11 for glyph in "•●*"}
TEXTS = (actions.TITLE, ERROR, "Email", "Parolă", "sau")
BUTTONS = (actions.RESET_OPEN, actions.LOGIN, actions.MAGIC_OPEN)
ICONS = ("Înapoi", "Arată parola")
PROFILES = ("ime", "accessibility", "layout")
MODES = ("reference", *PROFILES, "profiles", "actions", "offline")
BUSY = "Se verifică…"
UNCERTAIN = "Nu am putut confirma rezultatul. Verifică internetul și încearcă din nou."
stage = "precondiții"


def foreground(component):
    dump = local.shell("dumpsys", "window")
    require(any(b"mCurrentFocus=Window{" in line and component.encode() in line
                for line in dump.splitlines()), "Fereastră activă neașteptată.")


def open_invalid(listener):
    global stage
    stage = "M002 → M018"
    _isolated(reset, listener)
    require(b"Status: ok" in local.shell("am", "start", "-S", "-W", *roles.LAUNCH),
            "Pornirea localQa a eșuat.")
    rotation.tap(reset.login.welcome())
    nodes, field, _ = actions.form(address="")
    original = actions.active_entry(editor_id=202)
    require(not field.get("text") and actions.button(nodes, reset.login.SIGNUP).get("enabled") == "true",
            "M018 inițial incorect.")
    qa.no_saved_session()
    local.type_at(*reset.intents.center(rotation.fields(nodes)[0]), ADDRESS)
    _, field, _ = actions.form(address=ADDRESS)
    rotation.tap(field)
    sleep(.4)
    if b"mInputShown=true" in local.shell("dumpsys", "input_method"):
        roles.key("BACK")
    _, field, _ = actions.form(address=ADDRESS)
    foreground(roles.ENTRY)
    require(field.get("focused") == "true" and not field.get("text") and actions.active_entry() == original,
            "Editorul protejat nu are focus în M018.")

    stage = "introducere sintetică și mască"
    password = "Qa7" + secrets.token_hex(4)
    subprocess.run(["adb", "-s", local.SERIAL, "shell", "-T",
                    'while IFS= read -r ch; do input text "$ch" </dev/null || exit 1; done'],
                   input=("\n".join(password) + "\n").encode("ascii"), check=True, timeout=20,
                   stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    sleep(1.8)
    # Ieșim din editor prin checkbox și restabilim valoarea inițială înainte de POST.
    for checked in (True, False):
        _, field, check = actions.form(remember=checked, address=ADDRESS)
        require(field.get("text") in MASKS, "Masca M018 nu are 11 caractere.")
        rotation.tap(check)
    nodes, field, _ = actions.form(remember=True, address=ADDRESS)
    require(field.get("text") in MASKS and all(f.get("focused") == "false" for f in rotation.fields(nodes)),
            "Formular M018 instabil înainte de conectare.")
    qa.ime.ime(False)
    _isolated(reset, listener)
    stage = "POST unic și 401 INVALID_CREDENTIALS"
    session = reset.login.persistence.Session(listener)
    try:
        rotation.tap(actions.button(nodes, actions.LOGIN))
        actions.exchange(session, "POST", "auth/sessions", 401,
                         {"email": ADDRESS, "password": password, "remember": True})
        require(not session.cookie, "Cookie neașteptat după refuz.")
    finally:
        if session.cookie:
            session.revoke()
            session.cookie = None
    reset.intents.wait_for(local, "TextView", ERROR, timeout=20)
    reset.share.check_history(password)
    return original, password


def check(listener, original):
    nodes = rotation.snapshot()
    fields = rotation.fields(nodes)
    require([n.get("content-desc") for n in fields] == ["Email", "Parolă"]
            and all(n.get("focused") == "false" and n.get("enabled") == "true" for n in fields)
            and fields[0].get("text") == ADDRESS and fields[0].get("password") == "false"
            and fields[1].get("password") == "true" and fields[1].get("text") in MASKS,
            "Captură refuzată — adresă, mască sau focus M038 incorect.")
    descriptions = {"", "Sarbato", ERROR, "Email", "Parolă", *ICONS, *BUTTONS}
    for node in nodes:
        kind = node.get("class")
        allowed = {"android.widget.TextView": TEXTS, "android.widget.Button": BUTTONS}.get(kind, ("",))
        require(node.get("content-desc", "") in descriptions and (node in fields or node.get("text", "") in allowed)
                and kind != "android.widget.CheckBox", "Captură refuzată — conținut M038 neașteptat.")
    for kind, key, expected in (("TextView", "text", TEXTS), ("Button", "text", BUTTONS),
                                ("ImageButton", "content-desc", ICONS)):
        controls = [n for n in nodes if n.get("class") == "android.widget." + kind]
        require(sorted(n.get(key, "") for n in controls) == sorted(expected)
                and all(n.get("enabled") == "true" for n in controls), "Structură M038 incorectă.")
    require(any(n.get("content-desc") == "Sarbato" for n in nodes)
            and qa.ime.bottom([n.attrib for n in nodes]) == 1025
            and actions.active_entry() == original, "Marcă, zonă vizibilă sau instanță M038 incorectă.")
    qa.no_saved_session()
    actions.quiet(listener)
    qa.ime.ime(False)
    foreground(roles.ENTRY)
    return nodes


def capture(listener, original, path):
    check(listener, original)
    data = local.adb("exec-out", "screencap", "-p")
    require(data.startswith(b"\x89PNG\r\n\x1a\n") and struct.unpack(">II", data[16:24]) == (500, 1055),
            "Captura M038 nu corespunde profilului.")
    check(listener, original)
    with path.open("xb") as file:
        file.write(data)


def reference(listener, out):
    global stage
    original, password = open_invalid(listener)
    stage = "referință M038"
    capture(listener, original, out / "android.png")
    stage = "Setări și Înapoi"
    require(b"Status: ok" in local.shell("am", "start", "-W", "-a", "android.settings.SETTINGS",
                                        "-p", "com.android.settings"), "Lipsesc Setările.")
    foreground("com.android.settings/")
    dump = local.shell("dumpsys", "activity", roles.ENTRY)
    require(b"Local Activity " + original + b" State:" in dump and b"mResumed=true" not in dump,
            "M038 nu a trecut în fundal.")
    actions.quiet(listener)
    roles.key("BACK")
    capture(listener, original, out / "resumed.png")
    print("PASS M038 — POST unic 401 INVALID_CREDENTIALS, banner, 11 caractere mascate, "
          "aceeași instanță după Setări și Înapoi, fără sesiune sau retrimitere.", flush=True)
    return original, password


def retry_form(original, nodes, *, pending):
    fields = rotation.fields(nodes)
    eyes = [n for n in nodes if n.get("class") == "android.widget.ImageButton"
            and n.get("content-desc") == "Arată parola"]
    enabled = "false" if pending else "true"
    require(actions.active_entry() == original and len(eyes) == 1
            and eyes[0].get("enabled") == enabled
            and [n.get("content-desc") for n in fields] == ["Email", "Parolă"]
            and fields[0].get("text") == ADDRESS and fields[1].get("password") == "true"
            and fields[1].get("text") in MASKS and all(n.get("enabled") == enabled for n in fields),
            "Instanță, editoare, mască sau control de vizibilitate incorect la reîncercare.")
    label = BUSY if pending else actions.LOGIN
    require(actions.button(nodes, label).get("enabled") == enabled
            and not any(ERROR in n.get(key, "") for n in nodes for key in ("text", "content-desc"))
            and all(n.get("text") != (actions.LOGIN if pending else BUSY) for n in nodes),
            "Bannerul 401 a rămas vizibil sau butonul nu reflectă starea cererii.")


def offline(listener, original, password):
    global stage
    stage = "M038 — reîncercare explicită, izolată la releu"
    _isolated(reset, listener)
    nodes = check(listener, original)
    rotation.tap(actions.button(nodes, actions.LOGIN))
    client, _ = listener.accept()
    with client:
        started = monotonic()
        client.settimeout(4)
        # Citim un singur POST în RAM. Nu există conexiune upstream sau răspuns HTTP.
        header, payload = qa.forward_json(client, SimpleNamespace(sendall=lambda _: None))
        require(header.startswith(b"POST /api/v1/auth/sessions HTTP/")
                and b"\r\ncookie:" not in header.lower() and b"\r\nauthorization:" not in header.lower()
                and payload == {"email": ADDRESS, "password": password, "remember": True}
                and payload["remember"] is True, "POST diferit de cel refuzat inițial.")
        del header, payload
        stage = "M038 — cerere în curs fără banner, ochi dezactivat"
        retry_form(original, rotation.snapshot(), pending=True)
        actions.quiet(listener)
        require(monotonic() - started < 10, "Fereastra de întrerupere înainte de timeout a fost depășită.")
    stage = "M038 — rezultat incert după închiderea conexiunii"
    actions.quiet(listener)
    message, dialog = reset.intents.wait_for(local, "TextView", UNCERTAIN, timeout=10)
    require(message.get("text") == UNCERTAIN and not rotation.fields(dialog),
            "Dialogul de rezultat incert nu corespunde.")
    qa.no_saved_session()
    rotation.tap(actions.button(dialog, "Am înțeles"))
    nodes, _, _ = actions.form(remember=True, address=ADDRESS)
    retry_form(original, nodes, pending=False)
    require(actions.button(nodes, reset.login.SIGNUP).get("enabled") == "true",
            "M018 nu a revenit după întrerupere.")
    reset.share.check_history(password)
    qa.no_saved_session()
    actions.quiet(listener)
    stage = "M018 → M002 prin Înapoi"
    qa.ime.ime(False)
    roles.key("BACK")
    reset.login.welcome()
    require(b"mResumed=true" not in local.shell("dumpsys", "activity", roles.ENTRY),
            "Formular încă activ după Înapoi.")
    qa.no_saved_session()
    _isolated(reset, listener)
    print("PASS M038 — reîncercare oprită la releu, mască păstrată, ochi dezactivat și banner retras "
          "în curs, rezultat incert, Înapoi la M002, fără sesiune sau retrimitere automată.", flush=True)


def run(out, mode):
    global stage
    target = out / mode if (out / "android.png").exists() else out
    target.mkdir(parents=True, exist_ok=True)
    require(not any((target / name).exists() for name in ("android.png", "resumed.png")),
            "Capturile există deja.")
    with reset.private_relay() as listener:
        original, password = reference(listener, target)
        if mode == "offline":
            offline(listener, original, password)
        del password
        if mode == "actions":
            stage = "acțiuni"
            import android_invalid_login_actions
            android_invalid_login_actions.exercise(reset, listener, ADDRESS)
        elif mode in (*PROFILES, "profiles"):
            import android_invalid_login_checks
            for stage in (PROFILES if mode == "profiles" else (mode,)):
                getattr(android_invalid_login_checks, stage)(reset, target, ADDRESS)
                actions.quiet(listener)
                qa.no_saved_session()
        actions.quiet(listener)
        qa.no_saved_session()
    print(f"PASS M038 — {mode}, fără sesiune rămasă.", flush=True)


if __name__ == "__main__":
    if len(sys.argv) != 3 or sys.argv[2] not in MODES:
        sys.exit("Utilizare — android-invalid-login.py DIRECTOR " + "|".join(MODES))
    signal.signal(signal.SIGTERM, signal.default_int_handler)
    try:
        run(Path(sys.argv[1]), sys.argv[2])
    except (Exception, KeyboardInterrupt, SystemExit) as error:
        lines = " ".join(f"{Path(f.filename).name}#{f.lineno}"
                         for f in traceback.extract_tb(error.__traceback__)[-5:])
        sys.exit(f"FAIL M038 — {stage} ({type(error).__name__}, {lines})")
