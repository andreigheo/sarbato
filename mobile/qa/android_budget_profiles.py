"""M012 · bugetul și stilurile nunții înainte de schimbarea monedei sau salvare."""
import json
import re
from time import sleep
import traceback

from android_event_identity_profiles import BACK, BASE, NEXT, SAVE, _swipe
from android_profiles import _access, _layout as ui, talkback


PAGE, AMOUNT, CURRENCY = "Bugetul și stilul", "50.000", "Monedă · RON"
MORE = "Mai multe opțiuni"
STYLES = ("Grădină", "Modern", "Tradițional", "Minimalist")
CHOSEN = ("Grădină", "Tradițional")
CONTROLS = {
    BACK: "ImageButton", SAVE: "Button", AMOUNT: "EditText", CURRENCY: "Button",
    MORE: "Button", **dict.fromkeys(STYLES, "CheckBox"), NEXT: "Button",
}
ORDER = tuple(CONTROLS)
LABELS = (BACK, "Nuntă", SAVE, "Pasul 3 din 4", PAGE, "Buget estimat", AMOUNT, CURRENCY,
          "Ce stil vă place?", "Alegeți unul sau mai multe.", MORE, *STYLES, NEXT)
require = ui.require


def _frame(c, config, record):
    resolution, dpi, _, _, cutout = config
    width, height = map(int, resolution.split("x"))
    nodes = ui.snapshot()
    scroll, = [n for n in nodes if n["class"] == "android.widget.ScrollView"]
    rect = left, top, right, bottom = ui.bounds(scroll)
    require(0 <= left < right <= width and 0 <= top < bottom <= height and (not cutout or top > 0),
            "M012 — decupaj sau limite de ecran incorecte.")
    boxes, controls, checked = {}, {}, []
    for node in nodes:
        desc, text = node["content-desc"], node["text"]
        clickable = node["clickable"] == "true"
        require(not node.get("hint") and node["password"] == "false", "M012 — câmp neașteptat.")
        if not (text or desc or clickable):
            continue
        key = desc or text
        expected = {BACK: ("", BACK), CURRENCY: ("RON", CURRENCY)}.get(key, (key, ""))
        if key not in LABELS or key in boxes or (text, desc) != expected:
            record("unexpected", widget=node["class"], known=key if key in LABELS else None,
                   bounds=ui.bounds(node), previous=list(boxes))
            raise RuntimeError("M012 — date, monedă sau etichete schimbate.")
        kind = CONTROLS.get(key, "TextView")
        require(node["class"] == "android.widget." + kind and clickable == (key in CONTROLS),
                "M012 — rol sau comandă greșită.")
        box = x, y, r, b = ui.bounds(node)
        require(left <= x < r <= right and top <= y < b <= bottom and
                all(r <= x0 or b <= y0 or x >= x1 or y >= y1 for x0, y0, x1, y1 in boxes.values()),
                "M012 — texte sau comenzi suprapuse ori în afara ecranului.")
        boxes[key] = box
        if not clickable:
            continue
        require(node["enabled"] == node["focusable"] == "true", "M012 — comandă inaccesibilă.")
        if key in STYLES:
            if node["checkable"] != "true" or node["checked"] != ("true" if key in CHOSEN else "false"):
                record("selection-changed", control=key, checked=node["checked"] == "true")
                raise RuntimeError("M012 — selecție incorectă a stilurilor.")
            if node["checked"] == "true":
                checked.append(key)
        if c.login.roles.inside(node, rect):
            if min(r-x, b-y) < round(48 * int(dpi) / 160):
                record("small-target", control=key, bounds=box, dpi=int(dpi))
                raise RuntimeError("M012 — țintă sub 48 dp.")
            controls[key] = box
    require(boxes and tuple(boxes) == tuple(key for key in LABELS if key in boxes),
            "M012 — ordinea informațiilor s-a schimbat.")
    return scroll, boxes, controls, checked


