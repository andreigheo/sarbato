"""M028 · invitația furnizorului, fără decizie, din android-vendor-invite-flow.py."""
import json
import re
from time import sleep

from android_profiles import _access, _layout as ui, talkback
from android_team_profiles import BASE, CLASSES, HEADING, ORDER, _focus


require = ui.require
LIMIT = "Ai făcut prea multe încercări. Revino mai târziu."
RETRY = "Recitește invitația"


def _invitation(c, nodes):
    # Organizația și adresa au fost verificate de apelant. Nu le copiem în jurnal.
    texts = [n["text"] for n in nodes if n["text"]]
    require("Studio Ritm" in texts, "M028 — altă organizație în invitația de referință.")
    expiry, = [s for s in texts if re.fullmatch(r"\d{1,2} \w+ \d{4} · \d{2}:\d{2}", s)]
    return {
        ORDER[0]: ORDER[0], HEADING: "titlu",
        "Ai primit o invitație de la Studio Ritm.": "expeditor", "Te invită Studio Ritm.": "expeditor",
        "Organizație": "Organizație", "Studio Ritm": "nume",
        "Rol": "Rol", "Vizualizator furnizor": "valoare",
        "Expiră": "Expiră", expiry: "termen", c.local.EMAIL: "cont",
        **{label: label for label in ORDER[1:]},
    }


def _start(c, name, record):
    # Fiecare recreare a paginii poate cere din nou previzualizarea (8/minut).
    nodes = ui.snapshot()
    if not ui.find(nodes, "TextView", LIMIT):
        return nodes
    record("limit", profile=name)
    waited = False
    for _ in range(12):
        scroll = ui.find(nodes, "ScrollView")
        wait = next((re.fullmatch(r"Reîncearcă în (\d+) s", n["text"]) for n in nodes
                     if n["text"].startswith("Reîncearcă în ")), None)
        if wait:
            seconds = int(wait[1])
            require(not waited and 1 <= seconds <= 60, "M028 — interval de așteptare neașteptat.")
            waited = True
            sleep(seconds + 1)
        else:
            button = ui.find(nodes, "Button", RETRY)
            if button and c.login.roles.inside(button, ui.bounds(scroll)):
                require(button["enabled"] == button["clickable"] == "true", "M028 — recitire indisponibilă.")
                c.login.roles.click(button)
                record("retry", profile=name)
                return ui.snapshot()
            c.login.roles.swipe(scroll)
        nodes = ui.snapshot()
    raise RuntimeError("M028 — recitire inaccesibilă după limitare.")


def _frame(c, nodes, config, labels):
    size, dpi, _, _, cutout = config
    width, height = map(int, size.split("x"))
    scroll, = [n for n in nodes if n["class"] == "android.widget.ScrollView"]
    rect = left, top, right, bottom = ui.bounds(scroll)
    require(0 <= left < right <= width and 0 <= top < bottom <= height and (not cutout or top > 0),
            "M028 — decupaj sau limite de ecran incorecte.")
    boxes, controls = {}, {}
    for n in nodes:
        desc, text = n["content-desc"], n["text"]
        clickable = n["clickable"] == "true"
        require(desc in ("", "Sarbato", ORDER[0]) and not (desc and text)
                and n.get("password") != "true" and not n.get("hint"),
                "M028 — descriere sau câmp neprevăzut.")
        if not text and not clickable:
            continue
        key = labels.get(text or desc)
        require(key and key not in boxes and clickable == (key in ORDER),
                "M028 — text schimbat, duplicat sau control necunoscut.")
        box = x, y, r, b = ui.bounds(n)
        require(left <= x < r <= right and top <= y < b <= bottom and
                all(r <= x0 or b <= y0 or x >= x1 or y >= y1 for x0, y0, x1, y1 in boxes.values()),
                "M028 — texte sau comenzi suprapuse ori în afara ecranului.")
        boxes[key] = box
        if clickable:
            require(n["class"] == "android.widget." + CLASSES[ORDER.index(key)]
                    and n["enabled"] == n["focusable"] == "true", "M028 — comandă inaccesibilă.")
            if c.login.roles.inside(n, rect):
                c.note("target-size", control=key, width=r-x, height=b-y, dpi=int(dpi))
                require(min(r-x, b-y) >= round(48 * int(dpi) / 160), "M028 — țintă sub 48 dp.")
                controls[key] = box
    require(tuple(boxes) == tuple(key for key in dict.fromkeys(labels.values()) if key in boxes),
            "M028 — ordine incorectă a informațiilor.")
    return scroll, boxes, controls


