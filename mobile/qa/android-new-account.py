#!/usr/bin/env python3
"""M046/P16 pe formularul canonic M003 localQa. Exclusiv offline, fără trimitere."""
import argparse
from importlib.util import module_from_spec, spec_from_file_location
import os
from pathlib import Path
import secrets
import signal
import sys
from time import sleep

sys.dont_write_bytecode = True
import confirmed_ui
from android_profiles import _access, _layout as ui

spec = spec_from_file_location("registration_draft", Path(__file__).with_name("android-incomplete.py"))
draft = module_from_spec(spec)
spec.loader.exec_module(draft)
form, ime, roles, privacy = draft.form, draft.ime, draft.roles, draft.privacy
qa, rotation, require = confirmed_ui.qa, confirmed_ui.rotation, ui.require
# Instanță privată a validatorului M036. P16 folosește adresa completă.
draft.IDENTITY[draft.EMAIL] = "ana@example.com"


def fill(empty_capture):
    require("Status: ok" in ime.shell("am", "start", "-S", "-W", *roles.LAUNCH),
            "Pornirea localQa a eșuat.")
    sleep(2)
    nodes, _ = ime.open_empty(ime.welcome())
    _access.check_labels(nodes)
    ui.capture(empty_capture, 500, 1055)
    for label, value in draft.IDENTITY.items():
        form.enter(nodes, label, value)
    secret = "Qa7" + secrets.token_hex(4)
    # Confirmarea întâi menține poziția câmpurilor când apar regulile M005.
    for label in (draft.CONFIRM, draft.PASSWORD):
        form.enter(nodes, label, secret)
    del secret
    sleep(1.7)
    nodes = form.without_keyboard()
    form.check_form(nodes)
    roles.click(_access.labelled(nodes, "CheckBox", ui.CONSENT))
    # Aceeași origine a formularului ca în captura canonică M003.
    ime.shell("input", "swipe", "18", "270", "18", "700", "450")
    sleep(.6)


def capture(path):
    privacy.offline()
    ime.ime(False)
    nodes = ui.snapshot()
    fields = draft.safe(nodes)
    require(not any(n["focused"] == "true" for n in fields.values()),
            "După bifarea acordului un editor a rămas focalizat.")
    for label in (ui.SIGNUP, draft.HINT, "Ai cont?"):
        _access.labelled(nodes, "TextView", label)
    for kind, label in _access.ORDER:
        node = _access.labelled(nodes, kind, label)
        require(node["enabled"] == "true" and (kind == "TextView" or ime.reachable(nodes, node)),
                f"Control inactiv sau tăiat — {label}")
    require(ime.bottom(nodes) == 1025 and not any(n["text"] in draft.RULES for n in nodes),
            "Starea completată M003 nu corespunde referinței.")
    ime.ime(False)
    ui.capture(path, 500, 1055)
    return nodes


def navigation(nodes):
    # „Am deja un cont” din P16 corespunde legăturii secundare din M003.
    roles.click(_access.labelled(nodes, "Button", ui.LOGIN))
    login = ui.snapshot()
    confirmed_ui._login(login, baseline=True)
    if not ime.reachable(login, ui.find(login, "Button", ui.SIGNUP)):
        roles.swipe(ui.find(login, "ScrollView"))
        login = ui.snapshot()
    _access.labelled(login, "TextView", "Nu ai cont?")
    signup = _access.labelled(login, "Button", ui.SIGNUP)
    require(signup["enabled"] == "true" and ime.reachable(login, signup),
            "Legătura de revenire din conectare nu este accesibilă.")
    roles.click(signup)
    fresh = ui.snapshot()
    _access.check_labels(fresh)
    ime.ime(False)
    roles.click(_access.labelled(fresh, "ImageButton", "Înapoi"))
    welcome = ime.welcome()
    print("PASS M046 — Conectează-te → M018 gol → M003 nou, fără date sau acord → Înapoi → M002.",
          flush=True)

    empty, _ = ime.open_empty(welcome)
    roles.click(_access.labelled(empty, "Button", ui.LOGIN))
    confirmed_ui._login(ui.snapshot(), baseline=True)
    roles.key("BACK")
    ime.welcome()
    print("PASS M046 — Înapoi de sistem din conectare revine la M002.", flush=True)


def run(out):
    require(not os.getenv("ADB_TRACE") and ui.PKG == ime.PKG == "ro.sarbato.mobile.localqa"
            and ui.SERIAL == ime.SERIAL == "emulator-5580", "Este necesar localQa fără ADB_TRACE.")
    form.preflight()
    privacy.offline()
    qa.no_saved_session()
    require(ui.display() == draft.BASE and not _access.bound(), "Profil inițial incorect sau TalkBack activ.")
    out.mkdir(parents=True, exist_ok=True)
    initial, resumed = out / "android.png", out / "resumed.png"
    require(not initial.exists() and not resumed.exists(), "Folosește un director nou pentru capturi.")
    try:
        with draft.setting("system", "show_password", "0"):
            fill(out / "M003.png")
            activity = rotation.activity()
            capture(initial)
            roles.key("HOME")
            require(b"mResumed=false" in roles.shell("dumpsys", "activity", roles.ENTRY),
                    "Trecerea în fundal nu s-a confirmat.")
            require("Status: ok" in ime.shell("am", "start", "-W", *roles.LAUNCH),
                    "Relansarea din HOME a eșuat.")
            sleep(.6)
            require(rotation.activity() == activity, "HOME a înlocuit activitatea.")
            nodes = capture(resumed)
            print("PASS M046 — formular complet, acord activ, parole mascate înainte și după HOME.",
                  flush=True)
            navigation(nodes)
        privacy.offline()
        qa.no_saved_session()
    finally:
        ime.shell("am", "force-stop", ui.PKG)


if __name__ == "__main__":
    signal.signal(signal.SIGTERM, signal.default_int_handler)
    parser = argparse.ArgumentParser(description=__doc__, allow_abbrev=False)
    parser.add_argument("out", type=Path)
    try:
        run(parser.parse_args().out)
    except (RuntimeError, privacy.Failure, rotation.Failure) as error:
        sys.exit(f"FAIL M046 — {error}")
    except (Exception, KeyboardInterrupt) as error:
        sys.exit(f"FAIL M046 — {type(error).__name__}")
