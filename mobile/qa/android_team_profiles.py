"""M026 · invitația colaboratorului din android-team-flow.py, înaintea deciziei."""
import json
import re

from android_profiles import _access, _layout as ui, profile, talkback


BASE = ("500x1055", "200", "1.0", "no", False)
ORDER = ("Înapoi", "Schimbă contul", "Acceptă invitația", "Refuză")
CLASSES = ("ImageButton", "Button", "Button", "Button")
HEADING = "Invitație în echipă"
require = ui.require


def _invitation(c):
    # Câmpurile dinamice rămân în memorie. Toate profilurile trebuie să redea aceleași valori.
    texts = [node.get("text", "") for node in c.local.snapshot() if node.get("package") == ui.PKG]
    sender, = [s for s in texts if re.fullmatch(r"[\w .’-]+ te invită să organizați împreună evenimentul\.", s)]
    expiry, = [s for s in texts if re.fullmatch(r"\d{1,2} \w+\.? \d{4} · \d{2}:\d{2}", s)]
    initials = "".join(word[0] for word in sender.split(" te invită")[0].split()[:2]).upper()
    return {
        ORDER[0]: ORDER[0], HEADING: "titlu", initials: "inițiale", sender: "expeditor",
        "Eveniment": "Eveniment", c.TITLE: "nume", "Data": "Data", "12 septembrie 2027": "zi",
        "Rolul tău": "Rolul tău", "Vizualizator": "rol", "Expiră": "Expiră", expiry: "termen",
        c.local.EMAIL: "cont", **{label: label for label in ORDER[1:]},
    }


def _frame(c, config, labels):
    resolution, dpi, _, _, cutout = config
    width, height = map(int, resolution.split("x"))
    nodes = [n for n in c.local.snapshot() if n.get("package") == ui.PKG]
    scroll, = [n.attrib for n in nodes if n.get("class") == "android.widget.ScrollView"]
    rect = left, top, right, bottom = ui.bounds(scroll)
    require(0 <= left < right <= width and 0 <= top < bottom <= height and (not cutout or top > 0),
            "M026 — decupaj sau limite de ecran incorecte.")
    boxes, controls = {}, {}
    for node in nodes:
        desc = node.get("content-desc", "")
        text = node.get("text", "")
        clickable = node.get("clickable") == "true"
        require(desc in ("", "Sarbato", ORDER[0]) and not (desc and text),
                "M026 — descriere neprevăzută.")
        if not text and not clickable:
            continue
        key = labels.get(text or desc)
        if not key or key in boxes or clickable != (key in ORDER):
            c.note("unmatched", widget=node.get("class"), mapped=key, clickable=clickable, size=len(text),
                   initials=bool(re.fullmatch(r"[A-Z]{2}", text)), bounds=node.get("bounds"), previous=list(boxes))
        require(key and key not in boxes and clickable == (key in ORDER),
                "M026 — conținut schimbat, duplicat sau control neidentificat.")
        box = x, y, r, b = ui.bounds(node.attrib)
        require(left <= x < r <= right and top <= y < b <= bottom and
                all(r <= x0 or b <= y0 or x >= x1 or y >= y1 for x0, y0, x1, y1 in boxes.values()),
                "M026 — texte sau comenzi suprapuse ori în afara ecranului.")
        boxes[key] = box
        if clickable:
            require(node.get("class") == "android.widget." + CLASSES[ORDER.index(key)] and
                    node.get("enabled") == node.get("focusable") == "true",
                    "M026 — comandă inaccesibilă.")
            if c.login.roles.inside(node.attrib, rect):
                c.note("target-size", control=key, width=r-x, height=b-y, dpi=int(dpi))
                require(min(r - x, b - y) >= round(48 * int(dpi) / 160), "M026 — țintă sub 48 dp.")
                controls[key] = box
    require(boxes and tuple(boxes) == tuple(key for key in labels.values() if key in boxes),
            "M026 — ordinea informațiilor s-a schimbat.")
    return scroll, boxes, controls


