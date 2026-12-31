#!/usr/bin/env python3
"""M055 · rotate an unsubmitted search with the cursor inside the term and Gboard open."""
from importlib.util import module_from_spec, spec_from_file_location
import json
from pathlib import Path
import signal
import sys
from time import monotonic
import traceback

sys.dont_write_bytecode = True
spec = spec_from_file_location("keyboard", Path(__file__).with_name("android-search-keyboard.py"))
k = module_from_spec(spec)
spec.loader.exec_module(k)
s, ime, access = k.s, k.ime, k.access
c, w, qa, require = s.c, s.w, s.qa, s.require
PORTRAIT = (500, s.HEIGHT)
MIDDLE = len(s.TERM) // 2
MARKED = s.TERM[:MIDDLE] + "x" + s.TERM[MIDDLE:]


def editor(size, value):
    # Never store keyboard suggestions, screenshots, dumps or the contents of the editor.
    # The submit button can be below the scroll viewport in landscape.
    width, height = size
    deadline = monotonic() + 10
    while True:
        nodes = c.rotation.snapshot()
        fields = c.rotation.fields(nodes)
        edge = k.keyboard.keyboard_top(size)
        state = ime.shell("dumpsys", "input_method")
        requested = "mInputShown=true" in state
        focused = len(fields) == 1 and fields[0].get("focused") == "true"
        if focused and requested and 0 < edge < height - ime.TARGET:
            break
        if monotonic() >= deadline:
            c.note("editor-unavailable", size=size, focused=focused, requested=requested, top=edge,
                   retained=len(fields) == 1 and fields[0].get("text") == value)
            raise AssertionError("M055 — focalizare sau tastatură pierdută la rotire.")
        c.sleep(.2)
    field, = fields
    clear, = [n for n in nodes if n.get("content-desc") == s.CLEAR]
    scroll, = [n for n in nodes if n.get("class") == "android.widget.ScrollView"]
    left, top, right, bottom = ime.bounds(scroll.attrib)
    require(k.keyboard.layout.GBOARD in state and 0 <= top < bottom == edge and 0 <= left < right <= width,
            "M055 — tastatura nu este andocată la marginea zonei vizibile.")
    for control in (field, clear):
        x, y, end, stop = ime.bounds(s.enabled(control, width, height).attrib)
        require(left <= x < end <= right and top <= y < stop <= bottom,
                "M055 — editorul sau ștergerea este acoperită.")
    allowed = {"", "Înapoi", "Căutare", "Caută", s.FIELD, s.CLEAR, "×", value}
    actual = field.get("text", "")
    c.note("editor", size=size, focused=True, keyboardTop=edge, bounds=ime.bounds(field.attrib),
           retained=actual == value, markerIndex=actual.find("x") if value == MARKED else None)
    require(actual == value and all(n.get(key, "").strip() in allowed for n in nodes
                                   for key in ("text", "content-desc", "hint")),
            "M055 — cursor, termen sau rezultate neașteptate.")


def check_cursor(size, activity, listener):
    # Do not tap or reposition the cursor after recreation. Inserting a character
    # distinguishes a genuine middle caret from a selection or a reset to the end.
    editor(size, s.TERM)
    ime.shell("input", "keyevent", "KEYCODE_X")
    editor(size, MARKED)
    ime.shell("input", "keyevent", "KEYCODE_DEL")
    editor(size, s.TERM)
    require(c.rotation.activity() == activity, "M055 — editor recreat în timpul inserției.")
    qa.actions.quiet(listener)
    c.note("cursor", size=size, insertion=MIDDLE, undone=True, searches=0)


def rotate(base, nodes):
    field, = c.rotation.fields(nodes)
    full = ime.bottom([n.attrib for n in nodes])
    require(not field.get("text") and 0 < MIDDLE < len(s.TERM), "M055 — editor inițial diferit.")
    with s._relay(c, qa) as listener:
        activity = c.rotation.activity()
        c.step("M055 · Gboard și cursor la mijlocul termenului netrimis")
        c.rotation.tap(s.enabled(field))
        ime.wait_for_ime(full)
        k.editor("", full)
        ime.shell("input", "text", s.TERM)
        s.unsubmitted(s.TERM)
        ime.shell("input", "keyevent", "KEYCODE_MOVE_HOME", *(["KEYCODE_DPAD_RIGHT"] * MIDDLE))
        check_cursor(PORTRAIT, activity, listener)
        for size in (PORTRAIT[::-1], PORTRAIT):
            name = f"{size[0]}x{size[1]}"
            c.step("M055 · rotire la " + name + " cu Gboard deschis")
            activity = s._turn(c, activity, name)
            # Only revalidate account and event access. Never forward a search.
            for path in ("workspaces", "me", base[1:] + "/bootstrap"):
                qa.actions.exchange(listener, "GET", path, 200)
            qa.actions.quiet(listener)
            check_cursor(size, activity, listener)

        c.step("M055 · Înapoi închide doar Gboard")
        c.back()
        k.hidden(full)
        s.unsubmitted(s.TERM)
        require(c.rotation.activity() == activity, "M055 — activitate schimbată la închiderea Gboard.")
        qa.actions.quiet(listener)


def exercise(owner):
    c.step("M055 · conferință privată fără invitații")
    c.sign_in()
    base, grants = w.prepare(owner, dated=True)
    require("planning.read" in grants, "M055 — lipsește accesul la căutare.")
    w.restore()
    w.enter_more()
    c.click(s.FIELD)
    page = w.wait_page("Căutare", "Caută")
    saved = k.profile()
    require(saved == "0", "M055 — profil inițial de tastatură diferit.")
    try:
        access.put("secure", ime.SETTING, "1")
        rotate(base, page)
    finally:
        try:
            if s.ui.display()[0] != k.PROFILE[0]:
                s.ui.shell("wm", "size", k.PROFILE[0])
                c.sleep(2)
        finally:
            access.put("secure", ime.SETTING, saved)
            require(k.profile() == saved, "M055 — profil sau setare de tastatură nerestaurată.")
            c.note("restored", profile=True, keyboardSetting=True)
    c.back()
    w.more()
    w.assert_empty(owner, base)
    c.click("Schimbă evenimentul")
    w.wait_page("Evenimentele mele", c.TITLE)
    c.click("Deconectare")
    s.runner.login.welcome()
    s.runner.login.qa.no_saved_session()
    c.note("verified", rotations=2, cursor=MIDDLE, searches=0, logout=True)


if __name__ == "__main__":
    if len(sys.argv) != 2:
        sys.exit("android-search-rotate-ime.py OUTPUT")
    c.target = Path(sys.argv[1])
    c.target.mkdir(mode=0o700, parents=True, exist_ok=False)
    signal.signal(signal.SIGTERM, lambda *_: sys.exit(143))
    try:
        s.runner.run(exercise, s.HEIGHT)
        print("PASS M055 · Gboard, focalizare și cursor păstrate la două rotiri fără căutare.")
    except (Exception, SystemExit, KeyboardInterrupt) as exc:
        frames = [(Path(f.filename).name, f.lineno) for f in traceback.extract_tb(exc.__traceback__)]
        c.note("failure", error=type(exc).__name__, frames=frames)
        print("FAIL M055", c.stage, type(exc).__name__, frames, flush=True)
        sys.exit(1)
    finally:
        (c.target / "audit.json").write_text(json.dumps(c.diagnostics, ensure_ascii=False, indent=2), encoding="utf-8")