def _walk(c, name, config, labels, nodes, record):
    size = tuple(map(int, config[0].split("x")))
    observed, reached = set(), {}
    for index in range(24):
        scroll, boxes, controls = _frame(c, nodes, config, labels)
        if index == 0:
            require(ORDER[0] in controls, "M028 — comanda Înapoi nu este accesibilă.")
            initial = boxes
        # În orizontal ilustrația poate ocupa singură fereastra înainte de titlu.
        require(boxes or (name == "landscape" and "titlu" not in observed),
                "M028 — cadru fără conținut identificabil.")
        if name == "reference" and index == 0:
            path = c.target / "M028.png"
            require(path.is_file(), "M028 — lipsește captura inițială.")
        else:
            path = c.target / f"M028-{name}-{index:02d}.png"
            ui.capture(path, *size)
        observed.update(boxes)
        reached.update(controls)
        record("layout", profile=name, config=config, png=path.name, viewport=ui.bounds(scroll),
               labels=boxes, controls=controls)
        if ORDER[-1] in controls:
            require(tuple(reached) == ORDER and observed == set(labels.values()),
                    "M028 — detalii sau comenzi lipsă înainte de refuz.")
            return initial
        c.login.roles.swipe(scroll)
        nodes = ui.snapshot()
    raise RuntimeError("M028 — refuzul nu este accesibil.")


def _restore(c, labels, initial, name, record):
    require(ui.display() == BASE and not _access.bound(), "M028 — profilul standard nu a revenit.")
    nodes = _start(c, name, record)
    for _ in range(8):
        scroll, boxes, _ = _frame(c, nodes, BASE, labels)
        if boxes == initial:
            record("restored", profile=name, labels=boxes)
            return
        c.login.roles.swipe(scroll, toward_top=True)
        nodes = ui.snapshot()
    raise RuntimeError("M028 — invitația nu a revenit la geometria inițială.")


def _accessibility(c, record):
    # Aceleași patru butoane native ca la M026. Fără UI Automator în timpul citirii.
    with talkback() as reader:
        for _ in range(len(ORDER) + 2):
            reader.tab()
            if _focus(reader) == ORDER[0]:
                break
        for index, key in enumerate(ORDER):
            if index:
                reader.tab()
            require(_focus(reader) == key, f"M028 — Tab nu a ajuns la {key}.")
            path = c.target / f"M028-tab-{index:02d}.png"
            ui.capture(path, 500, 1055)
            reader.check()
            require(_focus(reader) == key, "M028 — focus modificat în timpul capturii.")
            record("tab", control=key, png=path.name, talkback=True)


def check(c):
    require(c.local.PKG == ui.PKG and c.local.SERIAL == ui.SERIAL and ui.display() == BASE
            and not _access.bound(), "M028 — profil de pornire incorect.")
    report = c.target / "M028-profiles.json"
    require(not report.exists(), "M028 — jurnal deja prezent.")
    events = []

    def record(event, **details):
        events.append(dict(event=event, **details))
        report.write_text(json.dumps(events, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
        c.note("M028-" + event, **details)

    c.step("M028 · invitația de referință")
    nodes = ui.snapshot()
    labels = _invitation(c, nodes)
    initial = _walk(c, "reference", BASE, labels, nodes, record)
    try:
        for name in ("compact", "landscape", "tall"):
            c.step("M028 · " + name)
            config = ui.PROFILES[name]
            ui.configure(config)
            _walk(c, name, config, labels, _start(c, name, record), record)
    finally:
        ui.configure(BASE)
    _restore(c, labels, initial, "profiles", record)
    c.step("M028 · Tab cu TalkBack")
    _accessibility(c, record)
    _restore(c, labels, initial, "talkback", record)


def verify_reader_return(c):
    """Focus highlights can change pixels. Compare every label and control rectangle."""
    nodes = ui.snapshot()
    labels = _invitation(c, nodes)
    _, initial, _ = _frame(c, nodes, BASE, labels)
    _accessibility(c, c.note)
    _restore(c, labels, initial, "talkback", c.note)
    c.capture("M028-after-reader")
