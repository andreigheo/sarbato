#!/usr/bin/env python3
"""M055 · Gboard Search, Tab to Clear and edit without resubmitting. No screenshots."""
from importlib.util import module_from_spec, spec_from_file_location
import json
from pathlib import Path
import re
import signal
import sys
import traceback

sys.dont_write_bytecode = True


def load(name):
    spec = spec_from_file_location(name, Path(__file__).with_name(f"android-{name}.py"))
    module = module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


s = load("search-multi")
keyboard = load("login-keyboard-profiles")
c, w, qa, require = s.c, s.w, s.qa, s.require
ime, access = keyboard.ime, keyboard.access
PROFILE = ("500x1055", "200", "1.0", "no", False)


def profile():
    require(ime.SERIAL == c.local.SERIAL == "emulator-5580"
            and ime.PKG == c.local.PKG == "ro.sarbato.mobile.localqa"
            and s.ui.display() == PROFILE and not access.bound()
            and access.get("secure", "default_input_method").startswith(keyboard.layout.GBOARD),
            "M055 — profil, aplicație locală sau Gboard incorect.")
    return access.get("secure", ime.SETTING)


def editor(value, full):
    nodes = ime.focused(value, full)
    edge = ime.ime_top()
    state = ime.ime(True)
    # Only the current localQa editor can authorize a tap on the action key.
    options = next((re.match(r"(0x[\da-fA-F]+|\d+)", block)
                    for block in state.split("imeOptions=")[1:]
                    if re.search(r"\bpackageName=" + re.escape(ime.PKG) + r"(?:\s|$)", block)), None)
    require(keyboard.layout.GBOARD in state and options and int(options[1], 0) & 255 == 3,
            "M055 — acțiunea Gboard nu este Căutare.")
    require(ime.bottom(nodes) == edge and abs(full - edge - 355) <= 5,
            "M055 — Gboard nu este andocat la dimensiunile profilului.")
    if value:
        require(ime.reachable(nodes, ime.find(nodes, "Button", s.CLEAR)), "Ștergerea este acoperită.")
    c.note("editor", length=len(value), top=edge, action="search", bounds=ime.bounds(ime.find(nodes, "EditText")))


def hidden(full):
    for _ in range(24):
        if not 0 < ime.ime_top() < s.HEIGHT and "mInputShown=false" in ime.shell("dumpsys", "input_method"):
            break
        c.sleep(.2)
    else:
        raise AssertionError("M055 — tastatura a rămas deschisă.")
    # A pending show can complete after focus left the editor.
    nodes = ime.snapshot()
    ime.ime(False)
    require(not 0 < ime.ime_top() < s.HEIGHT and ime.bottom(nodes) == full,
            "M055 — Gboard a reapărut sau a rămas spațiu ocupat.")
    return nodes


def key(full, x, offset):
    # Docked QWERTY at 500 × 1055, measured from the bottom of the app before IME.
    # Never inspect or save the suggestion strip, clipboard or keyboard window.
    ime.shell("input", "tap", str(x), str(full - offset))


