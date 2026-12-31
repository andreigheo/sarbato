#!/usr/bin/env python3
"""M034 localQa — link sintetic, formular nativ fără salvare sau trafic API."""
import argparse
from importlib.util import module_from_spec, spec_from_file_location
import os
from pathlib import Path
import re
import secrets
import shlex
import signal
import socket
import string
import struct
import subprocess
import sys
from time import sleep

sys.dont_write_bytecode = True
from android_profiles import _access, _layout as ui

spec = spec_from_file_location("preview", Path(__file__).with_name("android-magic-confirm.py"))
preview = module_from_spec(spec)
spec.loader.exec_module(preview)
link, local, rotation, require = preview.link, preview.local, preview.rotation, preview.require
privacy, windows, activity = preview.privacy, preview.windows, preview.layout.retry.pending.activity
roles, ime, SIZE = preview.tabs.roles, preview.tabs.ime, preview.SIZE
password = preview.load("password-layout")
MARKER = "M034_" + "aZ9-" * 9 + "QA"
URL = "http://127.0.0.1:3000/reset-password?token=" + MARKER
TITLE, BRAND, BACK = "Alege o parolă nouă", "Sarbato", "Înapoi"
FIRST, SECOND = "Parolă nouă", "Confirmă parola nouă"
EYES = {FIRST: "Arată parola", SECOND: "Arată confirmarea parolei"}
RULES = ("Minimum 8 caractere", "Litere mici și mari", "Cel puțin o cifră")
NOTE, SAVE = "După schimbare, te vei conecta din nou.", "Salvează parola nouă"
ORDER = (BACK, FIRST, EYES[FIRST], SECOND, EYES[SECOND], SAVE)
TEXTS = (TITLE, FIRST, *RULES, SECOND, NOTE)
EXPECTED = {*ORDER, BRAND, *("text:" + label for label in TEXTS)}
EMPTY, FILLED = (0, 0), (10, 10)
stage = "precondiții"


def foreground(original):
    require(windows.foreground() == link.TARGET and activity() == original,
            "VerificationLinkActivity nu mai este în prim-plan în aceeași instanță.")
    require(_access.get("system", "show_password") == "0", "Afișarea caracterelor nu este oprită.")


def frame(original, lengths, size=SIZE, *, tall=False, keyboard=False, revealed=None):
    foreground(original)
    nodes = ui.snapshot()
    scrolls = [n for n in nodes if n["class"] == "android.widget.ScrollView"]
    require(len(scrolls) == 1, "Zona de derulare M034 lipsește sau este ambiguă.")
    scroll = scrolls[0]
    rect = l, t, r, b = ui.bounds(scroll)
    require(0 <= l < r <= size[0] and 0 <= t < b < size[1] and (not tall or t > 0),
            f"Zonă sigură incorectă — {rect}.")
    if keyboard:
        require(0 < ime.ime_top() == b < 1025 - ime.TARGET, "Formular nealiniat la Gboard.")
    elif size == SIZE:
        require(b == 1025 and not 0 < ime.ime_top() < b, "Formular acoperit de tastatură.")
    eyes = {label.replace("Arată", "Ascunde") if field == revealed else label: label
            for field, label in EYES.items()}
    items, observed = {}, {}
    for n in nodes:
        kind = n["class"].split(".")[-1]
        text, desc = n["text"], n["content-desc"]
        require(all(MARKER not in value for value in n.values()), "Marker vizibil în interfață.")
        if kind == "EditText":
            require(desc in EYES, "Editor necunoscut.")
            length = lengths[(FIRST, SECOND).index(desc)]
            if desc == revealed:
                require(length == 0 and not text, "Dezvăluirea este permisă numai în editorul gol.")
            else:
                require(n["password"] == "true" and text in {glyph * length for glyph in "•●*"},
                        f"Mască sau lungime incorectă — {desc}.")
            key = desc
        elif kind == "ImageButton":
            require(not text and desc in {BACK, *eyes}, "Descriere incorectă a butonului grafic.")
            key = eyes.get(desc, desc)
        elif kind == "Button":
            require(text == SAVE and desc in ("", SAVE), "Acțiune necunoscută.")
            key = SAVE
        elif kind == "TextView":
            label = " ".join(text.split())
            require(label in TEXTS, "Text M034 neașteptat.")
            if label in RULES:
                status = "îndeplinită" if lengths[0] else "lipsește"
                require(desc == f"{label}, {status}", f"Descriere incorectă — {label}.")
            else:
                require(desc in ("", label), "Descriere text neașteptată.")
            key = "text:" + label
        elif kind == "ImageView" and desc == BRAND and not text:
            key = BRAND
        else:
            require(not text and not desc and n["clickable"] != "true", "Conținut M034 neașteptat.")
            continue
        require(key not in observed, f"Element duplicat — {key}.")
        observed[key] = ui.bounds(n)
        if not roles.inside(n, rect):
            continue
        if key in ORDER:
            x, y, right, bottom = observed[key]
            require(min(right - x, bottom - y) >= (60 if size == SIZE else 96),
                    f"Țintă sub 48 dp — {key} {observed[key]}.")
            if key != SAVE or lengths == FILLED:
                require(n["enabled"] == n["focusable"] == n["clickable"] == "true",
                        f"Control inactiv — {key}.")
        items[key] = n
    if size == SIZE and not keyboard:
        require(items.keys() == EXPECTED, f"Elemente lipsă sau tăiate — {sorted(EXPECTED - items.keys())}.")
    return scroll, items, observed


