#!/usr/bin/env python3
"""M037 localQa — capturi după recuperare offline și refuz real, fără email sau pauză."""
import argparse
from importlib.util import module_from_spec, spec_from_file_location
import os
from pathlib import Path
import re
import signal
import sys

sys.dont_write_bytecode = True
import verification_ui
from confirmed_ui import ADDRESS, intents, local, qa, require, rotation


def load(name):
    spec = spec_from_file_location(name, Path(__file__).with_name(f"android-invalid-{name}.py"))
    module = module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


invalid = load("code")
empty_inbox = load("limit").empty_inbox


def run(out):
    require(not os.getenv("ADB_TRACE") and rotation.API == ("127.0.0.1", 4000)
            and local.PKG == verification_ui.local.PKG == invalid.ui.PKG == "ro.sarbato.mobile.localqa"
            and local.SERIAL == verification_ui.local.SERIAL == invalid.ui.SERIAL == "emulator-5580"
            and local.EMAIL == ADDRESS and re.fullmatch(r"a[0-9a-f]{6}@qa\.test", ADDRESS),
            "Configurație sau identitate localQa incorectă.")
    out.mkdir(parents=True, exist_ok=True)
    require(not any((out / name).exists() for name in ("android.png", "resumed.png")),
            "Capturile există deja. Folosește un director nou.")
    rotation.preflight()
    require(invalid.ui.display() == invalid.BASE and not invalid._access.bound(),
            "Este necesar profilul inițial fără TalkBack.")
    qa.no_saved_session()
    empty_inbox()
    invalid.privacy.offline()
    verification_ui.ADDRESS = ADDRESS
    try:
        nodes = verification_ui.open_page()
        field, _, seconds = local.verification(nodes)
        require(not field.get("text") and not seconds, "M006 trebuie să fie gol și fără pauză.")
        invalid.privacy.offline()
        empty_inbox()
        # Releul transmite numai verificarea codului public către NestJS local.
        with invalid.monitor() as listener:
            _, _, _, seconds = qa.rejected_code(listener, nodes, invalid.PUBLIC)
            require(not seconds, "Pauză de retrimitere neașteptată după refuz.")
        invalid.reference(out)
        empty_inbox()
        qa.no_saved_session()
        print("PASS M037 — recuperare offline, fără email și fără pauză de retrimitere.", flush=True)
    finally:
        local.shell("am", "force-stop", local.PKG)


if __name__ == "__main__":
    signal.signal(signal.SIGTERM, signal.default_int_handler)
    parser = argparse.ArgumentParser(description=__doc__, allow_abbrev=False)
    parser.add_argument("out", type=Path)
    try:
        run(parser.parse_args().out)
    except (rotation.Failure, intents.Failure, local.VerificationError, invalid.privacy.Failure, RuntimeError) as error:
        sys.exit(f"FAIL M037 — {error}")
    except (Exception, KeyboardInterrupt) as error:
        sys.exit(f"FAIL M037 — {type(error).__name__}")
