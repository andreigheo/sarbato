#!/usr/bin/env python3
"""M018 offline — o pornire la rece pe AVD-ul pregătit ca în android-registration.sh."""
import argparse
from importlib.util import module_from_spec, spec_from_file_location
import os
from pathlib import Path
import signal
import sys
from time import sleep

sys.dont_write_bytecode = True


def load(name):
    spec = spec_from_file_location(name, Path(__file__).with_name(name + ".py"))
    module = module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


login = load("android-login")
layout = load("android-login-layout")
ui, ime, access = layout.ui, layout.ime, layout._access
require = ui.require


def base_profile():
    require(ui.display() == ("500x1055", "200", "1.0", "no", False)
            and access.get("secure", ime.SETTING) == "0" and not access.bound(),
            "Este necesar profilul 500×1055, 200 dpi, font 100%, temă deschisă, tastatură fizică, fără TalkBack.")


def from_welcome():
    base_profile()
    ime.ime(False)
    ime.tap(ime.welcome(), "Button", ui.LOGIN)
    sleep(.7)
    return layout.reference()


def run(out):
    require(not os.getenv("ADB_TRACE") and ui.PKG == "ro.sarbato.mobile.localqa"
            and ui.SERIAL == "emulator-5580", "Emulator sau pachet incorect ori ADB_TRACE activ.")
    login.draft.form.preflight()
    layout.privacy.preflight()
    base_profile()
    layout.qa.no_saved_session()
    out.mkdir(parents=True, exist_ok=True)
    require(not any(out.glob("*.png")), "Folosește un director fără capturi anterioare.")
    try:
        # fill face singura pornire la rece. exercise termină în M002 cu tema întunecată.
        try:
            with login.draft.setting("system", "show_password", "0"):
                login.exercise(out, login.fill(out))
            login.qa.no_saved_session()
        finally:
            ime.shell("cmd", "uimode", "night", "no")

        layout.layout(out, from_welcome())
        # Profilurile recreează activitatea. Recitim geometria după restaurare.
        base_profile()
        layout.keyboard(out, layout.reference())

        # Gboard s-a închis, dar parola poate păstra focusul. Un formular nou
        # permite verificarea ordinii Tab de la primul control, în același proces.
        ime.ime(False)
        layout.roles.key("BACK")
        layout.accessibility(out, from_welcome())
        base_profile()
    finally:
        layout.roles.shell("am", "force-stop", ui.PKG)
    print("PASS M018 — login-reference, login-layout, login-ime și login-accessibility.")


if __name__ == "__main__":
    signal.signal(signal.SIGTERM, signal.default_int_handler)
    parser = argparse.ArgumentParser(description=__doc__, allow_abbrev=False)
    parser.add_argument("out", type=Path)
    try:
        run(parser.parse_args().out)
    except (RuntimeError, login.privacy.Failure, layout.privacy.Failure,
            layout.qa.rotation.Failure, layout.qa.local.VerificationError) as error:
        sys.exit(f"FAIL M018 — {error}")
    except (Exception, KeyboardInterrupt):
        sys.exit("FAIL M018 — test întrerupt sau infrastructură indisponibilă.")
