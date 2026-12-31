#!/usr/bin/env python3
"""M034 localQa — linkuri sintetice VIEW și SEND, fără cont, capturi sau backend."""
from importlib.util import module_from_spec, spec_from_file_location
import os
from pathlib import Path
import re
import select
import shlex
import signal
import socket
import sys
from time import monotonic

sys.dont_write_bytecode = True
spec = spec_from_file_location("share", Path(__file__).with_name("android-verification-link.py"))
share = module_from_spec(spec)
spec.loader.exec_module(share)
local, rotation, intents, require = share.local, share.rotation, share.intents, share.require

TITLE = "Alege o parolă nouă"
SAVE = "Salvează parola nouă"
BASE = "http://127.0.0.1:3000/reset-password"
# Marcaj public fix. Nicio valoare din mediu, din email sau de la utilizator.
MARKER = "M034_" + "aZ9-" * 9 + "QA"
VALID = BASE + "?token=" + MARKER
INVALID = {
    "fără query": BASE,
    "schemă": VALID.replace("http:", "https:"),
    "gazdă": VALID.replace("127.0.0.1", "localhost"),
    "port": VALID.replace(":3000/", ":3001/"),
    "cale": VALID.replace("/reset-password?", "/reset-password/?"),
    "fragment": VALID + "#fragment",
    "email": VALID + "&email=probe%40qa.test",
    "parametru suplimentar": VALID + "&extra=1",
    "separator final": VALID + "&",
    "nume de parametru": VALID.replace("?token=", "?Token="),
    "token duplicat": VALID + "&token=" + MARKER,
    "token gol": BASE + "?token=",
    "42 caractere": VALID[:-1],
    "44 caractere": VALID + "x",
    "caracter interzis": VALID[:-1] + ".",
    "token codificat": VALID.replace("M034", "%4D034"),
}
VIEW = ("-a", "android.intent.action.VIEW", "-c", "android.intent.category.BROWSABLE")
SEND = ("-a", "android.intent.action.SEND")
TEXT = ("--es", "android.intent.extra.TEXT", shlex.quote(VALID))
DATA = ("-d", shlex.quote(VALID))
PRIVATE = ("--activity-no-history", "--activity-exclude-from-recents")
WRONG_INTENTS = {
    "VIEW fără data": (*VIEW, *TEXT),
    "SEND fără EXTRA_TEXT": (*SEND, "-t", "text/plain", *DATA),
    "SEND fără MIME": (*SEND, *TEXT),
    "SEND cu MIME greșit": (*SEND, "-t", "text/html", *TEXT),
    "SEND_MULTIPLE": ("-a", "android.intent.action.SEND_MULTIPLE", "-t", "text/plain", *TEXT),
    "EDIT": ("-a", "android.intent.action.EDIT", *DATA),
}
stage = "pregătire"


def resolution():
    global stage
    for name, args in (("VIEW BROWSABLE", (*VIEW, *DATA)), ("SEND", (*SEND, "-t", "text/plain"))):
        stage = f"rezolvare implicită {name}"
        result = local.shell("cmd", "package", "query-activities", "--components", "--user", "current",
                             "-p", share.PKG, *args)
        require(result.split() == [share.TARGET.encode()], "Destinație localQa absentă sau ambiguă.")
        print(f"PASS M034 — {stage} spre VerificationLinkActivity.", flush=True)


def resumed():
    return b"mResumed=true" in local.shell("dumpsys", "activity", share.TARGET)


