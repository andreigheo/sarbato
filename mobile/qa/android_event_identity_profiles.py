"""M010 · nunta inițială completată, fără salvare sau schimbarea momentelor."""
import re
from time import sleep

from android_profiles import _access, _layout as ui, profile, talkback


BASE = ("500x1055", "200", "1.0", "no", False)
BACK, SAVE = "Înapoi", "Salvează și ieși"
HEADING = "Numele și data"
DATE, UNKNOWN = "12 septembrie 2027", "Încă nu știm data"
MOMENTS, SUMMARY = "Momentele zilei", "Cununia civilă · Cununia religioasă · Recepție"
NEXT = "Continuă"
FIELDS = {"Primul partener": "Ana Dumitrescu", "Al doilea partener": "Mihai Ionescu", "Titlul nunții": "Ana & Mihai"}
EDITORS = {value: label for label, value in FIELDS.items()}
LABELS = (BACK, "Nuntă", SAVE, "Pasul 1 din 4", HEADING,
          *(item for pair in FIELDS.items() for item in pair), "Data", DATE, UNKNOWN, MOMENTS, SUMMARY, NEXT)
CONTROLS = {BACK: "ImageButton", SAVE: "Button", **dict.fromkeys(FIELDS, "EditText"),
            DATE: "Button", UNKNOWN: "CheckBox", MOMENTS: "Button", NEXT: "Button"}
ORDER = tuple(CONTROLS)
require = ui.require


def _frame(c, config):
    resolution, dpi, _, _, cutout = config
    width, height = map(int, resolution.split("x"))
    nodes = ui.snapshot()
    scroll, = [n for n in nodes if n["class"] == "android.widget.ScrollView"]
    rect = left, top, right, bottom = ui.bounds(scroll)
    require(0 <= left < right <= width and 0 <= top < bottom <= height and (not cutout or top > 0),
            "M010 — decupaj sau limite de ecran incorecte.")
    boxes, controls, seen = {}, {}, []
    for node in nodes:
        desc, text = node["content-desc"], node["text"]
        clickable = node["clickable"] == "true"
        require(desc in ("", BACK) and not (desc and text) and not node.get("hint")
                and node["password"] == "false", "M010 — descriere sau câmp neașteptat.")
        if not (text or desc or clickable):
            continue
        value = text or desc
        require(value in LABELS and value not in seen, "M010 — informații schimbate sau duplicate.")
        seen.append(value)
        name = EDITORS.get(value, value)
        # Eticheta și editorul au nume separate în jurnal. Valorile introduse rămân în memorie.
        key = "câmp · " + name if value in EDITORS else name
        kind = "TextView" if value in FIELDS else CONTROLS.get(name, "TextView")
        require(node["class"] == "android.widget." + kind and clickable == (kind != "TextView"),
                "M010 — rol sau comandă greșită.")
        box = x, y, r, b = ui.bounds(node)
        require(left <= x < r <= right and top <= y < b <= bottom and
                all(r <= x0 or b <= y0 or x >= x1 or y >= y1 for x0, y0, x1, y1 in boxes.values()),
                "M010 — texte sau comenzi suprapuse ori în afara ecranului.")
        boxes[key] = box
        if not clickable:
            continue
        require(node["enabled"] == node["focusable"] == "true", "M010 — comandă inaccesibilă.")
        if name == UNKNOWN:
            require(node["checkable"] == "true" and node["checked"] == "false",
                    "M010 — data a devenit necunoscută.")
        if c.login.roles.inside(node, rect):
            c.note("M010-target", control=name, width=r-x, height=b-y, dpi=int(dpi))
            require(min(r-x, b-y) >= round(48 * int(dpi) / 160), "M010 — țintă sub 48 dp.")
            controls[name] = box
    require(seen and tuple(seen) == tuple(key for key in LABELS if key in seen),
            "M010 — ordine incorectă a câmpurilor sau a etichetelor.")
    return scroll, boxes, controls, seen


