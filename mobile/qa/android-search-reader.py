#!/usr/bin/env python3
"""M055 · căutare activă, Tab și TalkBack pe cele trei rezultate sintetice."""
from importlib.util import module_from_spec, spec_from_file_location
import json
from pathlib import Path
import re
import signal
import sys
import traceback

sys.dont_write_bytecode = True
from PIL import Image, ImageChops
from android_generation_reader import hierarchy
from android_profiles import _access, talkback

spec = spec_from_file_location("search_multi", Path(__file__).with_name("android-search-multi.py"))
s = module_from_spec(spec)
spec.loader.exec_module(s)
c, w, ui, require = s.c, s.w, s.ui, s.require
BASE = ("500x1055", "200", "1.0", "no", False)
BACK = "Înapoi"
DETAILS = {s.TASK: "De făcut", s.EVENT: "Întâlnire", s.GUEST: "Participant"}
KINDS = ("ImageButton", "EditText", "Button", "LinearLayout", "LinearLayout", "LinearLayout")


def guard():
    require(ui.SERIAL == _access.SERIAL == c.local.SERIAL == "emulator-5580"
            and ui.PKG == _access.PKG == c.local.PKG == "ro.sarbato.mobile.localqa"
            and ui.display() == BASE, "Profil localQa diferit de 500 × 1055.")
    package = _access.TALKBACK.split("/")[0]
    require("package:" + package in _access.shell("pm", "list", "packages", package).splitlines(),
            "TalkBack nu este instalat.")
    original = _access.save_settings()
    settings = original[0]
    require(not _access.bound() and settings["secure", _access.SERVICES] in ("", "null")
            and all(settings["secure", key] in ("0", "null") for key in (_access.TOUCH, _access.ENABLED)),
            "Servicii de accesibilitate deja configurate.")
    return original


def labels():
    require(not _access.bound(), "Inspecția arborelui ar suspenda TalkBack.")
    nodes, rows = s.results()
    allowed = {"", BACK, "Căutare", s.FIELD, s.CLEAR, "×", s.TERM, *s.GROUPS, *DETAILS, *DETAILS.values()}
    require(all(node.get(key, "").strip() in allowed for node in nodes for key in ("text", "content-desc", "hint")),
            "Conținut nesintetic sau comandă neașteptată. Captură oprită.")
    field, = c.rotation.fields(nodes)
    back, = [node for node in nodes if node.get("content-desc") == BACK]
    clear, = [node for node in nodes if node.get("content-desc") == s.CLEAR]
    require(field.get("hint", "") in ("", s.FIELD) and field.get("content-desc", "") in ("", s.FIELD)
            and field.get("password") != "true" and clear.get("text") == "×", "Etichetă de căutare incorectă.")
    # Keep the actual result ranking. A single clickable row must contain its own title and subtitle.
    ordered = sorted(rows, key=lambda key: ui.bounds(rows[key].attrib)[1])
    controls = [back, field, clear, *(rows[key] for key in ordered)]
    require([n for n in nodes if n.get("clickable") == "true"] == controls
            and tuple(n.get("class").split(".")[-1] for n in controls) == KINDS,
            "Ordine, tip sau număr de comenzi incorect.")
    for key in ordered:
        require([n.get("text") for n in rows[key].iter("node") if n.get("text")] == [key, DETAILS[key]],
                "Titlu sau tip incorect în rezultatul căutării.")
    scroll, = [n for n in nodes if n.get("class") == "android.widget.ScrollView"]
    left, top, right, bottom = ui.bounds(scroll.attrib)
    boxes = {}
    for label, node in zip((BACK, s.FIELD, s.CLEAR, *ordered), controls):
        s.enabled(node)
        rect = x, y, end, stop = ui.bounds(node.attrib)
        require(node.get("focusable") == "true" and left <= x < end <= right and top <= y < stop <= bottom
                and all(end <= x1 or x2 <= x or stop <= y1 or y2 <= y for x1, y1, x2, y2 in boxes.values()),
                "Țintă fără focus, suprapusă sau decupată.")
        boxes[label] = rect
    require(boxes[s.FIELD][2] <= boxes[s.CLEAR][0], "Ștergerea acoperă termenul căutat.")
    c.note("search-controls", targets=boxes, order=list(boxes), hintExposed=field.get("hint") == s.FIELD)
    return boxes


def focus(reader):
    # No UI Automator in the TalkBack session. Only clickable layouts are result rows.
    controls = [(kind, state) for kind, flags, state in hierarchy(reader)
                if flags[1:2] == "F" and "C" in flags]
    kinds = tuple(kind for kind, _ in controls)
    if kinds != KINDS:
        c.note("unexpected-controls", roles=kinds)
    require(kinds == KINDS, "Ierarhia căutării s-a schimbat.")
    return [i for i, (_, state) in enumerate(controls) if state[1:2] == "F"]


