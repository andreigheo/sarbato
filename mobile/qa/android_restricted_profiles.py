"""M040 · acces retras în fundal. Nicio comandă nu este activată în timpul măsurătorilor."""
import json
import re

from android_profiles import _access, _layout as ui, profile, talkback


BASE = ("500x1055", "200", "1.0", "no", False)
HEADING = "Acces restricționat"
ORDER = ("Înapoi", "Schimbă contul", "Înapoi la evenimente")
KINDS = ("ImageButton", "Button", "Button")
require = ui.require


def _read(c, name, record):
    # Verificăm și descrierile, indiciile și eventualele ferestre deasupra paginii.
    nodes = c.local.snapshot()
    if any(c.TITLE.casefold() in value.casefold() for n in nodes for value in n.attrib.values()):
        record("disclosure", profile=name, eventTitleVisible=True)
        raise RuntimeError("M040 — titlul evenimentului retras este încă expus.")
    app = [n.attrib for n in nodes if n.get("package") == ui.PKG]
    texts = {n.get("text") for n in app}
    for label, destination in ((c.login.EMPTY, "empty"), ("Evenimentele mele", "events"),
                               ("Unde vrei să intri?", "contexts"), ("PLANUL TĂU", "home")):
        if label in texts:
            record("lost-screen", profile=name, destination=destination, eventTitleVisible=False)
            raise RuntimeError("M040 — ecranul de restricție a dispărut.")
    return app


def _frame(c, nodes, config):
    resolution, dpi, _, _, cutout = config
    width, height = map(int, resolution.split("x"))
    scroll, = [n for n in nodes if n["class"] == "android.widget.ScrollView"]
    rect = left, top, right, bottom = ui.bounds(scroll)
    require(0 <= left < right <= width and 0 <= top < bottom <= height and (not cutout or top > 0),
            "M040 — decupaj sau limite de ecran incorecte.")
    labels = {
        ORDER[0]: ORDER[0], HEADING: "titlu",
        "Acest cont nu are acces la eveniment.": "motiv", "Cont folosit": "cont",
        c.local.EMAIL: "adresă",
        "Cere acces organizatorului sau folosește adresa din invitație.": "indicații",
        ORDER[1]: ORDER[1], ORDER[2]: ORDER[2],
    }
    boxes, controls = {}, {}
    edge = top
    for n in nodes:
        desc, text = n["content-desc"], n["text"]
        clickable = n["clickable"] == "true"
        require(desc in ("", "Sarbato", ORDER[0]) and not (desc and text) and not n.get("hint")
                and n.get("password") != "true", "M040 — descriere sau câmp neașteptat.")
        if not text and not clickable:
            continue
        key = labels.get(text or desc)
        require(key and key not in boxes and clickable == (key in ORDER),
                "M040 — text neașteptat, duplicat sau control necunoscut.")
        box = x, y, r, b = ui.bounds(n)
        require(left <= x < r <= right and edge <= y < b <= bottom,
                "M040 — texte sau comenzi suprapuse ori în afara ecranului.")
        boxes[key] = box
        edge = b
        if clickable:
            require(n["class"] == "android.widget." + KINDS[ORDER.index(key)]
                    and n["enabled"] == n["focusable"] == "true", "M040 — comandă inaccesibilă.")
            if c.login.roles.inside(n, rect):
                c.note("target-size", control=key, width=r-x, height=b-y, dpi=int(dpi))
                require(min(r-x, b-y) >= round(48 * int(dpi) / 160), "M040 — țintă sub 48 dp.")
                controls[key] = box
    require(tuple(boxes) == tuple(key for key in labels.values() if key in boxes),
            "M040 — ordinea informațiilor s-a schimbat.")
    return scroll, boxes, controls, tuple(labels.values())


