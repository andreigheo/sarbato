"""M009 · alegerea tipului de eveniment înaintea deschiderii dialogului de opțiuni."""
import json
import re

from android_profiles import _access, _layout as ui, profile, talkback


BASE = ("500x1055", "200", "1.0", "no", False)
HEADING = "Ce organizezi?"
CHOICES = ("Nuntă", "Botez", "Aniversare", "Conferință", "Eveniment corporate", "Alt eveniment")
EXTRA = ("Aniversare personală", "Petrecere privată", "Festival", "Strângere de fonduri", "Alt eveniment")
ORDER = ("Înapoi", *CHOICES, "Continuă")
KINDS = ("ImageButton", *("RadioButton" for _ in CHOICES), "Button")
LABELS = (ORDER[0], HEADING, *ORDER[1:])
require = ui.require


def _frame(c, config):
    resolution, dpi, _, _, cutout = config
    width, height = map(int, resolution.split("x"))
    nodes = ui.snapshot()
    scroll, = [n for n in nodes if n["class"] == "android.widget.ScrollView"]
    rect = left, top, right, bottom = ui.bounds(scroll)
    require(0 <= left < right <= width and 0 <= top < bottom <= height and (not cutout or top > 0),
            "M009 — decupaj sau limite de ecran incorecte.")
    boxes, controls, checked = {}, {}, []
    edge = top
    for node in nodes:
        desc, text = node["content-desc"], node["text"]
        clickable = node["clickable"] == "true"
        require(desc in ("", "Sarbato", ORDER[0]) and not (desc and text)
                and not node.get("hint") and node.get("password") != "true",
                "M009 — descriere sau câmp neașteptat.")
        if not text and not clickable:
            continue
        key = text or desc
        require(key in LABELS and key not in boxes and clickable == (key in ORDER),
                "M009 — etichetă lipsă, duplicată sau control necunoscut.")
        box = x, y, r, b = ui.bounds(node)
        require(left <= x < r <= right and edge <= y < b <= bottom,
                "M009 — titlu sau comenzi suprapuse ori în afara ecranului.")
        boxes[key] = box
        edge = b
        if key == HEADING:
            require(node["class"] == "android.widget.TextView", "M009 — titlu nerecunoscut.")
            continue
        require(node["class"] == "android.widget." + KINDS[ORDER.index(key)]
                and node["enabled"] == node["focusable"] == "true", "M009 — comandă inaccesibilă.")
        if key in CHOICES:
            require(node["checkable"] == "true" and node["checked"] ==
                    ("true" if key == CHOICES[0] else "false"), "M009 — selecție schimbată sau multiplă.")
            if node["checked"] == "true":
                checked.append(key)
        # UI Automator taie la marginea ferestrei rândurile vizibile parțial.
        if c.login.roles.inside(node, rect):
            c.note("M009-target", control=key, width=r-x, height=b-y, dpi=int(dpi))
            require(min(r-x, b-y) >= round(48 * int(dpi) / 160), "M009 — țintă sub 48 dp.")
            controls[key] = box
    require(boxes and tuple(boxes) == tuple(key for key in LABELS if key in boxes),
            "M009 — ordinea informațiilor s-a schimbat.")
    return scroll, boxes, controls, checked


def _walk(c, name, config):
    size = tuple(map(int, config[0].split("x")))
    reached = {}
    for step in range(24):
        scroll, boxes, controls, checked = _frame(c, config)
        if step == 0:
            require(HEADING in boxes and ORDER[0] in controls, "M009 — începutul paginii este inaccesibil.")
            initial = boxes
        if name == "reference" and step == 0:
            path = c.target / "M009.png"
            require(path.is_file(), "M009 — lipsește captura inițială.")
        else:
            path = c.target / f"M009-{name}-{step:02d}.png"
            ui.capture(path, *size)
        reached.update(controls)
        c.note("M009-layout", profile=name, config=config, png=path.name, viewport=ui.bounds(scroll),
               labels=boxes, controls=controls, checkedVisible=checked)
        (c.target / "M009-layout.json").write_text(json.dumps(c.diagnostics, ensure_ascii=False, indent=2))
        if ORDER[-1] in controls:
            require(tuple(reached) == ORDER, "M009 — lipsesc comenzi înainte de Continuă.")
            return initial
        c.login.roles.swipe(scroll)
    raise RuntimeError("M009 — butonul Continuă nu este accesibil.")


def _restore(c, initial, name):
    require(ui.display() == BASE and not _access.bound(), "M009 — profilul standard nu a revenit.")
    for _ in range(8):
        scroll, boxes, _, checked = _frame(c, BASE)
        if boxes == initial and checked == [CHOICES[0]]:
            c.note("M009-restored", profile=name, labels=boxes, checked=checked)
            return
        c.login.roles.swipe(scroll, toward_top=True)
    raise RuntimeError("M009 — pagina sau selecția inițială nu a revenit.")


def _focus(reader):
    # UI Automator ar suspenda TalkBack. Urmărim focusul în ierarhia activității din prim-plan.
    blocks = re.split(r"(?m)^[ \t]*ACTIVITY[ \t]+", reader.shell("dumpsys", "activity", _access.ENTRY))
    resumed = [b for b in blocks if "mResumed=true" in b and "View Hierarchy:" in b]
    require(len(resumed) == 1, "M009 — activitate în prim-plan neidentificată.")
    buttons = re.findall(r"^\s*android\.widget\.(ImageButton|RadioButton|Button)\{[\da-fA-F]+\s+VF\S*C\S*\s+(\S+)",
                         resumed[0].partition("View Hierarchy:")[2], re.M)
    require(tuple(kind for kind, _ in buttons) == KINDS, "M009 — structura comenzilor s-a schimbat.")
    active = [key for key, (_, state) in zip(ORDER, buttons) if state[1:2] == "F"]
    require(len(active) <= 1, "M009 — focus ambiguu.")
    return active[0] if active else None