def ime_visible(reader):
    frame = re.search(rf"type=ime frame=\[0,(\d+)\]\[500,{s.HEIGHT}\].*?visible=true",
                      reader.shell("dumpsys", "window"))
    return bool(frame and 0 < int(frame[1]) < s.HEIGHT)


def green(path):
    with Image.open(path) as image:
        red, channel, blue = image.convert("RGB").split()
    return ImageChops.subtract(channel, ImageChops.lighter(red, blue)).point(lambda n: 255 if n > 45 else 0)


def trace():
    original = guard()
    activity = c.rotation.activity()
    targets = labels()
    c.capture("M055-reader-before", s.HEIGHT)
    baseline = green(c.target / "M055-reader-before.png")
    mismatches = []
    try:
        with talkback() as reader:
            initial = focus(reader)
            c.note("initial-focus", observed=initial, pronunciationVerified=False)
            require(initial in ([], [0]), "Focus inițial în mijlocul căutării.")
            for index, (label, box) in enumerate(targets.items()):
                if index or not initial:
                    reader.tab()
                observed = focus(reader)
                c.note("native-focus", expected=index, observed=observed, control=label)
                require(observed == [index], "Ordine Tab incorectă în căutare.")
                if label == s.FIELD:
                    for _ in range(12):
                        if ime_visible(reader):
                            break
                        c.sleep(.25)
                visible = ime_visible(reader)
                c.note("reader-keyboard", control=label, visible=visible,
                       requested="mInputShown=true" in reader.shell("dumpsys", "input_method"))
                if visible:
                    require(label == s.FIELD, "Tastatură neașteptată în lista de rezultate.")
                    reader.shell("input", "keyevent", "KEYCODE_BACK")
                    c.sleep(.8)
                    require(not ime_visible(reader) and focus(reader) == observed, "Închiderea a mutat focalizarea.")
                reader.check()
                path = c.target / f"M055-reader-tab-{index:02d}.png"
                ui.capture(path, 500, s.HEIGHT)
                reader.check()
                mask = ImageChops.subtract(green(path), baseline)
                ring = mask.getbbox()
                c.note("reader-focus", control=label, expected=box, outline=ring, png=path.name)
                if not ring or not all(abs(a - b) <= 5 for a, b in zip(ring, box)):
                    mismatches.append(label)
                    continue
                x, y, right, bottom = ring
                if (mask.histogram()[255] < 2 * (right - x + bottom - y)
                        or mask.crop((x+9, y+9, right-9, bottom-9)).getbbox()):
                    mismatches.append(label)
            c.note("outline-check", mismatches=mismatches)
    finally:
        require(not _access.bound() and _access.save_settings() == original and ui.display() == BASE,
                "Setările de accesibilitate sau profilul nu au revenit la starea inițială.")
    require(c.rotation.activity() == activity and labels() == targets, "Termen, rezultate sau comenzi schimbate.")
    require(not mismatches, "Contur TalkBack absent, incomplet sau deplasat.")


def exercise(owner):
    c.step("M055 · conferință privată cu trei rezultate sintetice")
    c.sign_in()
    base, expected, routes, _ = s.fixture(owner)
    initial = s.audit(owner, base, expected, routes)
    w.restore()
    w.enter_more()
    c.click(s.FIELD)
    w.wait_page("Căutare", "Caută")
    c.fill(s.FIELD, s.TERM)
    c.click("Caută")
    c.step("M055 · parcurgere Tab cu TalkBack fără activarea rezultatelor")
    trace()
    c.back()
    w.more()
    require(s.audit(owner, base, expected, routes) == initial, "Căutarea a modificat datele.")
    c.click("Schimbă evenimentul")
    w.wait_page("Evenimentele mele", c.TITLE)
    c.click("Deconectare")
    s.runner.login.welcome()
    s.runner.login.qa.no_saved_session()
    c.note("verified", results=3, controls=6, unchanged=True, logout=True)


if __name__ == "__main__":
    if len(sys.argv) != 2:
        sys.exit("android-search-reader.py OUTPUT")
    c.target = Path(sys.argv[1])
    c.target.mkdir(mode=0o700, parents=True, exist_ok=False)
    signal.signal(signal.SIGTERM, lambda *_: sys.exit(143))
    try:
        original = guard()
        s.runner.run(exercise, s.HEIGHT)
        require(guard() == original, "Setări finale de accesibilitate diferite.")
        print("PASS M055 · TalkBack și Tab pe șase comenzi, rezultate și date păstrate.")
    except (Exception, SystemExit, KeyboardInterrupt) as exc:
        frames = [(Path(f.filename).name, f.lineno) for f in traceback.extract_tb(exc.__traceback__)]
        c.note("failure", error=type(exc).__name__, frames=frames)
        print("FAIL M055", c.stage, type(exc).__name__, frames, flush=True)
        sys.exit(1)
    finally:
        (c.target / "audit.json").write_text(json.dumps(c.diagnostics, ensure_ascii=False, indent=2), encoding="utf-8")
