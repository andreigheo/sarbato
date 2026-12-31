"""M011 · verifică locul și estimarea nesalvate din android-location-picker.py."""
import json
import re
from time import sleep
import traceback

from android_event_identity_profiles import BACK, BASE, NEXT, SAVE, _swipe
from android_profiles import _access, _layout as ui, profile, talkback


PAGE = "Locul și invitații"
VENUE = "Avem deja locația"
COUNT = "Număr estimat de persoane"
TRANSPORT = "Transport și cazare"
CONTROLS = {
    BACK: "ImageButton", SAVE: "Button",
    "România": "EditText", "Alege țara": "ImageButton",
    "Brașov": "EditText", "Alege orașul": "ImageButton",
    VENUE: "Switch", "Scade numărul": "Button", COUNT: "EditText", "Crește numărul": "Button",
    TRANSPORT: "Button", NEXT: "Button",
}
ORDER = tuple(CONTROLS)
DESCRIPTIONS = {BACK: "", "Alege țara": "", "Alege orașul": "",
                "Scade numărul": "−", COUNT: "86", "Crește numărul": "+"}
LABELS = (BACK, "Nuntă", SAVE, "Pasul 2 din 4", PAGE, "Țară", "România", "Alege țara",
          "Oraș", "Brașov", "Alege orașul", VENUE, "Câți invitați estimați?", "Scade numărul",
          COUNT, "Crește numărul", "Poți modifica numărul oricând.", TRANSPORT, NEXT)
require = ui.require


def _frame(c, config, record):
    resolution, dpi, _, _, cutout = config
    width, height = map(int, resolution.split("x"))
    nodes = ui.snapshot()
    scroll, = [n for n in nodes if n["class"] == "android.widget.ScrollView"]
    rect = left, top, right, bottom = ui.bounds(scroll)
    require(0 <= left < right <= width and 0 <= top < bottom <= height and (not cutout or top > 0),
            "M011 — decupaj sau limite de ecran incorecte.")
    boxes, controls = {}, {}
    for node in nodes:
        desc, text = node["content-desc"], node["text"]
        clickable = node["clickable"] == "true"
        require(not node.get("hint") and node["password"] == "false", "M011 — câmp neașteptat.")
        if not (text or desc or clickable):
            continue
        # În versiunea anterioară săgeata apărea chiar în textul comenzii restrânse.
        if text == TRANSPORT + "  ⌄":
            record("transport-glyph")
            text = TRANSPORT
        key = desc or text
        if (key not in LABELS or key in boxes or desc != (key if key in DESCRIPTIONS else "")
                or text != DESCRIPTIONS.get(key, key)):
            record("unexpected", widget=node["class"], known=key if key in LABELS else None,
                   bounds=ui.bounds(node), previous=list(boxes))
            raise RuntimeError("M011 — date schimbate, etichetă necunoscută sau duplicată.")
        kind = CONTROLS.get(key, "TextView")
        require(node["class"] == "android.widget." + kind and clickable == (key in CONTROLS),
                "M011 — rol sau comandă greșită.")
        box = x, y, r, b = ui.bounds(node)
        require(left <= x < r <= right and top <= y < b <= bottom and
                all(r <= x0 or b <= y0 or x >= x1 or y >= y1 for x0, y0, x1, y1 in boxes.values()),
                "M011 — texte sau comenzi suprapuse ori în afara ecranului.")
        boxes[key] = box
        if not clickable:
            continue
        require(node["enabled"] == node["focusable"] == "true", "M011 — comandă inaccesibilă.")
        if key == VENUE:
            require(node["checkable"] == "true" and node["checked"] == "false",
                    "M011 — locație activată la revenire.")
        if key == TRANSPORT and node.get("state-description"):
            require(node["state-description"] == "Restrâns", "M011 — transport extins.")
        if c.login.roles.inside(node, rect):
            if min(r-x, b-y) < round(48 * int(dpi) / 160):
                record("small-target", control=key, bounds=box, dpi=int(dpi))
                raise RuntimeError("M011 — țintă sub 48 dp.")
            controls[key] = box
    require(boxes and tuple(boxes) == tuple(key for key in LABELS if key in boxes),
            "M011 — ordinea informațiilor s-a schimbat.")
    return scroll, boxes, controls


