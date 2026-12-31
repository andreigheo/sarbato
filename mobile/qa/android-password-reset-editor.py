#!/usr/bin/env python3
"""M034 localQa — limite, potrivire, remascare și recreare, fără POST sau capturi."""
from importlib.util import module_from_spec, spec_from_file_location
import os
from pathlib import Path
import re
import secrets
import shlex
import signal
import socket
import subprocess
import sys
from time import monotonic, sleep

sys.dont_write_bytecode = True
spec = spec_from_file_location("new_password", Path(__file__).with_name("android-new-password.py"))
p = module_from_spec(spec)
spec.loader.exec_module(p)
wait_focus = p.preview.load("login-keyboard-submit").wait_focus
ui, link, fields = p.ui, p.link, (p.FIRST, p.SECOND)
LIMIT, MISMATCH = "Maximum 128 de caractere", "Parolele nu coincid."
stage = "precondiții"


class Failure(Exception):
    """Doar explicații fixe, fără valori din editoare sau din arbore."""


def check(ok, reason):
    if not ok:
        raise Failure(reason)


def inspect(original, values, shown=0):
    p.foreground(original)
    nodes = ui.snapshot()
    editors = [n for n in nodes if n["class"] == "android.widget.EditText"]
    check([n["content-desc"] for n in editors] == list(fields), "Editoare incorecte.")
    eyes = []
    for i, (editor, value) in enumerate(zip(editors, values)):
        visible = i < shown
        expected = {value} if visible else {glyph * len(value) for glyph in "•●*"}
        check(editor["password"] == ("false" if visible else "true") and editor["text"] in expected,
              "Afișare, mască sau lungime incorectă la " + fields[i] + ".")
        label = p.EYES[fields[i]]
        eye = p.privacy.control(nodes, "ImageButton", label.replace("Arată", "Ascunde") if visible else label)
        check(ui.bounds(eye)[1] >= ui.bounds(editor)[1] and ui.bounds(eye)[3] <= ui.bounds(editor)[3],
              "Ochiul nu aparține rândului așteptat.")
        eyes.append(eye)

    first, second = values
    valid = (8 <= len(first) <= 128, first != first.lower() and first != first.upper(),
             any(c.isdigit() for c in first))
    labels = (LIMIT if len(first) > 128 else p.RULES[0], *p.RULES[1:])
    texts = [n for n in nodes if n["class"] == "android.widget.TextView"]
    rules = [(n["text"], n["content-desc"]) for n in texts if n["text"] in (*p.RULES, LIMIT)]
    check(rules == [(label, label + (", îndeplinită" if met else ", lipsește"))
                    for label, met in zip(labels, valid)], "Reguli sau descrieri incorecte.")
    issues = [n for n in texts if n["text"] == MISMATCH]
    check(len(issues) == int(bool(second) and first != second), "Eroare de nepotrivire absentă sau reziduală.")
    if issues:
        check(ui.bounds(editors[1])[3] <= ui.bounds(issues[0])[1]
              and p.roles.inside(issues[0], ui.bounds(ui.find(nodes, "ScrollView"))),
              "Mesajul de nepotrivire nu este vizibil integral sub confirmare.")
    enabled = all(valid) and first == second
    button = ui.find(nodes, "Button", p.SAVE)
    check(button and button["enabled"] == str(enabled).lower()
          and (not enabled or button["clickable"] == "true"), "Stare incorectă la salvare.")
    return editors, eyes