def _walk(c, name, config, record):
    size = tuple(map(int, config[0].split("x")))
    observed, reached = {}, {}
    for index in range(24):
        scroll, boxes, controls, expected = _frame(c, _read(c, name, record), config)
        if index == 0:
            require("titlu" in boxes and ORDER[0] in controls, "M040 — titlu sau comandă Înapoi absentă.")
            initial = boxes
        # În orizontal, ușa poate ocupa singură fereastra între titlu și explicație.
        require(boxes or (name == "landscape" and "motiv" not in observed),
                "M040 — cadru fără conținut identificabil.")
        if name == "reference" and index == 0:
            path = c.target / "M040.png"
            require(path.is_file(), "M040 — lipsește captura inițială.")
        else:
            path = c.target / f"M040-{name}-{index:02d}.png"
            ui.capture(path, *size)
        observed.update(boxes)
        reached.update(controls)
        record("layout", profile=name, config=config, png=path.name, viewport=ui.bounds(scroll),
               labels=boxes, controls=controls, eventTitleVisible=False)
        if ORDER[-1] in controls:
            require(tuple(reached) == ORDER and tuple(observed) == expected,
                    "M040 — informații sau comenzi lipsă.")
            return initial
        c.login.roles.swipe(scroll)
    raise RuntimeError("M040 — revenirea la evenimente este inaccesibilă.")


def _restore(c, initial, name, record):
    require(ui.display() == BASE and not _access.bound(), "M040 — profilul standard nu a revenit.")
    for _ in range(8):
        scroll, boxes, _, _ = _frame(c, _read(c, name + "-return", record), BASE)
        if boxes == initial:
            record("restored", profile=name, labels=boxes, eventTitleVisible=False)
            return
        c.login.roles.swipe(scroll, toward_top=True)
    raise RuntimeError("M040 — geometria inițială nu a revenit.")


def _focus(c, reader):
    # UI Automator ar suspenda TalkBack. Verificăm doar ierarhia activității din prim-plan.
    blocks = re.split(r"(?m)^[ \t]*ACTIVITY[ \t]+", reader.shell("dumpsys", "activity", _access.ENTRY))
    resumed = [b for b in blocks if "mResumed=true" in b and "View Hierarchy:" in b]
    require(len(resumed) == 1, "M040 — activitate în prim-plan neidentificată.")
    hierarchy = resumed[0].partition("View Hierarchy:")[2]
    require(c.TITLE.casefold() not in hierarchy.casefold(), "M040 — titlul apare la navigarea prin Tab.")
    buttons = re.findall(r"^\s*android\.widget\.(ImageButton|Button)\{[\da-fA-F]+\s+VF\S*C\S*\s+(\S+)",
                         hierarchy, re.M)
    require(tuple(kind for kind, _ in buttons) == KINDS, "M040 — structura comenzilor s-a schimbat.")
    active = [key for key, (_, state) in zip(ORDER, buttons) if state[1:2] == "F"]
    require(len(active) <= 1, "M040 — focus ambiguu.")
    return active[0] if active else None


def _accessibility(c, record):
    with talkback() as reader:
        for _ in range(len(ORDER) + 2):
            reader.tab()
            if _focus(c, reader) == ORDER[0]:
                break
        for index, key in enumerate(ORDER):
            if index:
                reader.tab()
            require(_focus(c, reader) == key, f"M040 — Tab nu a ajuns la {key}.")
            path = c.target / f"M040-tab-{index:02d}.png"
            ui.capture(path, 500, 1055)
            reader.check()
            require(_focus(c, reader) == key, "M040 — focus schimbat în timpul capturii.")
            record("tab", control=key, png=path.name, talkback=True)


def check(c):
    require(c.local.PKG == ui.PKG and c.local.SERIAL == ui.SERIAL and c.TITLE and
            ui.display() == BASE and not _access.bound(), "M040 — profil de pornire incorect.")
    report = c.target / "M040-profiles.json"
    require(not report.exists(), "M040 — jurnal deja prezent.")
    events = []

    def record(event, **details):
        events.append(dict(event=event, **details))
        report.write_text(json.dumps(events, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
        c.note("M040-" + event, **details)

    c.step("M040 · acces retras")
    initial = _walk(c, "reference", BASE, record)
    _restore(c, initial, "reference", record)
    for name in ("compact", "tall", "landscape"):
        c.step("M040 · " + name)
        with profile(name):
            _walk(c, name, ui.PROFILES[name], record)
        _restore(c, initial, name, record)
    c.step("M040 · Tab cu TalkBack")
    _accessibility(c, record)
    _restore(c, initial, "talkback", record)