def _walk(c, name, config, record):
    size = tuple(map(int, config[0].split("x")))
    require("mInputShown=false" in ui.shell("dumpsys", "input_method"), "M011 — tastatura este deschisă.")
    reached, labels = set(), set()
    for index in range(24):
        scroll, boxes, controls = _frame(c, config, record)
        if index == 0:
            # La recreare, Android poate aduce în vedere editorul numeric focalizat.
            if name != "reference":
                for _ in range(10):
                    if BACK in controls:
                        break
                    record("seek-header", viewport=ui.bounds(scroll), labels=boxes)
                    _swipe(scroll, upwards=True)
                    scroll, boxes, controls = _frame(c, config, record)
            require(BACK in controls and SAVE in controls and "Nuntă" in boxes,
                    "M011 — antetul nunții este inaccesibil.")
            initial = boxes
        if name == "reference" and index == 0:
            path = c.target / "M011.png"
            require(path.is_file(), "M011 — lipsește captura inițială.")
        else:
            path = c.target / f"M011-{name}-{index:02d}.png"
            ui.capture(path, *size)
        labels.update(boxes)
        reached.update(controls)
        record("layout", config=config, png=path.name, viewport=ui.bounds(scroll), labels=boxes,
               controls=controls, measured=len(reached), estimate=86 if COUNT in boxes else None)
        if NEXT in controls:
            require(reached == set(ORDER) and labels == set(LABELS),
                    "M011 — informații sau comenzi lipsă înainte de Continuă.")
            return initial
        _swipe(scroll)
    raise RuntimeError("M011 — butonul Continuă nu este accesibil.")


def _restore(c, initial, record):
    require(ui.display() == BASE and not _access.bound() and
            "mInputShown=false" in ui.shell("dumpsys", "input_method"),
            "M011 — profilul standard nu a revenit sau tastatura este deschisă.")
    for _ in range(8):
        scroll, boxes, _ = _frame(c, BASE, record)
        if boxes == initial:
            record("restored", config=BASE, labels=boxes, estimate=86)
            return
        record("seek-reference", viewport=ui.bounds(scroll), labels=boxes)
        _swipe(scroll, upwards=True)
    raise RuntimeError("M011 — formularul nu a revenit la geometria de intrare.")


def _focus(reader):
    # UI Automator ar suspenda TalkBack. Verificăm exclusiv comenzile vizibile ale activității.
    blocks = re.split(r"(?m)^[ \t]*ACTIVITY[ \t]+", reader.shell("dumpsys", "activity", _access.ENTRY))
    resumed = [b for b in blocks if "mResumed=true" in b and "View Hierarchy:" in b]
    require(len(resumed) == 1, "M011 — activitate în prim-plan neidentificată.")
    rows = re.findall(r"^\s*android\.widget\.(ImageButton|Button|EditText|Switch)\{[\da-fA-F]+\s+V\S+\s+(\S+)",
                      resumed[0].partition("View Hierarchy:")[2], re.M)
    require(tuple(kind for kind, _ in rows) == tuple(CONTROLS.values()), "M011 — structură nativă diferită.")
    active = [key for key, (_, state) in zip(ORDER, rows) if state[1:2] == "F"]
    require(len(active) <= 1, "M011 — focus ambiguu.")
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
                        "M011 — închiderea tastaturii a schimbat focusul.")
            reader.check()
            if not index and active != BACK:
                record("seek-back", control=active, closedKeyboard=opened)
                continue
            require(active == ORDER[index], f"M011 — Tab nu a ajuns la {ORDER[index]}.")
            path = c.target / f"M011-tab-{index:02d}.png"
            ui.capture(path, 500, 1055)
            reader.check()
            require(_focus(reader) == active, "M011 — focus schimbat în timpul capturii.")
            record("tab", control=active, png=path.name, talkback=True, closedKeyboard=opened)
            index += 1
            if index == len(ORDER):
                return
    raise RuntimeError("M011 — traseu Tab incomplet.")


def check(c):
    """Primește România, Brașov, 86 și captura standard. Revine fără salvare."""
    report = c.target / "profile.json"
    require(not report.exists(), "M011 — jurnal deja prezent.")
    events = []
    name = "reference"

    def record(event, **details):
        events.append(dict(event=event, profile=name, **details))
        tmp = report.with_suffix(".tmp")
        tmp.write_text(json.dumps(events, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
        tmp.replace(report)
        c.note("M011-" + event, profile=name, **details)

    try:
        require(c.local.PKG == ui.PKG and c.local.SERIAL == ui.SERIAL and ui.display() == BASE
                and not _access.bound(), "M011 — profil de pornire incorect.")
        c.step("M011 · locul și invitații")
        record("start")
        initial = _walk(c, name, BASE, record)
        _restore(c, initial, record)
        for name in ("compact", "tall", "landscape"):
            c.step("M011 · " + name)
            record("start")
            with profile(name):
                _walk(c, name, ui.PROFILES[name], record)
            _restore(c, initial, record)
        name = "talkback"
        c.step("M011 · Tab cu TalkBack")
        record("start")
        _accessibility(c, record)
        _restore(c, initial, record)
    except (Exception, SystemExit) as exc:
        lines = [f.lineno for f in traceback.extract_tb(exc.__traceback__) if f.filename == __file__]
        record("failure", error=type(exc).__name__, lines=lines)
        raise