def screen(valid):
    expected = TITLE if valid else share.INVALID
    title, nodes = intents.wait_for(local, "TextView", expected)
    require(title.get("text") == expected and resumed(), "Titlu sau activitate incorectă.")
    fields = rotation.fields(nodes)
    buttons = [n for n in nodes if n.get("class") == "android.widget.Button"]
    labels = [n.get(key, "") for n in nodes for key in ("text", "content-desc")]
    require(not any(MARKER in value or BASE in value for value in labels), "Link vizibil în interfață.")
    if valid:
        require([n.get("content-desc") for n in fields] == ["Parolă nouă", "Confirmă parola nouă"]
                and all(n.get("text") == "" and n.get("password") == "true"
                        and n.get("enabled") == "true" for n in fields), "Câmpuri M034 incorecte.")
        save = [n for n in buttons if n.get("text") == SAVE]
        require(len(save) == 1 and save[0].get("enabled") == "false" and share.INVALID not in labels,
                "Salvarea trebuie să fie dezactivată.")
        back = [n for n in nodes if n.get("class") == "android.widget.ImageButton"
                and n.get("content-desc") == "Înapoi"]
    else:
        require(not fields and TITLE not in labels and SAVE not in labels
                and [n.get("text") for n in buttons] == ["Înapoi"], "Acțiuni neașteptate la refuz.")
        back = buttons
    require(len(back) == 1 and back[0].get("enabled") == back[0].get("clickable") == "true",
            "Înapoi lipsește sau este inactiv.")
    return back[0]


def check(listener, action, case, uri=None, *, valid=False, system=False):
    global stage
    stage = f"{action} — {case}"
    if action == "SEND":
        share.private_share(uri)
    elif action == "VIEW":
        # Rezolvarea implicită este limitată la localQa. Originile și căile greșite
        # ajung direct la parser, niciodată la un browser sau selector extern.
        target = ("-p", share.PKG) if valid else ("-n", share.TARGET)
        share.launch(*VIEW, *target, *PRIVATE, "-d", shlex.quote(uri))
    else:
        share.launch("-n", share.TARGET, *PRIVATE, *WRONG_INTENTS[case])

    # Nicio conexiune nu este acceptată. Un apel rămâne detectabil și în timpul citirii UI.
    until = monotonic() + .6
    back = screen(valid)
    require(not select.select([listener], [], [], max(0, until - monotonic()))[0],
            "Conexiune API la deschidere.")
    if system:
        local.shell("input", "keyevent", "KEYCODE_BACK")
    else:
        rotation.tap(back)
    share.quiet(listener)
    require(not resumed(), "Înapoi nu a închis VerificationLinkActivity.")
    print(f"PASS M034 — {stage}, {'Back sistem' if system else 'Înapoi'}, zero conexiuni API.", flush=True)


def run():
    global stage
    require(not os.getenv("ADB_TRACE") and local.PKG == share.PKG == "ro.sarbato.mobile.localqa"
            and local.SERIAL == "emulator-5580" and re.fullmatch(r"[A-Za-z0-9_-]{43}", MARKER),
            "Configurare localQa incorectă.")
    require(local.adb("emu", "avd", "name").splitlines()[:1] == [b"Sarbato"], "AVD greșit.")
    rotation.port_free()
    share.qa.no_saved_session()
    resolution()
    # Exclusiv detector pasiv pe loopback. Fără accept, citire, răspuns sau redirecționare la API.
    with socket.create_server(("127.0.0.1", 0)) as listener, rotation.reverse(listener.getsockname()[1]):
        try:
            for action in ("VIEW", "SEND"):
                check(listener, action, "formular gol", VALID, valid=True, system=True)
                check(listener, action, "formular gol și săgeată", VALID, valid=True)
                for case, uri in INVALID.items():
                    check(listener, action, case, uri)
                share.qa.no_saved_session()
            for case in WRONG_INTENTS:
                check(listener, "Intent explicit", case)
            stage = "verificare finală"
            share.qa.no_saved_session()
        finally:
            local.shell("am", "force-stop", share.PKG)
        share.quiet(listener)


if __name__ == "__main__":
    if len(sys.argv) != 1:
        sys.exit("Utilizare — python3 -B mobile/qa/android-password-reset-links.py")
    signal.signal(signal.SIGTERM, signal.default_int_handler)
    try:
        run()
    except (Exception, KeyboardInterrupt) as error:
        sys.exit(f"FAIL M034 — {stage} ({type(error).__name__})")
