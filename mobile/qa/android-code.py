"""M007 — only the six synthetic digits from the reference, offline, no submission."""
from pathlib import Path
import os
import signal
import sys
from time import sleep
from android_profiles import _load, _layout as ui, _access
from verification_ui import open_page, roles, ADDRESS

ime, privacy = _load("ime"), _load("privacy")
CODE = "Cod de verificare, 6 cifre"
REFERENCE = "482615"


def exercise(out, *, capture_empty=False):
    ui.require(not os.getenv("ADB_TRACE"), "Dezactivează ADB_TRACE pentru verificarea locală.")
    privacy.preflight()
    privacy.offline()
    nodes = open_page()
    field = ui.find(nodes, "EditText", CODE)
    ui.require(field and not field["text"], "Editor de cod indisponibil.")
    if capture_empty:
        ui.capture(out / "M006.png", 500, 1055)
        print("PASS M006 · adresa de referință și editor gol", flush=True)
    saved = _access.get("secure", ime.SETTING)
    try:
        _access.put("secure", ime.SETTING, "1")
        roles.click(field)
        ime.wait_for_ime(1025)
        privacy.offline()
        ui.shell("input", "keyevent", *["KEYCODE_" + char for char in REFERENCE])
        sleep(.8)
        nodes = ui.snapshot()
        fields = [n for n in nodes if n["class"] == "android.widget.EditText"]
        action = ui.find(nodes, "Button", "Confirmă emailul")
        prompt = f"Introdu codul primit la\n{ADDRESS}."
        allowed = {"", "Verifică emailul", prompt, REFERENCE, "Confirmă emailul", "Retrimite emailul"}
        ui.require(len(fields) == 1 and fields[0]["content-desc"] == CODE
                   and fields[0]["text"] == REFERENCE and fields[0]["focused"] == "true"
                   and ui.find(nodes, "TextView", prompt) and all(n["text"] in allowed for n in nodes),
                   "Este permis numai codul sintetic din M007, fără eroare sau reîncercare.")
        field = fields[0]
        ui.require(action and action["enabled"] == "true", "Buton de confirmare indisponibil cu Gboard activ.")
        ui.require("com.google.android.inputmethod.latin/" in ime.ime(True), "Gboard nu este activ.")
        privacy.offline()
        out.mkdir(parents=True, exist_ok=True)
        ui.capture(out / ("M007.png" if capture_empty else "android.png"), 500, 1055)
        print("PASS M007 — cod de referință, fără trimitere, Gboard", ime.ime_top(),
              "editor", ui.bounds(field), "buton", ui.bounds(action), flush=True)
    finally:
        _access.put("secure", ime.SETTING, saved)
        roles.shell("am", "force-stop", ui.PKG)


if __name__ == "__main__":
    signal.signal(signal.SIGTERM, signal.default_int_handler)
    try:
        exercise(Path(sys.argv[1]))
    except RuntimeError as error:
        sys.exit(f"FAIL M007 — {error}")