def edit(original, values, editors, index, value):
    if editors[index]["focused"] != "true":
        p.roles.click(editors[index])
        if 0 < p.ime.ime_top() < 1025:
            p.hide_ime(original)
        editors, _ = inspect(original, values)
    check(editors[index]["focused"] == editors[index]["password"] == "true", "Editor protejat fără focus.")
    p.foreground(original)
    # Modificăm doar sufixul. Datele ajung la adb prin stdin, fără Enter sau clipboard.
    old = values[index]
    start = len(os.path.commonprefix((old, value)))
    ui.shell("input", "keyevent", "KEYCODE_MOVE_END", *(["KEYCODE_DEL"] * (len(old) - start)))
    if value[start:]:
        check(re.fullmatch(r"[a-zA-Z0-9]{1,129}", value), "Date sintetice neconforme.")
        subprocess.run(["adb", "-s", ui.SERIAL, "shell", "-T", "sh"], check=True, timeout=20,
                       input=f"input text {value[start:]}\n".encode("ascii"),
                       stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    values[index] = value
    return inspect(original, values)


def exercise(original, guard):
    global stage
    values = ["", ""]
    editors, _ = inspect(original, values)
    base = p.secret()[:8]
    long = base + secrets.token_hex(60)
    for name, value in (("fără majusculă", base.lower()), ("fără minusculă", base.upper()),
                        ("fără cifră", base[0] + base[-1] + base[2:]), ("7", base[:7]), ("8", base),
                        ("128", long), ("129", long + "x"), ("129 → 128", long), ("128 → 8", base)):
        for index, field in enumerate(fields):
            stage = name + " — " + field
            editors, _ = edit(original, values, editors, index, value)
        link.quiet(guard)

    # Două valori valide de aceeași lungime, diferite numai prin ultima literă.
    stage = "invalidare la editarea confirmării"
    other = base[:-1] + ("x" if base[-1] != "x" else "y")
    editors, _ = edit(original, values, editors, 1, other)
    stage = "corectarea confirmării"
    _, eyes = edit(original, values, editors, 1, base)
    for i, field in enumerate(fields):
        stage = "dezvăluire — " + field
        p.roles.click(eyes[i])
        _, eyes = inspect(original, values, shown=i + 1)

    stage = "pierderea focusului ferestrei fără onPause"
    try:
        ui.shell("cmd", "statusbar", "expand-notifications")
        wait_focus("NotificationShade")
        check(p.activity() == original, "Activitatea nu a rămas activă sub panou.")
    finally:
        ui.shell("cmd", "statusbar", "collapse")
    wait_focus(link.TARGET)
    stage = "remascarea ambelor parole înainte de orice atingere"
    inspect(original, values)
    link.quiet(guard)


def wait_recreated(previous, night):
    deadline = monotonic() + 8
    while monotonic() < deadline:
        sleep(.2)
        try:
            current = p.activity()
        except p.preview.layout.retry.pending.rotation.Failure:
            continue
        if current == previous or p._access.night() != night:
            continue
        check(current[0] == previous[0], "Procesul s-a schimbat la recreare.")
        wait_focus(link.TARGET)
        inspect(current, ("", ""))
        return current
    raise Failure("Nu s-a confirmat recrearea activității.")


def run():
    global stage
    check(not os.getenv("ADB_TRACE") and ui.PKG == link.PKG == p.local.PKG == "ro.sarbato.mobile.localqa"
          and ui.SERIAL == p.local.SERIAL == p.ime.SERIAL == p.windows.SERIAL == "emulator-5580"
          and p.URL == "http://127.0.0.1:3000/reset-password?token=M034_" + "aZ9-" * 9 + "QA",
          "Configurație localQa sau marker sintetic incorect.")
    p.privacy.preflight()
    base = p.preview.tabs.BASE
    check(ui.display() == base and not p._access.bound(), "Profil inițial incorect.")
    link.qa.no_saved_session()
    with socket.create_server(("127.0.0.1", 0)) as guard, p.rotation.reverse(guard.getsockname()[1]), \
            p.password.setting("system", "show_password", "0"):
        try:
            stage = "ACTION_VIEW sintetic"
            link.launch("-a", "android.intent.action.VIEW", "-c", "android.intent.category.BROWSABLE",
                        "-p", link.PKG, "-d", shlex.quote(p.URL))
            wait_focus(link.TARGET)
            original = p.activity()
            link.quiet(guard)
            exercise(original, guard)
            stage = "golire la recreare în tema întunecată"
            try:
                ui.shell("cmd", "uimode", "night", "yes")
                dark = wait_recreated(original, "yes")
            finally:
                ui.shell("cmd", "uimode", "night", base[3])
            stage = "revenire la tema inițială"
            wait_recreated(dark, base[3])
        finally:
            p.local.shell("am", "force-stop", link.PKG)
            link.quiet(guard)
    p.privacy.offline()
    link.qa.no_saved_session()
    check(ui.display() == base, "Profil inițial nerestaurat.")
    print("PASS M034 — 7/8/128/129, reguli, potrivire și corectare, ambii ochi, "
          "remascare la pierderea focusului, golire la recreare, zero conexiuni API.")


if __name__ == "__main__":
    if len(sys.argv) != 1:
        sys.exit("Utilizare — python3 -B mobile/qa/android-password-reset-editor.py")
    signal.signal(signal.SIGTERM, signal.default_int_handler)
    try:
        run()
    except Failure as error:
        sys.exit(f"FAIL M034 — {stage} — {error}")
    except (Exception, KeyboardInterrupt) as error:
        sys.exit(f"FAIL M034 — {stage} — {type(error).__name__}")