def _advance(scroll, boxes, reached):
    # La 200% o fotografie poate ocupa aproape toată înălțimea. Aducem începutul
    # rândului incomplet sub marginea superioară fără a apăsa vreun stil.
    left, top, right, bottom = ui.bounds(scroll)
    height = bottom - top
    for key in STYLES:
        if key in boxes and key not in reached and boxes[key][3] == bottom:
            gap = boxes[key][1] - top
            require(gap > 0, "M012 — un stil depășește întreaga înălțime utilă.")
            distance = min(2 * height // 3, max(32, gap - 10))
            x, start = str(left + (right-left) // 32), bottom - height // 8
            ui.shell("input", "swipe", x, str(start), x, str(start-distance), "750")
            sleep(.6)
            return
    _swipe(scroll)


def _walk(c, name, config, record):
    size = tuple(map(int, config[0].split("x")))
    require("mInputShown=false" in ui.shell("dumpsys", "input_method"), "M012 — tastatura este deschisă.")
    reached, labels = set(), set()
    for index in range(28):
        scroll, boxes, controls, checked = _frame(c, config, record)
        if index == 0:
            require(BACK in controls and SAVE in controls and "Nuntă" in boxes,
                    "M012 — antetul nunții este inaccesibil.")
            initial = boxes
        if name == "reference" and index == 0:
            path = c.target / "M012.png"
            require(path.is_file(), "M012 — lipsește captura inițială.")
        else:
            path = c.target / f"M012-{name}-{index:02d}.png"
            ui.capture(path, *size)
        labels.update(boxes)
        reached.update(controls)
        record("layout", config=config, png=path.name, viewport=ui.bounds(scroll), labels=boxes,
               controls=controls, measured=len(reached), checkedVisible=checked)
        if index == 0 and name in ("reference", "phone", "tall"):
            require(NEXT in controls, "M012 — Continuă trebuie să încapă integral la text standard.")
        if NEXT in controls:
            require(reached == set(ORDER) and labels == set(LABELS),
                    "M012 — informații sau comenzi lipsă înainte de Continuă.")
            return initial
        _advance(scroll, boxes, reached)
    raise RuntimeError("M012 — butonul Continuă nu este accesibil.")


def _restore(c, initial, record):
    require(ui.display() == BASE and not _access.bound() and
            "mInputShown=false" in ui.shell("dumpsys", "input_method"),
            "M012 — profilul standard nu a revenit sau tastatura este deschisă.")
    for _ in range(8):
        scroll, boxes, _, checked = _frame(c, BASE, record)
        if boxes == initial:
            require(AMOUNT in boxes and CURRENCY in boxes and tuple(checked) == CHOSEN,
                    "M012 — suma, moneda sau stilurile nu s-au păstrat.")
            record("restored", config=BASE, labels=boxes, checked=checked)
            return
        record("seek-reference", viewport=ui.bounds(scroll), labels=boxes)
        _swipe(scroll, upwards=True)
    raise RuntimeError("M012 — formularul nu a revenit la geometria de intrare.")


def _focus(reader):
    # UI Automator ar suspenda TalkBack. Ignorăm comenzile ascunse ale opțiunilor suplimentare.
    blocks = re.split(r"(?m)^[ \t]*ACTIVITY[ \t]+", reader.shell("dumpsys", "activity", _access.ENTRY))
    resumed = [b for b in blocks if "mResumed=true" in b and "View Hierarchy:" in b]
    require(len(resumed) == 1, "M012 — activitate în prim-plan neidentificată.")
    rows = re.findall(r"^\s*android\.widget\.(ImageButton|Button|EditText|CheckBox)\{[\da-fA-F]+\s+V\S+\s+(\S+)",
                      resumed[0].partition("View Hierarchy:")[2], re.M)
    require(tuple(kind for kind, _ in rows) == tuple(CONTROLS.values()), "M012 — structură nativă diferită.")
    active = [key for key, (_, state) in zip(ORDER, rows) if state[1:2] == "F"]
    require(len(active) <= 1, "M012 — focus ambiguu.")
    return active[0] if active else None


def _accessibility(c, record):
    with talkback() as reader:
        index = 0
        for _ in range(2 * len(ORDER) + 2):
            reader.tab()
            active = _focus(reader)
            opened = "mInputShown=true" in reader.shell("dumpsys", "input_method")
            if opened:
                reader.shell("input", "keyevent", "KEYCODE_BACK")
                sleep(.8)
                require("mInputShown=false" in reader.shell("dumpsys", "input_method") and _focus(reader) == active,
                        "M012 — închiderea tastaturii a schimbat focusul.")
            reader.check()
            if not index and active != BACK:
                record("seek-back", control=active, closedKeyboard=opened)
                continue
            if active != ORDER[index]:
                record("unexpected-focus", expected=ORDER[index], actual=active)
                raise RuntimeError("M012 — ordinea Tab este incorectă.")
            path = c.target / f"M012-tab-{index:02d}.png"
            ui.capture(path, 500, 1055)
            reader.check()
            require(_focus(reader) == active, "M012 — focus schimbat în timpul capturii.")
            record("tab", control=active, png=path.name, talkback=True, closedKeyboard=opened)
            index += 1
            if index == len(ORDER):
                return
    raise RuntimeError("M012 — traseu Tab incomplet.")


def check(c):
    """Primește captura M012 cu 50.000 RON, Grădină și Tradițional. Revine fără salvare."""
    report = c.target / "profile.json"
    require(not report.exists(), "M012 — jurnal deja prezent.")
    events = []
    name = "reference"

    def record(event, **details):
        events.append(dict(event=event, profile=name, **details))
        tmp = report.with_suffix(".tmp")
        tmp.write_text(json.dumps(events, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
        tmp.replace(report)
        c.note("M012-" + event, profile=name, **details)

    try:
        require(c.local.PKG == ui.PKG and c.local.SERIAL == ui.SERIAL and ui.display() == BASE
                and not _access.bound(), "M012 — profil de pornire incorect.")
        c.step("M012 · suma și stilurile nesalvate")
        record("start")
        initial = _walk(c, name, BASE, record)
        _restore(c, initial, record)
        configs = {
            "phone": ("1224x2700", "442", "1.0", "no", False),
            "phone-large": ("1224x2700", "442", "1.5", "no", False),
            **{name: ui.PROFILES[name] for name in ("compact", "tall", "landscape")},
        }
        for name, config in configs.items():
            c.step("M012 · " + name)
            record("start")
            try:
                ui.configure(config)
                _walk(c, name, config, record)
            finally:
                ui.configure(BASE)
            _restore(c, initial, record)
        name = "talkback"
        c.step("M012 · Tab cu TalkBack")
        record("start")
        _accessibility(c, record)
        _restore(c, initial, record)
    except (Exception, SystemExit) as exc:
        lines = [f.lineno for f in traceback.extract_tb(exc.__traceback__) if f.filename == __file__]
        record("failure", error=type(exc).__name__, lines=lines)
        raise