def hide_ime(original):
    foreground(original)
    if "mInputShown=true" in ime.shell("dumpsys", "input_method"):
        roles.key("BACK")
        foreground(original)
    ime.ime(False)


def clear_focus(original):
    # Tab mută focusul din editor pe un buton. Atingerea titlului revine în modul tactil.
    hide_ime(original)
    _, items, _ = frame(original, FILLED)
    if any(items[k]["focused"] == "true" for k in EYES):
        roles.key("TAB")
        hide_ime(original)
        _, items, _ = frame(original, FILLED)
    title = items["text:" + TITLE]
    require(title["clickable"] == "false", "Titlul nu este o zonă neutră.")
    local.tap(*center(title))
    sleep(.3)


def center(node):
    x, y, r, b = ui.bounds(node)
    return (x + r) // 2, (y + b) // 2


def secret():
    return (secrets.choice(string.ascii_uppercase) + secrets.choice(string.digits)
            + "".join(secrets.choice(string.ascii_lowercase) for _ in range(8)))


def type_focused(value):
    require(re.fullmatch(r"[A-Z][0-9][a-z]{8}", value), "Valoare sintetică incorectă.")
    subprocess.run(["adb", "-s", ui.SERIAL, "shell", "-T", "sh"],
                   input=f"input text {value}\n".encode("ascii"), check=True, timeout=15,
                   stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    sleep(1.8)


def fill(original):
    value = secret()
    lengths = EMPTY
    for field in EYES:
        _, items, _ = frame(original, lengths)
        roles.click(items[field])
        hide_ime(original)
        _, items, _ = frame(original, lengths)
        require(items[field]["focused"] == "true", f"Focus absent — {field}.")
        type_focused(value)
        lengths = (10, 0) if field == FIRST else FILLED
        hide_ime(original)
    clear_focus(original)


def png(size):
    data = ime.adb("exec-out", "screencap", "-p")
    require(data.startswith(b"\x89PNG\r\n\x1a\n") and struct.unpack(">II", data[16:24]) == size,
            "Format sau dimensiuni PNG incorecte.")
    return data


def capture(path, original, guard, check):
    before = check()
    link.quiet(guard)
    foreground(original)
    data = png(before[0])
    foreground(original)
    require(check() == before, "Geometrie sau focus schimbat la captură.")
    link.quiet(guard)
    with path.open("xb") as file:
        file.write(data)
    return before


def reference(out, original, guard):
    global stage
    stage = "completarea și mascarea celor două parole"
    fill(original)

    def checked():
        _, items, bounds = frame(original, FILLED)
        ime.ime(False)
        require(not any(items[key]["focused"] == "true" for key in ORDER),
                "Captură refuzată — control cu focus activ.")
        return SIZE, bounds

    stage = "android.png fără focus"
    initial = capture(out / "android.png", original, guard, checked)
    stage = "Setări și Înapoi"
    # excludeFromRecents — păstrăm taskul fără să retrimitem linkul prin VIEW.
    require("Status: ok" in ime.shell("am", "start", "-W", "-a", "android.settings.SETTINGS",
                                     "-p", "com.android.settings"), "Setările nu s-au deschis.")
    dump = local.shell("dumpsys", "activity", link.TARGET)
    require((windows.foreground() or "").startswith("com.android.settings/")
            and b"Local Activity " + original[1] + b" State:" in dump and b"mResumed=true" not in dump,
            "M034 nu a trecut în fundal.")
    roles.key("BACK")
    stage = "resumed.png în aceeași instanță"
    foreground(original)
    require(capture(out / "resumed.png", original, guard, checked) == initial,
            "Geometria M034 s-a schimbat după revenire.")


def run(out, check):
    global stage
    require(not os.getenv("ADB_TRACE") and ui.PKG == link.PKG == local.PKG == ime.PKG == "ro.sarbato.mobile.localqa"
            and ui.SERIAL == local.SERIAL == ime.SERIAL == windows.SERIAL == "emulator-5580"
            and re.fullmatch(r"[a-zA-Z0-9_-]{43}", MARKER), "Configurare localQa incorectă.")
    privacy.preflight()
    require(ui.display() == preview.tabs.BASE and not _access.bound(), "Profil inițial incorect.")
    link.qa.no_saved_session()
    out.mkdir(parents=True, exist_ok=True)
    with socket.create_server(("127.0.0.1", 0)) as guard, rotation.reverse(guard.getsockname()[1]), \
            password.setting("system", "show_password", "0"):
        try:
            stage = "ACTION_VIEW sintetic"
            link.launch("-a", "android.intent.action.VIEW", "-c", "android.intent.category.BROWSABLE",
                        "-p", link.PKG, "-d", shlex.quote(URL))
            original = activity()
            link.quiet(guard)
            stage = check
            if check == "reference":
                reference(out, original, guard)
            else:
                import android_new_password_checks as checks
                getattr(checks, check)(sys.modules[__name__], out, original, guard)
            link.quiet(guard)
            roles.key("BACK")
            require(b"mResumed=true" not in local.shell("dumpsys", "activity", link.TARGET),
                    "Înapoi nu a închis M034.")
        finally:
            local.shell("am", "force-stop", link.PKG)
            link.quiet(guard)
    privacy.offline()
    link.qa.no_saved_session()
    require(ui.display() == preview.tabs.BASE and not _access.bound(), "Profil sau TalkBack nerestaurat.")
    print(f"PASS M034 — {check}, zero conexiuni API, fără sesiune.")


if __name__ == "__main__":
    signal.signal(signal.SIGTERM, signal.default_int_handler)
    parser = argparse.ArgumentParser(description=__doc__, allow_abbrev=False)
    parser.add_argument("out", type=Path)
    parser.add_argument("--check", choices=("reference", "layout", "accessibility", "ime"), required=True)
    args = parser.parse_args()
    try:
        run(args.out, args.check)
    except (RuntimeError, privacy.Failure, rotation.Failure, local.VerificationError) as error:
        sys.exit(f"FAIL M034 — {stage} — {error}")
    except (Exception, KeyboardInterrupt) as error:
        sys.exit(f"FAIL M034 — {stage} — {type(error).__name__}")