def _accessibility(c):
    with talkback() as reader:
        for _ in range(len(ORDER) + 2):
            reader.tab()
            if _focus(reader) == ORDER[0]:
                break
        for index, key in enumerate(ORDER):
            if index:
                reader.tab()
            require(_focus(reader) == key, f"M009 — Tab nu a ajuns la {key}.")
            path = c.target / f"M009-tab-{index:02d}.png"
            ui.capture(path, 500, 1055)
            reader.check()
            require(_focus(reader) == key, "M009 — focus schimbat în timpul capturii.")
            c.note("M009-tab", control=key, png=path.name, talkback=True)


def check(c):
    require(c.local.PKG == ui.PKG and c.local.SERIAL == ui.SERIAL and ui.display() == BASE
            and not _access.bound(), "M009 — profil de pornire incorect.")
    c.step("M009 · selecția inițială")
    initial = _walk(c, "reference", BASE)
    _restore(c, initial, "reference")
    for name in ("compact", "tall", "landscape"):
        c.step("M009 · " + name)
        with profile(name):
            _walk(c, name, ui.PROFILES[name])
        _restore(c, initial, name)
    c.step("M009 · Tab cu TalkBack")
    _accessibility(c)
    _restore(c, initial, "talkback")


def _festival():
    nodes = ui.snapshot()
    rows = [n for n in nodes if n["class"] == "android.widget.RadioButton"]
    require(ui.find(nodes, "TextView", HEADING) and tuple(n["text"] for n in rows) == (*CHOICES[:-1], "Festival")
            and [n["text"] for n in rows if n["checked"] == "true"] == ["Festival"],
            "M009 — Festival nu este singura alegere în pagina principală.")
    return rows[-1]


def _options(nodes):
    listing, = [n for n in nodes if n["class"] == "android.widget.ListView"]
    cancel, = [n for n in nodes if n["class"] == "android.widget.Button"
               and n["text"].casefold() == "anulează"]
    require(cancel.get("resource-id") == "android:id/button2" and
            ui.reachable(cancel, (0, 0, 1136, 640)), "M009 — anulare inaccesibilă la 200%.")
    left, top, right, bottom = ui.bounds(listing)
    require(0 <= left < right <= 1136 and 0 <= top < bottom <= ui.bounds(cancel)[1],
            "M009 — lista acoperă butonul de anulare.")
    edge = top
    boxes = {}
    for row in nodes:
        if row["class"] != "android.widget.CheckedTextView":
            continue
        key = row["text"]
        require(key in EXTRA and key not in boxes and row["enabled"] == row["checkable"] == "true"
                and row["checked"] == ("true" if key == "Festival" else "false"),
                "M009 — opțiune sau selecție incorectă la 200%.")
        box = x, y, r, b = ui.bounds(row)
        require(left <= x < r <= right and edge <= y < b <= bottom, "M009 — opțiuni suprapuse.")
        boxes[key] = box
        edge = b
    require(boxes and tuple(boxes) == tuple(key for key in EXTRA if key in boxes),
            "M009 — ordine greșită în dialog.")
    return listing, boxes, cancel


def check_dialog(c):
    """Intră și revine în M009 la dimensiunea standard cu Festival selectat."""
    require(c.local.PKG == ui.PKG and c.local.SERIAL == ui.SERIAL and ui.display() == BASE
            and not _access.bound(), "M009 — profil de pornire incorect.")
    c.step("M009 · opțiuni secundare la 200%")
    c.login.roles.click(_festival())
    c.intents.wait_for(c.local, "Button", "Anulează", timeout=12)
    with profile("landscape"):
        c.intents.wait_for(c.local, "Button", "Anulează", timeout=12)
        # ListView se poate deschide centrat pe selecție. Ajungem întâi la primul rând.
        previous = None
        for _ in range(16):
            listing, boxes, cancel = _options(ui.snapshot())
            if listing["scrollable"] != "true" or boxes == previous:
                break
            previous = boxes
            c.login.roles.swipe(listing, toward_top=True)
        require(EXTRA[0] in boxes, "M009 — prima opțiune este inaccesibilă.")
        reached = {}
        for step in range(24):
            path = c.target / f"M009-options-landscape-{step:02d}.png"
            ui.capture(path, 1136, 640)
            c.note("M009-options", profile="landscape", png=path.name, viewport=ui.bounds(listing),
                   options=boxes, cancel=ui.bounds(cancel), checkedVisible="Festival" in boxes)
            for key, (x, y, r, b) in boxes.items():
                if min(r-x, b-y) >= 96:
                    reached[key] = (x, y, r, b)
            if listing["scrollable"] != "true":
                break
            previous = boxes
            c.login.roles.swipe(listing)
            listing, boxes, cancel = _options(ui.snapshot())
            if boxes == previous:
                break
        require(tuple(reached) == EXTRA and EXTRA[-1] in boxes, "M009 — opțiune inaccesibilă sau sub 48 dp.")
        c.login.roles.click(cancel)
        # După anulare se aduce în vedere rândul Festival, titlul poate fi deasupra ferestrei.
        nodes = ui.snapshot()
        require(ui.find(nodes, "RadioButton") and not ui.find(nodes, "ListView"),
                "M009 — anularea nu a închis dialogul la 200%.")
    require(ui.display() == BASE and not _access.bound(), "M009 — profilul standard nu a revenit.")
    _festival()
    c.note("M009-dialog-restored", checked="Festival")