def exercise_keyboard(base, initial):
    field, = c.rotation.fields(initial)
    full = ime.bottom([n.attrib for n in initial])
    activity = c.rotation.activity()
    require(1020 <= full <= 1030 and not field.get("text") and s.TERM == "RitmQA",
            "M055 — editorul inițial sau termenul sintetic s-a schimbat.")
    with s._relay(c, qa) as listener:
        c.step("M055 · introducere direct pe Gboard și apăsarea lupei")
        c.rotation.tap(s.enabled(field))
        ime.wait_for_ime(full)
        editor("", full)
        keys = {"r": (174, 261), "i": (373, 261), "t": (224, 261), "m": (397, 115),
                "q": (28, 261), "a": (53, 188)}
        for letter in s.TERM:
            if letter.isupper():
                key(full, 40, 115)  # Shift
            key(full, *keys[letter.lower()])
        editor(s.TERM, full)
        s.unsubmitted(s.TERM)
        qa.actions.quiet(listener)
        key(full, 460, 36)
        qa.actions.exchange(listener, "GET", base[1:] + "/search?q=" + s.TERM, 200)
        qa.actions.exchange(listener, "GET", "documents?workspaceId=" + base.split("/")[-1] + "&search=" + s.TERM, 200)
        nodes, rows = s.results()
        hidden(full)
        qa.actions.quiet(listener)
        c.note("submitted", searches=1, documentReads=1, results=len(rows), keyboard=False)

        for edit in (False, True):
            c.step("M055 · Tab la Șterge " + ("după editare" if edit else "cu rezultate"))
            field, = c.rotation.fields(nodes)
            c.rotation.tap(s.enabled(field))
            ime.wait_for_ime(full)
            editor(s.TERM, full)
            value = s.TERM
            if edit:
                # The middle of this wide field is past the end of the short term.
                key(full, 460, 115)  # Gboard backspace
                value = s.TERM[:-1]
                editor(value, full)
                s.unsubmitted(value)
            qa.actions.quiet(listener)
            ime.shell("input", "keyevent", "KEYCODE_TAB")
            current = hidden(full)
            clear = ime.find(current, "Button", s.CLEAR)
            field = ime.find(current, "EditText", value)
            require(ime.reachable(current, clear) and clear["focused"] == "true"
                    and field and field["focused"] == "false"
                    and c.rotation.activity() == activity, "M055 — Tab nu a mutat focalizarea pe Șterge.")
            if edit:
                s.unsubmitted(value)
            else:
                nodes, _ = s.results()
            qa.actions.quiet(listener)
            c.note("tab", edited=edit, focused="clear", keyboard=False, automaticRequests=0,
                   bounds=ime.bounds(clear))

        ime.shell("input", "keyevent", "KEYCODE_ENTER")
        cleared = w.wait_page("Căutare", "Caută")
        field, = c.rotation.fields(cleared)
        require(not field.get("text") and not any(n.get("content-desc") == s.CLEAR or
                n.get("text") in (s.EMPTY, *s.GROUPS, *s.GROUPS.values()) for n in cleared),
                "M055 — ștergerea a păstrat termenul sau rezultate.")
        hidden(full)
        qa.actions.quiet(listener)


def exercise(owner):
    c.step("M055 · conferință privată și trei rezultate sintetice")
    c.sign_in()
    base, expected, routes, _ = s.fixture(owner)
    initial = s.audit(owner, base, expected, routes)
    w.restore()
    w.enter_more()
    c.click(s.FIELD)
    page = w.wait_page("Căutare", "Caută")
    saved = profile()
    require(saved == "0", "M055 — setare inițială IME diferită.")
    try:
        access.put("secure", ime.SETTING, "1")
        exercise_keyboard(base, page)
    finally:
        access.put("secure", ime.SETTING, saved)
        require(profile() == saved, "M055 — setarea Gboard nu a fost restaurată.")
    c.back()
    w.more()
    require(s.audit(owner, base, expected, routes) == initial, "M055 — date modificate.")
    c.click("Schimbă evenimentul")
    w.wait_page("Evenimentele mele", c.TITLE)
    c.click("Deconectare")
    s.runner.login.welcome()
    s.runner.login.qa.no_saved_session()
    c.note("verified", cleared=True, restored=True, unchanged=True, logout=True)


if __name__ == "__main__":
    if len(sys.argv) != 2:
        sys.exit("android-search-keyboard.py OUTPUT")
    c.target = Path(sys.argv[1])
    c.target.mkdir(mode=0o700, parents=True, exist_ok=False)
    signal.signal(signal.SIGTERM, lambda *_: sys.exit(143))
    try:
        s.runner.run(exercise, s.HEIGHT)
        print("PASS M055 · Gboard, căutare, Tab la Șterge și editare fără retrimitere.")
    except (Exception, SystemExit, KeyboardInterrupt) as exc:
        frames = [(Path(f.filename).name, f.lineno) for f in traceback.extract_tb(exc.__traceback__)]
        c.note("failure", error=type(exc).__name__, frames=frames)
        print("FAIL M055", c.stage, type(exc).__name__, frames, flush=True)
        sys.exit(1)
    finally:
        (c.target / "audit.json").write_text(json.dumps(c.diagnostics, ensure_ascii=False, indent=2), encoding="utf-8")
