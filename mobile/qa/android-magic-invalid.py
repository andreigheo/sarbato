#!/usr/bin/env python3
"""M030 localQa — VIEW și SEND sintetice, fără cont, email sau acces la NestJS."""
from concurrent.futures import ThreadPoolExecutor
from importlib.util import module_from_spec, spec_from_file_location
import os
from pathlib import Path
import re
import select
import shlex
import signal
import socket
import sys

sys.dont_write_bytecode = True
spec = spec_from_file_location("share", Path(__file__).with_name("android-verification-link.py"))
share = module_from_spec(spec)
spec.loader.exec_module(share)
local, rotation, intents, require = share.local, share.rotation, share.intents, share.require

TITLE = "Conectare fără parolă"
LOGIN = "Conectează-te"
REMEMBER = "Ține-mă conectat"
BASE = "http://127.0.0.1:3000/magic-link"
# Public, fixed test pattern. No environment, Mailpit or user input can enter VIEW data.
MARKER = "M030_" + "aZ9-" * 9 + "QA"
VALID = BASE + "?token=" + MARKER
INVALID = {
    "fără parametri": BASE,
    "schemă": VALID.replace("http:", "https:"),
    "gazdă": VALID.replace("127.0.0.1", "localhost"),
    "port": VALID.replace(":3000/", ":3001/"),
    "cale": VALID.replace("/magic-link?", "/magic-link/?"),
    "token gol": BASE + "?token=",
    "42 caractere": VALID[:-1],
    "44 caractere": VALID + "x",
    "caracter interzis": VALID[:-1] + ".",
    "token codificat": VALID.replace("M030", "%4D030"),
    "token duplicat": VALID + "&token=" + MARKER,
    "fragment": VALID + "#fragment",
    "parametru în plus": VALID + "&extra=1",
    "separator în plus": VALID + "&",
}
stage = "pregătire"


def deliver(action, uri):
    if action == "SEND":
        share.private_share(uri)
        return
    # Exercise BROWSABLE resolution for the real path. Force only malformed
    # origins/paths into the parser so no external URL handler can be launched.
    target = ("-p", share.PKG) if uri.partition("?")[0] == BASE else ("-n", share.TARGET)
    share.launch("-a", "android.intent.action.VIEW", "-c", "android.intent.category.BROWSABLE",
                 *target, "--activity-no-history", "--activity-exclude-from-recents",
                 "-d", shlex.quote(uri))


def _resumed():
    return b"mResumed=true" in local.shell("dumpsys", "activity", share.TARGET)


def _screen(valid):
    expected = TITLE if valid else share.INVALID
    title, nodes = intents.wait_for(local, "TextView", expected)
    require(title.get("text") == expected and not rotation.fields(nodes) and _resumed(),
            "Ecranul linkului nu corespunde.")
    labels = {n.get(k, "").strip().casefold() for n in nodes for k in ("text", "content-desc")}
    checks = [n for n in nodes if n.get("class") == "android.widget.CheckBox"]
    if valid:
        button = rotation.label(nodes, LOGIN)
        require(share.INVALID.casefold() not in labels and button.get("class") == "android.widget.Button"
                and button.get("enabled") == button.get("clickable") == "true"
                and len(checks) == 1 and checks[0].get("text", "").strip() == REMEMBER
                and checks[0].get("checked") == "false" and checks[0].get("enabled") == "true",
                "Confirmarea sau starea inițială a memorării este incorectă.")
    else:
        require(not checks and not labels.intersection(
            (LOGIN.casefold(), TITLE.casefold(), local.VERIFY_CONFIRM.casefold())),
            "Linkul nevalid permite confirmarea.")
    back = rotation.label(nodes, "Înapoi")
    require(back.get("clickable") == "true", "Înapoi este inactiv.")
    return back


def check(listener, action, case, uri, *, valid=False):
    global stage
    stage = f"{action} — {case}"
    with ThreadPoolExecutor(max_workers=1) as guard:
        def observe(read_ui, *args):
            # Only the passive 600 ms check runs in parallel. ADB stays sequential.
            quiet = guard.submit(share.quiet, listener)
            result = read_ui(*args)
            quiet.result()
            # Nothing drains the socket, including when a UI dump takes longer.
            require(not select.select([listener], [], [], 0)[0], "Conexiune API neașteptată.")
            return result

        deliver(action, uri)
        back = observe(_screen, valid)
        rotation.tap(back)
        if observe(_resumed):
            # An early dumpsys may still see the closing Activity. Recheck after 600 ms.
            require(not _resumed(), "Înapoi nu a închis ecranul.")
    print(f"PASS M030 — {stage}, Înapoi, zero conexiuni API.", flush=True)


def run():
    require(not os.getenv("ADB_TRACE") and local.PKG == share.PKG == "ro.sarbato.mobile.localqa"
            and local.SERIAL == "emulator-5580" and re.fullmatch(r"[A-Za-z0-9_-]{43}", MARKER),
            "Configurație localQa incorectă.")
    require(local.adb("emu", "avd", "name").splitlines()[:1] == [b"Sarbato"], "AVD greșit.")
    rotation.port_free()
    share.qa.no_saved_session()
    # Passive tripwire only. Never accept, read, reply or forward to a backend.
    with socket.create_server(("127.0.0.1", 0)) as listener, rotation.reverse(listener.getsockname()[1]):
        try:
            for action in ("VIEW", "SEND"):
                check(listener, action, "confirmare fără conectare", VALID, valid=True)
                for case, uri in INVALID.items():
                    check(listener, action, case, uri)
                share.qa.no_saved_session()
                share.quiet(listener)
        finally:
            local.shell("am", "force-stop", share.PKG)


if __name__ == "__main__":
    if len(sys.argv) != 1:
        sys.exit("Utilizare — python3 -B mobile/qa/android-magic-invalid.py")
    signal.signal(signal.SIGTERM, signal.default_int_handler)
    try:
        run()
    except (Exception, KeyboardInterrupt) as error:
        sys.exit(f"FAIL M030 — {stage} ({type(error).__name__})")
