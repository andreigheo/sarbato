"""M020 pe cele trei evenimente sintetice din android-event-list.py."""
import json
import re
from contextlib import nullcontext
from time import sleep

from android_profiles import _access, _layout as ui, profile, talkback


BASE = ("500x1055", "200", "1.0", "no", False)
TITLE = "Evenimentele mele"
ACCOUNT = "Setările contului"
CREATE = "Creează un eveniment"
EVENTS = {
    "Ana & Mihai": ("12 septembrie 2027", "Brașov", "Proprietar"),
    "Aniversarea Ioanei": ("8 mai 2027", "Proprietar"),
    "Gala de primăvară": ("6 martie 2027", "Proprietar"),
}
ORDER = (ACCOUNT, *EVENTS, "Spațiile mele", "Deconectare", CREATE)
KINDS = tuple("LinearLayout" if key in EVENTS else "Button" for key in ORDER)
require = ui.require


def _inside(box, rect):
    x, y, r, b = box
    left, top, right, bottom = rect
    return left <= x < r <= right and top <= y < b <= bottom


def _frame(size, minimum, tall=False):
    nodes = ui.snapshot()
    scroll = ui.find(nodes, "ScrollView")
    require(scroll, "M020 fără zonă de derulare.")
    rect = left, top, right, bottom = ui.bounds(scroll)
    require(_inside(rect, (0, 0, *size)) and (not tall or top > 0),
            "M020 depășește zona sigură sau ignoră decupajul.")
    texts = [(node["text"], ui.bounds(node)) for node in nodes
             if node["class"] == "android.widget.TextView"]
    require(all(text in (TITLE, *EVENTS) or any(text in details for details in EVENTS.values())
                for text, _ in texts), "Alt conținut în lista M020.")
    controls, labels, pending = {}, {}, []
    for node in nodes:
        kind = node["class"].split(".")[-1]
        if kind != "Button" and node["clickable"] != "true":
            continue
        box = x, y, r, b = ui.bounds(node)
        require(kind in KINDS and all(node[k] == "true" for k in ("enabled", "focusable", "clickable")),
                "Comandă M020 inactivă sau fără focus.")
        require(left <= x < r <= right, "Comandă M020 tăiată pe orizontală.")
        # UI Automator scurtează și dreptunghiul, și lista de copii la marginea ferestrei.
        if y <= top or b >= bottom:
            if y > top:
                pending.append(y - top)
            continue
        require(min(r - x, b - y) >= minimum, "Țintă M020 sub 48 dp.")
        if kind == "LinearLayout":
            children = [(text, bounds) for text, bounds in texts if _inside(bounds, box)]
            require(children and children[0][0] in EVENTS, "Eveniment M020 fără titlu.")
            key = children[0][0]
            require(tuple(text for text, _ in children[1:]) == EVENTS[key],
                    f"M020 — data, locul sau rolul nu corespund pentru {key}.")
            require(all(a[1][3] <= d[1][1] for a, d in zip(children, children[1:])),
                    f"M020 — suprapunere de texte în {key}.")
            labels[key] = dict(children)
        else:
            key = node["content-desc"] or node["text"]
            require(key in ORDER and key not in EVENTS and (key != ACCOUNT or node["text"] == "AD"),
                    "Etichetă sau inițiale M020 incorecte.")
        require(key not in controls and all(r <= ox or end <= x or b <= oy or lower <= y
                for ox, oy, end, lower in controls.values()), "Comenzi M020 duplicate sau suprapuse.")
        controls[key] = box
    require(tuple(controls) == tuple(key for key in ORDER if key in controls), "Ordine M020 incorectă.")
    return rect, controls, labels, pending


def _base(c):
    require(ui.display() == BASE and not _access.bound(), "Profilul de referință M020 nu e activ.")
    c.screen(TITLE)
    rect, controls, labels, _ = _frame((500, 1055), 60)
    require(tuple(controls) == ORDER, "M020 incomplet la revenirea pe profilul standard.")
    c.note("M020-reference", viewport=rect, controls=controls, labels=labels)
    return controls


def _button_paint(path, controls):
    # A parent can clip the button even though UiAutomator reports its full height.
    if CREATE not in controls:
        return
    from PIL import Image
    x, y, r, b = controls[CREATE]
    with Image.open(path) as source:
        im = source.convert("RGB")
        mid = (x + r) // 2
        background = im.getpixel((mid, y + 3))
        require(background != im.getpixel((x - 3, y + 3)) and
                im.getpixel((mid, b - 4)) == background,
                "Fundalul acțiunii de creare este tăiat de container.")


