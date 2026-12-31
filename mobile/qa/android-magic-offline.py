#!/usr/bin/env python3
"""M030 localQa — schimb offline prin ShareTestActivity, exclusiv cu marker sintetic."""
from importlib.util import module_from_spec, spec_from_file_location
import os
from pathlib import Path
import re
import signal
import sys
from time import sleep

sys.dont_write_bytecode = True
from android_profiles import _load

spec = spec_from_file_location("invalid", Path(__file__).with_name("android-magic-invalid.py"))
invalid = module_from_spec(spec)
spec.loader.exec_module(invalid)
privacy = _load("privacy")
share, local, rotation = invalid.share, invalid.local, invalid.rotation
intents, require = invalid.intents, invalid.require
OFFLINE = "Nu am putut confirma conectarea. Verifică internetul și cere un link nou."
stage = "precondiții offline"


def resumed(component):
    return b"mResumed=true" in local.shell("dumpsys", "activity", component)


def check_page(nodes, *, failed):
    require(resumed(share.TARGET) and not rotation.fields(nodes)
            and any(n.get("text") == invalid.TITLE for n in nodes)
            and not any(invalid.MARKER in value for n in nodes for value in n.attrib.values()),
            "Ecranul de confirmare nu corespunde.")
    login = rotation.label(nodes, invalid.LOGIN)
    checks = [n for n in nodes if n.get("class") == "android.widget.CheckBox"]
    enabled = "false" if failed else "true"
    require(login.get("class") == "android.widget.Button" and login.get("enabled") == enabled
            and len(checks) == 1 and checks[0].get("text", "").strip() == invalid.REMEMBER
            and checks[0].get("checked") == "false" and checks[0].get("enabled") == enabled,
            "Stare incorectă a confirmării sau memorării.")
    require(sum(n.get("text") == OFFLINE for n in nodes) == int(failed),
            "Mesajul de rețea este absent, prematur sau duplicat.")
    share.qa.no_saved_session()
    return privacy.control(nodes, "Button", "Înapoi") if failed else login


def run():
    global stage
    require(not os.getenv("ADB_TRACE") and local.PKG == privacy.local.PKG == share.PKG == "ro.sarbato.mobile.localqa"
            and local.SERIAL == privacy.local.SERIAL == "emulator-5580"
            and re.fullmatch(r"[A-Za-z0-9_-]{43}", invalid.MARKER)
            and invalid.VALID == "http://127.0.0.1:3000/magic-link?token=" + invalid.MARKER,
            "Configurație localQa sau marker incorect.")
    # Checks only. No listener, reverse mapping, API preflight or Mailpit lookup.
    privacy.preflight()
    share.qa.no_saved_session()
    try:
        stage = "confirmare explicită prin ShareTestActivity"
        share.private_share(invalid.VALID)
        _, nodes = intents.wait_for(local, "Button", invalid.LOGIN)
        login = check_page(nodes, failed=False)
        privacy.offline()
        privacy.tap(login)

        stage = "mesaj offline și confirmare dezactivată"
        _, nodes = intents.wait_for(local, "TextView", OFFLINE, timeout=20)
        back = check_page(nodes, failed=True)
        privacy.offline()

        stage = "Înapoi și absența sesiunii"
        privacy.tap(back)
        for _ in range(25):
            if not resumed(share.TARGET):
                break
            sleep(.2)
        require(not resumed(share.TARGET) and not resumed(local.PKG + "/ro.sarbato.mobile.EntryActivity"),
                "Înapoi nu a închis confirmarea sau a deschis contul.")
        share.qa.no_saved_session()
        privacy.offline()
    finally:
        local.shell("am", "force-stop", local.PKG)
    print("PASS M030 — Share sintetic offline, mesaj exact, Conectează-te dezactivat, "
          "Înapoi și nicio sesiune salvată.")


if __name__ == "__main__":
    if len(sys.argv) != 1:
        sys.exit("Utilizare — python3 -B mobile/qa/android-magic-offline.py")
    signal.signal(signal.SIGTERM, signal.default_int_handler)
    try:
        run()
    except (Exception, KeyboardInterrupt) as error:
        sys.exit(f"FAIL M030 — {stage} ({type(error).__name__})")
