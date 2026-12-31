#!/usr/bin/env python3
"""M008 localQa — confirmare reală prin cod, o singură captură la conectare."""
import argparse
from importlib.util import module_from_spec, spec_from_file_location
import os
from pathlib import Path
import re
import secrets
import signal
import sys
from time import sleep

sys.dont_write_bytecode = True
from android_profiles import _layout, _load

spec = spec_from_file_location("resend", Path(__file__).with_name("android-verification-resend.py"))
qa = module_from_spec(spec)
spec.loader.exec_module(qa)
local, rotation, intents, require = qa.local, qa.rotation, qa.intents, qa.require
roles = _load("roles")
ADDRESS = "a" + secrets.token_hex(3) + "@qa.test"
local.EMAIL = ADDRESS
TITLE = "Bine ai revenit"
BANNER = "Email confirmat. Te poți conecta."
REMEMBER = "Ține-mă conectat"


def _login(nodes, baseline):
    app = [n for n in nodes if n.get("package") == local.PKG]
    fields = rotation.fields(app)
    require([n.get("content-desc") for n in fields] == ["Email", "Parolă"],
            "Formularul de conectare nu este vizibil integral.")
    email, password = fields
    require(email.get("text") == ("" if baseline else ADDRESS),
            "Câmpul Email nu corespunde stării cerute.")
    require(password.get("password") == "true" and not password.get("text"),
            "Parola trebuie să fie goală și mascată.")
    checks = [n for n in app if n.get("class") == "android.widget.CheckBox"]
    require(len(checks) == 1 and checks[0].get("text", "").strip() == REMEMBER
            and checks[0].get("checked") == "true", "Opțiunea de păstrare a conectării nu este bifată.")
    texts = [n.get("text") for n in app if n.get("class") == "android.widget.TextView"]
    require(TITLE in texts and texts.count(BANNER) == (0 if baseline else 1),
            "Titlul sau bannerul de confirmare nu corespunde.")
    allowed = {"", TITLE, "Email", "Parolă", REMEMBER, "Ai uitat parola?", "Conectează-te",
               "sau", "Primește un link pe email", "Nu ai cont?", "Creează un cont"}
    if not baseline:
        allowed.update((ADDRESS, BANNER))
    require(all(n.get("text", "").strip() in allowed for n in app),
            "Text neașteptat în formular. Captură refuzată.")
    require(any(n.get("class") == "android.widget.Button" and n.get("text") == "Conectează-te"
                for n in app) and b"mInputShown=false" in local.shell("dumpsys", "input_method"),
            "Acțiunea de conectare lipsește sau tastatura este deschisă.")


def open_confirmed(baseline=False):
    """Lasă loginul afișat, fără sesiune sau mapare API. Returnează nodurile UIAutomator."""
    require(local.PKG == _layout.PKG == "ro.sarbato.mobile.localqa"
            and local.SERIAL == _layout.SERIAL == "emulator-5580"
            and rotation.API == ("127.0.0.1", 4000) and not os.getenv("ADB_TRACE"),
            "Este necesar localQa pe Sarbato, fără ADB_TRACE.")
    require(local.EMAIL == ADDRESS and re.fullmatch(r"a[0-9a-f]{6}@qa\.test", ADDRESS),
            "Identitate sintetică M008 incorectă.")
    rotation.preflight()
    require(float(local.shell("settings", "get", "system", "font_scale")) == 1,
            "Este necesar font 100%.")
    qa.no_saved_session()
    with rotation.reverse(rotation.API[1]):
        # Același intent MAIN/LAUNCHER ca la revenirea din HOME, pentru același task.
        require(not local.delivery_ids(), "Există deja emailuri pentru contul sintetic.")
        result = local.shell("am", "start", "-S", "-W", *roles.LAUNCH)
        require(b"Status: ok" in result, "Lansarea localQa a eșuat.")
        sleep(2)
        local.fill_registration()
        dialog = intents.submit(local, intents.DEFAULT)
        local.confirm_email(dialog, local.verify_mail())
        intents.wait_for(local, "TextView", TITLE, timeout=25)
        require(local.delivery_count() == 1, "Număr neașteptat de mesaje de confirmare.")
    if baseline:
        sleep(4)  # Toast-ul vechi trebuie să dispară înainte de captură.
    qa.no_saved_session()
    nodes = local.snapshot()
    _login(nodes, baseline)
    return nodes


def main():
    parser = argparse.ArgumentParser(allow_abbrev=False)
    parser.add_argument("output", type=Path)
    parser.add_argument("--baseline", action="store_true")
    args = parser.parse_args()
    args.output.mkdir(parents=True, exist_ok=True)
    path = args.output / "android.png"
    require(not path.exists(), "Captura există deja. Folosește un director nou.")
    open_confirmed(args.baseline)
    _layout.capture(path, 500, 1055)
    state = "login gol fără banner" if args.baseline else "banner și email confirmat"
    print(f"PASS M008 — {state}, parolă goală, bifă activă, fără sesiune, 500×1055.", flush=True)


if __name__ == "__main__":
    signal.signal(signal.SIGTERM, signal.default_int_handler)
    try:
        main()
    except (rotation.Failure, intents.Failure, local.VerificationError, RuntimeError) as error:
        sys.exit(f"FAIL M008 — {error}")
    except (Exception, KeyboardInterrupt) as error:
        sys.exit(f"FAIL M008 — {type(error).__name__}")