def _walk(c, labels, name, config, record):
    c.screen(HEADING)
    observed, reached = set(), {}
    for step in range(24):
        scroll, boxes, controls = _frame(c, config, labels)
        if not step:
            require(ORDER[0] in controls and "titlu" in boxes, "M026 — începutul paginii este inaccesibil.")
            initial = boxes
        if not step and name == "reference":
            path = c.target / "M026.png"
            require(path.is_file(), "M026 — lipsește captura inițială.")
        else:
            path = c.target / f"M026-{name}-{step:02d}.png"
            ui.capture(path, *map(int, config[0].split("x")))
        observed.update(boxes)
        reached.update(controls)
        record("layout", profile=name, config=config, png=path.name, viewport=ui.bounds(scroll),
               labels=boxes, controls=controls)
        if ORDER[-1] in controls:
            require(tuple(reached) == ORDER and observed == set(labels.values()),
                    "M026 — detalii sau comenzi lipsă înaintea refuzului.")
            return initial
        c.login.roles.swipe(scroll)
    raise RuntimeError("M026 — refuzul nu este accesibil.")


def _restore(c, labels, initial, name, record):
    require(ui.display() == BASE and not _access.bound(), "M026 — profilul standard nu a revenit.")
    for _ in range(8):
        scroll, boxes, _ = _frame(c, BASE, labels)
        if boxes == initial:
            record("restored", profile=name, labels=boxes)
            return
        c.login.roles.swipe(scroll, toward_top=True)
    raise RuntimeError("M026 — invitația nu a revenit la geometria inițială.")


def _focus(reader):
    # UI Automator ar suspenda TalkBack. Verificăm focusul tastaturii în ierarhia nativă.
    blocks = re.split(r"(?m)^[ \t]*ACTIVITY[ \t]+", reader.shell("dumpsys", "activity", _access.ENTRY))
    resumed = [block for block in blocks if "mResumed=true" in block and "View Hierarchy:" in block]
    require(len(resumed) == 1, "M026 nu este în prim-plan.")
    buttons = re.findall(r"^\s*android\.widget\.(ImageButton|Button)\{[\da-fA-F]+\s+VF\S*C\S*\s+(\S+)",
                         resumed[0].partition("View Hierarchy:")[2], re.M)
    require(tuple(kind for kind, _ in buttons) == CLASSES, "M026 — structura comenzilor s-a schimbat.")
    active = [key for key, (_, state) in zip(ORDER, buttons) if state[1:2] == "F"]
    require(len(active) <= 1, "M026 — focus ambiguu.")
    return active[0] if active else None


def _accessibility(c, record):
    with talkback() as reader:
        for _ in range(len(ORDER) + 2):
            reader.tab()
            if _focus(reader) == ORDER[0]:
                break
        for index, key in enumerate(ORDER):
            if index:
                reader.tab()
            require(_focus(reader) == key, f"M026 — Tab nu a ajuns la {key}.")
            path = c.target / f"M026-tab-{index:02d}.png"
            ui.capture(path, 500, 1055)
            reader.check()
            require(_focus(reader) == key, "M026 — focus modificat în timpul capturii.")
            record("tab", control=key, png=path.name, talkback=True)


def check(c):
    require(c.local.PKG == ui.PKG and c.local.SERIAL == ui.SERIAL and ui.display() == BASE
            and not _access.bound(), "M026 — profil de pornire incorect.")
    report = c.target / "M026-profiles.json"
    require(not report.exists(), "M026 — jurnal deja prezent.")
    events = []

    def record(event, **details):
        events.append(dict(event=event, **details))
        report.write_text(json.dumps(events, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
        c.note("M026-" + event, **details)

    c.step("M026 · invitația de referință")
    labels = _invitation(c)
    initial = _walk(c, labels, "reference", BASE, record)
    _restore(c, labels, initial, "reference", record)
    for name in ("compact", "tall", "landscape"):
        c.step("M026 · " + name)
        with profile(name):
            _walk(c, labels, name, ui.PROFILES[name], record)
        _restore(c, labels, initial, name, record)
    c.step("M026 · Tab cu TalkBack")
    _accessibility(c, record)
    _restore(c, labels, initial, "talkback", record)
