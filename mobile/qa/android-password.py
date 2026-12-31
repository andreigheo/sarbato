#!/usr/bin/env python3
"""M005 pe localQa instalat. Salvează doar output/android.png, fără trimitere."""
import argparse
from pathlib import Path
import re
import secrets
import signal
import subprocess
import sys
from time import sleep

sys.dont_write_bytecode = True
from android_profiles import _layout as layout, _load

form = _load("errors")
rotation = _load("rotation")
ui, shell, require = form.ui, form.shell, form.require
IDENTITY = ((form.FIRST, "Ana"), (form.LAST, "Dumitrescu"), (form.EMAIL, "ana@example.com"))
LENGTH, CASE, DIGIT, LIMIT = "8 caractere", "Litere mici și mari", "O cifră", "Maxim 128"
MET, MISSING, OVER = "îndeplinită", "lipsește", "depășit"
VALID = (MET, MET, MET)
HINT = "Minimum 8 caractere, o literă mică, o majusculă și o cifră."
FORM_BOTTOM = 1025


def full_form(*, capture=False):
    # Gboard poate raporta mInputShown=true inclusiv pentru bara de sub formular.
    # Un singur Back per stabilizare, ca să nu ieșim din M003 dacă bara persistă.
    dismissed = False
    previous = None
    for _ in range(6):
        nodes = layout.snapshot()
        bottom, top = ui.bottom(nodes), ui.ime_top()
        shown = "mInputShown=true" in shell("dumpsys", "input_method")
        covered = 0 < top < FORM_BOTTOM
        if not dismissed and shown and (covered or capture or bottom < FORM_BOTTOM):
            shell("input", "keyevent", "KEYCODE_BACK")
            dismissed = True
            previous = None
            sleep(.5)
            continue
        if bottom == FORM_BOTTOM and not covered and (not capture or previous == bottom):
            return nodes
        previous = bottom if not covered else None
        sleep(.3)
    raise RuntimeError("Formularul nu s-a stabilizat la y=1025 după închiderea Gboard.")


def check(stage, size, rules, confirmation=0, *, initial=False, capture=False):
    # ui.snapshot() filtrează controalele dezactivate. Păstrăm aici și butonul inactiv.
    nodes = full_form(capture=capture)
    fields = [n for n in nodes if n["class"] == "android.widget.EditText"]
    require(len(fields) == 5, "Număr incorect de câmpuri.")
    for label, value in IDENTITY:
        field = ui.find(nodes, "EditText", label)
        require(field and field["text"] == ("" if initial else value),
                f"Câmp neconform — {label}")
    for label, length, action in (
        (form.PASSWORD, size, "Arată parola"),
        (form.CONFIRM, confirmation, "Arată confirmarea parolei"),
    ):
        field = ui.find(nodes, "EditText", label)
        require(field and field["password"] == "true"
                and field["text"] in {glyph * length for glyph in "•●*"},
                f"Mască sau lungime incorectă — {label}")
        require(ui.find(nodes, "ImageButton", action), f"Lipsește controlul — {action}")
    consent = ui.find(nodes, "CheckBox")
    require(consent and consent["checked"] == "false", "Acord absent sau bifat.")
    require(ui.find(nodes, "Button", "Organizez un eveniment"), "Rol inițial incorect.")

    labels = (LIMIT if size > 128 else LENGTH, CASE, DIGIT)
    expected = [(label, f"{label}, {status}") for label, status in zip(labels, rules)]
    actual = [(n["text"], n["content-desc"]) for n in nodes
              if n["class"] == "android.widget.TextView"
              and (n["text"] in (LENGTH, LIMIT, CASE, DIGIT)
                   or n["content-desc"].partition(",")[0] in (LENGTH, LIMIT, CASE, DIGIT))]
    require(sorted(actual) == sorted(expected), f"{stage} — reguli sau descrieri incorecte.")
    require((ui.find(nodes, "TextView", HINT) is None) == bool(rules),
            f"{stage} — vizibilitate incorectă a explicației inițiale.")
    enabled = not rules or rules == VALID
    button = ui.find(nodes, "Button", form.SUBMIT)
    require(button and button["enabled"] == str(enabled).lower()
            and (not enabled or button["clickable"] == "true"),
            f"{stage} — stare incorectă pentru „Creează contul”.")
    print(f"PASS M005 — {stage} — buton {'activ' if enabled else 'inactiv'}", flush=True)
    return nodes


def enter(nodes, label, value):
    require(re.fullmatch(r"[a-zA-Z0-9.@]+", value), "Date sintetice invalide.")
    ui.tap(nodes, "EditText", label)
    # Un focus nou poate redeschide Gboard chiar și cu tastatura fizică.
    focused = full_form()
    field = ui.find(focused, "EditText", label)
    require(ui.reachable(focused, field) and field["focused"] == "true" and not field["text"],
            f"Editor nepregătit — {label}")
    if label in (form.PASSWORD, form.CONFIRM):
        require(field["password"] == "true", "Editor nemascat.")
    subprocess.run(["adb", "-s", ui.SERIAL, "shell", "-T", "sh"],
                   input=f"input text {value}\n".encode("ascii"), check=True, timeout=15,
                   stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)