def _layout(c, name, record):
    resolution, dpi, font, night, cutout = ui.PROFILES[name]
    size = tuple(map(int, resolution.split("x")))
    minimum = round(48 * int(dpi) / 160)
    seen = []
    previous = None
    with profile(name):
        c.screen(TITLE)
        for step in range(24):
            rect, controls, labels, pending = _frame(size, minimum, cutout)
            path = c.target / f"M020-{name}-{step:02d}.png"
            ui.capture(path, *size)
            _button_paint(path, controls)
            seen.extend(key for key in controls if key not in seen)
            record("M020-layout", profile=name, size=size, dpi=dpi, font=font, night=night,
                   cutout=cutout, png=path.name, viewport=rect, controls=controls, labels=labels,
                   measured=len(seen))
            if CREATE in controls and tuple(seen) == ORDER:
                return
            require((controls, pending) != previous, f"M020 {name} — derulare oprită, lipsesc "
                    + ", ".join(key for key in ORDER if key not in seen))
            previous = controls, pending
            left, top, right, bottom = rect
            height = bottom - top
            # Apropie primul card incomplet de marginea de sus fără a-i sări titlul la 200%.
            distance = max(height // 16, min(height // 2, min(pending, default=height) - 18))
            x = str(left + (right - left) // 32)
            start = bottom - height // 5
            ui.shell("input", "swipe", x, str(start), x, str(start - distance), "1200")
            sleep(.6)
    raise RuntimeError(f"M020 {name} — derularea nu a ajuns la ultima comandă.")


def _focus(reader):
    # UI Automator suspendă TalkBack. Citim exclusiv focusul tastaturii din activitatea nativă.
    blocks = re.split(r"(?m)^[ \t]*ACTIVITY[ \t]+", reader.shell("dumpsys", "activity", _access.ENTRY))
    active = [block for block in blocks if "mResumed=true" in block and "View Hierarchy:" in block]
    require(len(active) == 1, "M020 fără activitate unică în prim-plan.")
    rows = re.findall(r"^\s*android\.widget\.(LinearLayout|Button)\{[\da-fA-F]+\s+(V\S+)\s+(\S+)",
                      active[0].partition("View Hierarchy:")[2], re.M)
    # Containerul paginii acceptă focusul, dar numai cardurile au și acțiune de apăsare.
    controls = [(kind, state) for kind, flags, state in rows
                if kind == "Button" or (flags.startswith("VF") and "C" in flags)]
    require(tuple(kind for kind, _ in controls) == KINDS, "Ierarhie nativă M020 diferită de cea măsurată.")
    indices = [i for i, (_, state) in enumerate(controls) if state[1:2] == "F"]
    require(len(indices) <= 1, "Focus M020 ambiguu.")
    return indices[0] if indices else None


def _keyboard(c, record):
    package = _access.TALKBACK.split("/")[0]
    installed = "package:" + package in _access.shell("pm", "list", "packages", package).splitlines()
    if not installed:
        record("M020-no-talkback", reason="Serviciul TalkBack nu este instalat.")
    seen = 0
    with talkback() if installed else nullcontext(_access) as reader:
        for _ in range(2 * len(ORDER) + 2):
            if installed:
                reader.tab()
            else:
                reader.shell("input", "keyevent", "KEYCODE_TAB")
                sleep(.9)
            index = _focus(reader)
            if not seen and index != 0:
                continue
            require(index == seen, f"Ordine Tab M020 incorectă la {ORDER[seen]}.")
            path = c.target / f"M020-tab-{seen:02d}.png"
            ui.capture(path, 500, 1055)
            if installed:
                reader.check()
            require(_focus(reader) == index, "Focus M020 schimbat în timpul capturii.")
            record("M020-tab", control=ORDER[index], talkback=installed, png=path.name)
            seen += 1
            if seen == len(ORDER):
                return
    raise RuntimeError("M020 — traseu Tab incomplet.")


def check(c):
    """Lasă lista pe profilul standard, fără a deschide vreun eveniment."""
    require(c.local.PKG == ui.PKG and c.local.SERIAL == ui.SERIAL, "Dispozitiv M020 diferit.")
    report = c.target / "M020-profiles.json"
    require(not report.exists(), "Rezultatele M020 există deja.")
    entries = []

    def record(event, **details):
        c.note(event, **details)
        entries.append(dict(event=event, **details))
        checkpoint = report.with_suffix(".tmp")
        checkpoint.write_text(json.dumps(entries, ensure_ascii=False, indent=2), encoding="utf-8")
        checkpoint.replace(report)

    original = _base(c)
    _button_paint(c.target / "M020.png", original)
    for name in ("compact", "tall", "landscape"):
        c.step("M020 · " + name)
        _layout(c, name, record)
        require(_base(c) == original, "Geometrie M020 schimbată la revenire.")
        record("M020-restored", profile=name, controls=original)
    c.step("M020 · focus Tab și TalkBack")
    _keyboard(c, record)
    require(_base(c) == original, "Geometrie M020 schimbată după Tab.")
    record("M020-restored", profile="keyboard", controls=original)
