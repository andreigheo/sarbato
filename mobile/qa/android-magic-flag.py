#!/usr/bin/env python3
"""M029 localQa — FEATURE_MAGIC_LINK_ENABLED=false, fără cont, capturi sau servicii."""
from importlib.util import module_from_spec, spec_from_file_location
import os
from pathlib import Path
import signal
import socket
import sys
from time import sleep

sys.dont_write_bytecode = True
from android_profiles import profile

spec = spec_from_file_location("entry", Path(__file__).with_name("android-login-keyboard-errors.py"))
entry = module_from_spec(spec)
spec.loader.exec_module(entry)
login, layout, ui, ime = entry.login, entry.keyboard.layout, entry.ui, entry.ime
qa, roles, privacy, require = entry.qa, entry.roles, entry.privacy, entry.require
HIDDEN = {login.MAGIC, "text-sau"}
EXPECTED = layout.EXPECTED - HIDDEN
DISABLED = "Conectarea prin link nu este disponibilă. Folosește parola."
stage = "precondiții"


def empty_form(size=layout.SIZE):
    # Verificăm și nodurile parțial vizibile. Acoperim până la capăt zona
    # dintre conectare și creare cont, inclusiv în peisaj la font 200%.
    ime.ime(False)
    seen, previous = set(), None
    for _ in range(24):
        scroll, items, observed = layout.frame(size)
        require(HIDDEN.isdisjoint(observed), "Linkul sau separatorul este prezent cu opțiunea oprită.")
        seen.update(items)
        if scroll["scrollable"] != "true" or (ui.SIGNUP in items and observed == previous):
            require(seen == EXPECTED and ui.SIGNUP in items,
                    f"M018 incomplet — lipsesc {sorted(EXPECTED - seen)}.")
            if size == layout.SIZE:
                require(items.keys() == EXPECTED and ui.bounds(scroll)[3] == entry.keyboard.FULL,
                        "Formularul gol nu încape integral la 500×1055.")
            return items
        previous = observed
        login.draft.swipe(scroll)
    raise RuntimeError("Nu s-a confirmat finalul formularului M018.")


def recreated(previous):
    current = qa.rotation.activity()
    require(current[0] == previous[0] and current[1] != previous[1],
            "Recrearea EntryActivity în același proces nu s-a confirmat.")
    return current


def exercise(listener):
    global stage
    stage = "M002 → M018"
    _, original = entry.open_login()
    empty_form()
    qa.quiet(listener)

    stage = "rotație în peisaj și revenire"
    with profile("landscape"):
        size = tuple(map(int, ui.PROFILES["landscape"][0].split("x")))
        rotated = recreated(original)
        empty_form(size)
        require(qa.rotation.activity() == rotated, "Instanța s-a schimbat în timpul derulării.")
    require(ui.display() == login.draft.BASE, "Profilul inițial nu a revenit.")
    current = recreated(rotated)
    empty_form()
    qa.quiet(listener)

    stage = "recreare prin tema de sistem"
    for night in ("yes", "no"):
        ime.shell("cmd", "uimode", "night", night)
        sleep(1.2)
        require(ui.display() == (*login.draft.BASE[:3], night, False), "Tema cerută nu s-a aplicat.")
        current = recreated(current)
        items = empty_form()
    qa.quiet(listener)
    print("PASS M029 — link și separator absente la intrare, în peisaj și după ambele schimbări de temă.",
          flush=True)

    reset = entry.errors.load("reset")
    origin = reset.active_entry()
    # Săgeata anulează. „Înapoi la conectare” livrează RESULT_OK către M018.
    for action in (reset.BACK, reset.form.USE):
        stage = f"M018 → M032 cu Email gol → M018 prin {action}"
        _, controls = reset.open_reset(items[login.RESET], "", origin)
        qa.quiet(listener)
        roles.click(controls[action])
        # Inspectăm fereastra înainte de orice ajutor care ar putea trimite Back.
        labels = {n[key].strip().casefold() for n in ui.snapshot() for key in ("text", "content-desc")}
        require(labels.isdisjoint({DISABLED.casefold(), "am înțeles"}),
                "La revenirea din M032 a apărut dialogul eronat FEATURE_DISABLED.")
        nodes = reset.returned(origin, "")
        require(qa.rotation.activity() == current and not any(
            n[key].strip() in (login.MAGIC, "sau") for n in nodes for key in ("text", "content-desc")
        ), "Revenirea din M032 a schimbat instanța M018 sau a făcut vizibil linkul.")
        items = empty_form()
        qa.no_saved_session()
        qa.quiet(listener)
    print("PASS M032 — ambele reveniri la M018 cu Email gol, fără dialog 501, "
          "link magic, separator, sesiune sau cerere.", flush=True)

    stage = "M018 → creare cont → M018"
    ime.tap(nodes, "Button", ui.SIGNUP)
    sleep(.7)
    registration = ui.snapshot()
    require(ui.find(registration, "TextView", ui.SIGNUP), "Nu s-a deschis M003.")
    ime.require_empty(registration)
    ime.tap(ime.actions(registration), "Button", ui.LOGIN)
    sleep(.7)
    items = empty_form()
    qa.quiet(listener)
    stage = "M018 → M002"
    roles.click(items["Înapoi"])
    ime.welcome()
    qa.no_saved_session()
    qa.quiet(listener)


def run():
    require(not os.getenv("ADB_TRACE") and ui.PKG == qa.local.PKG == ime.PKG == "ro.sarbato.mobile.localqa"
            and ui.SERIAL == qa.local.SERIAL == ime.SERIAL == "emulator-5580", "Țintă localQa incorectă.")
    privacy.preflight()
    require(ui.display() == login.draft.BASE and not entry.access.bound(), "Profil inițial incorect.")
    qa.no_saved_session()
    # Orice conexiune, inclusiv una automată la pornire, rămâne în coadă și eșuează proba.
    with socket.create_server(("127.0.0.1", 0), backlog=4) as listener, \
            qa.rotation.reverse(listener.getsockname()[1]):
        try:
            exercise(listener)
        finally:
            try:
                ime.shell("am", "force-stop", ui.PKG)
            finally:
                ime.shell("cmd", "uimode", "night", login.draft.BASE[3])
                require(ui.display() == login.draft.BASE, "Profilul inițial nu a fost restaurat.")
        qa.quiet(listener)
    privacy.offline()
    qa.no_saved_session()
    print("PASS M029 — resetare validată local, M003 și retur M018 → M002, zero conexiuni, fără sesiune.")


if __name__ == "__main__":
    if len(sys.argv) != 1:
        sys.exit("Utilizare — python3 -B mobile/qa/android-magic-flag.py")
    signal.signal(signal.SIGTERM, signal.default_int_handler)
    try:
        run()
    except (RuntimeError, privacy.Failure, qa.rotation.Failure, qa.local.VerificationError) as error:
        sys.exit(f"FAIL M029 — {stage} — {error}")
    except (Exception, KeyboardInterrupt) as error:
        sys.exit(f"FAIL M029 — {stage} — {type(error).__name__}")