def type_secret(nodes, label, value):
    enter(nodes, label, value)
    sleep(2)


def edit(nodes, label, key, count=1):
    field = ui.find(nodes, "EditText", label)
    require(field and field["password"] == "true", "Editor protejat indisponibil.")
    if field["focused"] != "true":
        ui.tap(nodes, "EditText", label)
        focused = ui.find(full_form(), "EditText", label)
        require(focused and focused["focused"] == "true" and focused["password"] == "true",
                "Focus incorect la editare.")
    shell("input", "keyevent", "KEYCODE_MOVE_END", *([key] * count))
    if key != "KEYCODE_DEL":
        sleep(2)


def clear(nodes, count):
    edit(nodes, form.PASSWORD, "KEYCODE_DEL", count)
    return check("ștergere completă", 0, ())


def reference(path):
    form.open_form()
    nodes = check("formular gol", 0, (), initial=True)
    for label, value in IDENTITY:
        enter(nodes, label, value)
    letters = "".join(secrets.choice("abcdefghijklmnopqrstuvwxyz") for _ in range(10))
    type_secret(nodes, form.PASSWORD, letters[:1].upper() + letters[1:])
    shell("input", "swipe", "18", "270", "18", "700", "450")
    sleep(.6)
    nodes = check("10 litere fără cifră", 10, (MET, MET, MISSING), capture=True)
    layout.capture(path, 500, 1055)
    print("CAPTURE M005 — android.png 500×1055", flush=True)
    return clear(nodes, 10)


def exercise(nodes):
    password, confirm = form.PASSWORD, form.CONFIRM
    type_secret(nodes, password, "Aa1" + secrets.token_hex(2))
    nodes = check("7 caractere", 7, (MISSING, MET, MET))
    edit(nodes, password, "KEYCODE_X")
    nodes = check("7 → 8 caractere", 8, VALID)
    nodes = clear(nodes, 8)

    type_secret(nodes, password, "Aa1b" + secrets.token_hex(62))
    nodes = check("128 caractere", 128, VALID)
    edit(nodes, password, "KEYCODE_X")
    nodes = check("128 → 129 caractere", 129, (OVER, MET, MET))
    edit(nodes, password, "KEYCODE_DEL")
    nodes = check("129 → 128 caractere", 128, VALID)
    nodes = clear(nodes, 128)

    lower = "a1" + secrets.token_hex(3)
    for stage, value in (("fără majusculă", lower), ("fără minusculă", lower.upper())):
        type_secret(nodes, password, value)
        nodes = check(stage, 8, (MET, MISSING, MET))
        nodes = clear(nodes, 8)

    value = "Aa1b" + secrets.token_hex(2)
    type_secret(nodes, password, value)
    nodes = check("validă, confirmare goală", 8, VALID)
    type_secret(nodes, confirm, value)
    nodes = check("confirmare identică, reguli ascunse", 8, (), 8)
    edit(nodes, confirm, "KEYCODE_DEL")
    nodes = check("confirmare diferită, reguli vizibile", 8, VALID, 7)
    # Ultimul caracter inițial este hexazecimal, deci nu poate fi X sau x.
    edit(nodes, confirm, "KEYCODE_X")
    nodes = check("confirmare diferită de aceeași lungime", 8, VALID, 8)
    edit(nodes, password, "KEYCODE_DEL")
    check("parolă invalidă înainte de recreare", 7, (MISSING, MET, MET), 8)


def recreate():
    pid, instance = rotation.activity()
    try:
        shell("cmd", "uimode", "night", "yes")
        sleep(1.5)
        new_pid, new_instance = rotation.activity()
        require(pid == new_pid and instance != new_instance, "Recrearea nu a fost confirmată.")
        check("recreare, ambele parole golite și regulile ascunse", 0, ())
    finally:
        shell("cmd", "uimode", "night", "no")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("output", type=Path, help="Director pentru captura M005")
    out = parser.parse_args().output
    out.mkdir(parents=True, exist_ok=True)
    path = out / "android.png"
    require(not path.exists(), "android.png există deja. Alege un director nou.")
    form.preflight()
    require(shell("cmd", "uimode", "night").split()[-1] == "no", "Este necesară tema luminoasă.")
    try:
        nodes = reference(path)
        exercise(nodes)
        recreate()
    finally:
        shell("am", "force-stop", ui.PKG)
    print("PASS M005 — fără trimitere, acord nebifat.", flush=True)


if __name__ == "__main__":
    signal.signal(signal.SIGTERM, signal.default_int_handler)
    try:
        main()
    except (RuntimeError, rotation.Failure) as error:
        sys.exit(f"FAIL M005 — {error}")
    except (Exception, KeyboardInterrupt):
        sys.exit("FAIL M005 — test întrerupt sau infrastructură Android indisponibilă.")
