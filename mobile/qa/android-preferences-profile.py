"""M013 · inspect controls while the wedding draft is still unsaved."""
from importlib.util import module_from_spec, spec_from_file_location
import json
from pathlib import Path
import re
import signal
import sys
import traceback

from android_event_identity_profiles import BACK, BASE, SAVE, _swipe
from android_profiles import _access, _layout as ui, profile, talkback

spec = spec_from_file_location("preferences", Path(__file__).with_name("android-setup-preferences.py"))
p = module_from_spec(spec)
spec.loader.exec_module(p)
c, qa, require = p.c, p.qa, p.require
MORE = "Alte detalii"
ORDER = (BACK, SAVE, *p.CHECKS, *(row[0] for row in p.PREFERENCES), MORE, p.VERIFY)


def walk(name, config, expanded=False):
    c.step("M013 · " + name)
    width, height = map(int, config[0].split("x"))
    minimum = round(48 * int(config[1]) / 160)
    choices = {" ".join((key, "·", before)): key for key, before, _ in p.PREFERENCES}
    expected = list(ORDER)
    if expanded:
        choices[p.TIME[0] + " · " + p.TIME[2]] = p.TIME[0]
        expected[-2:-1] = ["Ascunde detaliile", "Catering ales", "Videograf ales",
                           "Organizator contractat", "Invitații create", p.TIME[0], p.HELPERS]
    seen = set()
    for i in range(32):
        nodes = ui.snapshot()
        scroll, = [n for n in nodes if n["class"] == "android.widget.ScrollView"]
        rect = left, top, right, bottom = ui.bounds(scroll)
        require(0 <= left < right <= width and 0 <= top < bottom <= height
                and (not config[-1] or top > 0), "Decupaj sau limite incorecte.")
        boxes = {}
        for n in nodes:
            if n["clickable"] != "true":
                continue
            desc = " ".join(n["content-desc"].split())
            key = choices.get(desc, desc or n["text"])
            if n["class"] == "android.widget.EditText":
                require(expanded and n["text"] == p.ANSWER, "Textul introdus a fost pierdut.")
                key = p.HELPERS
            require(key in expected and key not in boxes, "Comandă neașteptată.")
            if n["class"] == "android.widget.CheckBox":
                p.check_box(n, key in (p.CHECKS[-1], "Catering ales"))
            if not c.login.roles.inside(n, rect):
                continue
            box = x, y, r, b = ui.bounds(n)
            require(n["enabled"] == n["focusable"] == "true", "Comandă fără focus.")
            if min(r-x,b-y) < minimum:
                c.note("small", key=key, box=box, minimum=minimum)
                raise AssertionError("Țintă sub 48 dp.")
            require(all(r <= l0 or b <= t0 or x >= r0 or y >= b0 for l0,t0,r0,b0 in boxes.values()),
                    "Comenzi suprapuse.")
            boxes[key] = box
        seen.update(boxes)
        path = c.target / f"M013-{name}-{i:02d}.png"
        ui.capture(path, width, height)
        c.note("geometry", image=path.name, rect=rect, controls=boxes, missing=[k for k in expected if k not in seen])
        if i == 0 and name == "tall":
            require(p.VERIFY in boxes, "Buton inaccesibil pe profil înalt.")
        if p.VERIFY in boxes:
            require(seen == set(expected), "Lipsesc comenzi în formular.")
            return
        _swipe(scroll)
    raise AssertionError("Nu am ajuns la verificare.")


def focus(reader):
    sections = re.split(r"(?m)^[ \t]*ACTIVITY[ \t]+", reader.shell("dumpsys", "activity", _access.ENTRY))
    active, = [s for s in sections if "mResumed=true" in s and "View Hierarchy:" in s]
    rows = re.findall(r"^\s*android\.widget\.(ImageButton|Button|CheckBox|LinearLayout)\{[\da-fA-F]+\s+(V\S+)\s+(\S+)",
                      active.partition("View Hierarchy:")[2], re.M)
    controls = [(kind, state) for kind, flags, state in rows if flags[1:2] == "F" and "C" in flags]
    kinds = [kind for kind, _ in controls]
    if kinds != ["ImageButton", "Button"] + ["CheckBox"]*4 + ["LinearLayout"]*3 + ["Button"]*2:
        c.note("structure", kinds=kinds)
        raise AssertionError("Structură nativă diferită.")
    selected = [k for k, (_, flags) in zip(ORDER, controls) if flags[1:2] == "F"]
    require(len(selected) <= 1, "Focus ambiguu.")
    return selected[0] if selected else None


def accessibility():
    c.step("M013 · Tab cu TalkBack")
    with talkback() as reader:
        index = 0
        for _ in range(2*len(ORDER)+2):
            reader.tab()
            key = focus(reader)
            if not index and key != BACK:
                continue
            c.note("tab", key=key, expected=ORDER[index])
            require(key == ORDER[index], "Ordine Tab incorectă.")
            ui.capture(c.target / f"M013-tab-{index:02d}.png", 500, 1055)
            reader.check()
            require(focus(reader) == key, "Focus schimbat în timpul capturii.")
            index += 1
            if index == len(ORDER):
                return
    raise AssertionError("Nu am parcurs toate comenzile.")


def exercise(owner):
    require(ui.display() == BASE and not _access.bound(), "Configurație inițială diferită.")
    c.step("M013 · formular nesalvat")
    c.sign_in()
    base, original = p.prepare(owner)
    p.resume.restore_setup(p.RESUME)
    c.click(p.RESUME)
    c.rotation.tap(c.visible_control(p.page(False), p.CHECKS[-1]))
    p.page(True)
    if sys.argv[2] == "focus":
        accessibility()
        p.page(True)
    elif sys.argv[2] == "expanded":
        c.click(MORE)
        c.rotation.tap(p.check_box(c.controls("Catering ales"), False))
        p.select(p.TIME)
        c.fill(p.HELPERS, p.ANSWER)
        with profile("compact"):
            walk("expanded", ui.PROFILES["compact"], True)
        p.check_box(c.controls("Catering ales"), True)
        require(c.controls(p.HELPERS, editor=True).get("text") == p.ANSWER, "Ajutor pierdut la revenire.")
        p.choice(p.TIME[0], p.TIME[2])
    else:
        for name in ("compact", "tall", "landscape"):
            with profile(name):
                walk(name, ui.PROFILES[name])
            p.page(True)
    require(ui.display() == BASE and not _access.bound(), "Profil nerestaurat.")
    require(qa.api._request(owner, base + "/onboarding") == original, "Salvare prematură.")
    c.failure_logout()
    p.runner.login.qa.no_saved_session()


if __name__ == "__main__":
    c.target = Path(sys.argv[1])
    c.target.mkdir(parents=True, exist_ok=False)
    signal.signal(signal.SIGTERM, lambda *_: sys.exit(143))
    try:
        p.runner.run(exercise, 1055)
        print("PASS M013 ·", sys.argv[2], "fără rescriere.")
    except (Exception, SystemExit) as exc:
        frames = [(Path(f.filename).name, f.lineno) for f in traceback.extract_tb(exc.__traceback__)]
        print("FAIL M013", c.stage, type(exc).__name__, frames, flush=True)
        sys.exit(1)
    finally:
        (c.target / "audit.json").write_text(json.dumps(c.diagnostics, ensure_ascii=False, indent=2))