def _swipe(scroll, upwards=False):
    # Derulăm pe margine, în afara editorilor și a comenzilor de salvare.
    require(scroll["scrollable"] == "true", "M010 — formularul nu poate fi derulat.")
    left, top, right, bottom = ui.bounds(scroll)
    x = str(left + (right-left) // 32)
    margin = (bottom-top) // 3
    y1, y2 = bottom-margin, top+margin
    if upwards:
        y1, y2 = y2, y1
    ui.shell("input", "swipe", x, str(y1), x, str(y2), "650")
    sleep(.6)


def _walk(c, name, config):
    size = tuple(map(int, config[0].split("x")))
    require("mInputShown=false" in ui.shell("dumpsys", "input_method"), "M010 — tastatura este deschisă.")
    reached, labels = {}, set()
    for index in range(24):
        scroll, boxes, controls, seen = _frame(c, config)
        if index == 0:
            require(BACK in controls and SAVE in controls and "Nuntă" in boxes,
                    "M010 — antetul nunții este inaccesibil.")
            initial = boxes
        if name == "reference" and index == 0:
            path = c.target / "M010.png"
            if not path.is_file():
                c.capture("M010")
        else:
            path = c.target / f"M010-{name}-{index:02d}.png"
            ui.capture(path, *size)
        labels.update(seen)
        reached.update(controls)
        c.note("M010-layout", profile=name, config=config, png=path.name, viewport=ui.bounds(scroll),
               labels=boxes, controls=controls)
        if NEXT in controls:
            require(tuple(reached) == ORDER and labels == set(LABELS),
                    "M010 — informații sau comenzi lipsă înainte de Continuă.")
            return initial
        _swipe(scroll)
    raise RuntimeError("M010 — butonul Continuă nu este accesibil.")


def _restore(c, initial, name):
    require(ui.display() == BASE and not _access.bound() and
            "mInputShown=false" in ui.shell("dumpsys", "input_method"),
            "M010 — profilul standard nu a revenit sau tastatura este deschisă.")
    for _ in range(8):
        scroll, boxes, _, _ = _frame(c, BASE)
        if boxes == initial:
            c.note("M010-restored", profile=name, labels=boxes)
            return
        _swipe(scroll, upwards=True)
    raise RuntimeError("M010 — formularul nu a revenit la geometria de intrare.")


def _focus(reader):
    # În timpul citirii evităm UI Automator, care ar suspenda TalkBack.
    blocks = re.split(r"(?m)^[ \t]*ACTIVITY[ \t]+", reader.shell("dumpsys", "activity", _access.ENTRY))
    resumed = [b for b in blocks if "mResumed=true" in b and "View Hierarchy:" in b]
    require(len(resumed) == 1, "M010 — activitate în prim-plan neidentificată.")
    rows = re.findall(r"^\s*android\.widget\.(ImageButton|Button|EditText|CheckBox)\{[\da-fA-F]+\s+V\S+\s+(\S+)",
                      resumed[0].partition("View Hierarchy:")[2], re.M)
    require(tuple(kind for kind, _ in rows) == tuple(CONTROLS.values()), "M010 — structură nativă diferită.")
    active = [key for key, (_, state) in zip(ORDER, rows) if state[1:2] == "F"]
    require(len(active) <= 1, "M010 — focus ambiguu.")
    return active[0] if active else None


def _tab(reader):
    reader.tab()
    active = _focus(reader)
    opened = "mInputShown=true" in reader.shell("dumpsys", "input_method")
    if opened:
        reader.shell("input", "keyevent", "KEYCODE_BACK")
        sleep(.8)
        require("mInputShown=false" in reader.shell("dumpsys", "input_method") and _focus(reader) == active,
                "M010 — închiderea tastaturii a schimbat focusul.")
    reader.check()
    return active, opened


def _accessibility(c):
    with talkback() as reader:
        for _ in range(len(ORDER) + 2):
            active, opened = _tab(reader)
            if active == BACK:
                break
        for index, key in enumerate(ORDER):
            if index:
                active, opened = _tab(reader)
            require(active == key, f"M010 — Tab nu a ajuns la {key}.")
            path = c.target / f"M010-tab-{index:02d}.png"
            ui.capture(path, 500, 1055)
            reader.check()
            require(_focus(reader) == key, "M010 — focus schimbat în timpul capturii.")
            c.note("M010-tab", control=key, png=path.name, talkback=True, closedKeyboard=opened)


def check(c):
    """Primește formularul inițial de nuntă cu tastatura închisă, după alegerea datei."""
    require(c.local.PKG == ui.PKG and c.local.SERIAL == ui.SERIAL and ui.display() == BASE
            and not _access.bound(), "M010 — profil de pornire incorect.")
    c.step("M010 · nunta completată")
    initial = _walk(c, "reference", BASE)
    _restore(c, initial, "reference")
    for name in ("compact", "tall", "landscape"):
        c.step("M010 · " + name)
        with profile(name):
            _walk(c, name, ui.PROFILES[name])
        _restore(c, initial, name)
    c.step("M010 · Tab cu TalkBack")
    _accessibility(c)
    _restore(c, initial, "talkback")
