#!/usr/bin/env python3
"""M049, M050, M058, M085, M094 · cele cinci file la dimensiunea planșei și a telefonului."""
from importlib.util import module_from_spec, spec_from_file_location
import json
from pathlib import Path
import re
import signal
import sys
import traceback
from urllib.request import Request
from uuid import UUID, uuid4

sys.dont_write_bytecode = True
from android_profiles import _access, _layout as ui, talkback

spec = spec_from_file_location("events", Path(__file__).with_name("android-event-list.py"))
events = module_from_spec(spec)
spec.loader.exec_module(events)
runner, c, w, qa, require = events.runner, events.c, events.w, events.qa, events.require
BASE = ("500x1055", "200", "1.0", "no", False)
PHONE = ("1224x2700", "442", "1.0", "no", False)
WEDDING = events.EVENTS[0]
SUBTITLE = "Ana & Mihai · 12 septembrie 2027 · Brașov"
HOME, MORE = "Acasă", "Mai mult"
TABS = (HOME, "Plan", "Invitați", "Buget", MORE)
HEADER = ("Notificări", "Setările contului", "Caută în eveniment")
ROWS = ("Furnizori", "Inspirație", "Ziua evenimentului", "După eveniment",
        "Echipă", "Activitate", "Unelte", "Setări")
TOOLS = ("Logistică", "Studio de invitații", "Destinatari și răspunsuri",
         "Instrumente și coordonare", "Documente", "Contracte", "Asistent")
ORDER = (*HEADER, *ROWS, *TABS)


def record(event, **details):
    c.note(event, **details)
    tmp = c.target / "audit.tmp"
    tmp.write_text(json.dumps(c.diagnostics, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    tmp.replace(c.target / "audit.json")


def verify(owner, workspace):
    user = qa.api._request(owner, "/me")["user"]
    row, = qa.api._request(owner, "/workspaces")
    events.verify_event(row, WEDDING)
    require(user["email"] == c.local.EMAIL and all(user[k] == v for k, v in events.PROFILE.items())
            and row["id"] == workspace, "M094 — cont sau eveniment diferit.")
    record("readback", owner=True, wedding=True, date=WEDDING.date, city=WEDDING.location)


def prepare(owner):
    c.step("M094 · nuntă în Brașov")
    require(not qa.api._request(owner, "/workspaces"), "M094 — contul inițial nu este gol.")
    qa.api._request(owner, "/me", method="PATCH", csrf=qa.workspace.csrf(owner), body=events.PROFILE)
    data = dict(title=WEDDING.title, eventType="wedding", partnerOneName="Ana", partnerTwoName="Mihai",
                location=WEDDING.location, eventDate=WEDDING.date, timezone="Europe/Bucharest")
    request = Request(qa.api._BASE + "/workspaces", method="POST", data=json.dumps(data).encode(),
                      headers={"Content-Type": "application/json", "Idempotency-Key": str(uuid4()),
                               "X-CSRF-Token": qa.workspace.csrf(owner)})
    with owner.open(request, timeout=16) as response:
        require(response.status == 201, "M094 — nunta nu a fost creată.")
        row = json.load(response)["data"]
    events.verify_event(row, WEDDING)
    workspace = str(UUID(row["id"]))
    verify(owner, workspace)
    seed_tabs(owner, "/workspaces/" + workspace)
    return workspace


def seed_tabs(owner, base):
    def write(path, body, method="POST"):
        req = Request(qa.api._BASE + base + path, method=method, data=json.dumps(body).encode(),
                      headers={"Content-Type": "application/json", "Idempotency-Key": str(uuid4()),
                               "X-CSRF-Token": qa.workspace.csrf(owner)})
        with owner.open(req, timeout=16) as response:
            require(response.status in (200, 201), "Date inițiale neconfirmate.")
            return str(UUID(json.load(response)["data"]["id"]))

    household = write("/households", dict(name="Familia Dobre", side="COMMON", preferredLanguage="ro"))
    for first in ("Irina", "Ștefan", "Diana", "Cristian", "Bianca", "Radu"):
        write("/guests", dict(householdId=household, firstName=first, lastName="Dobre", side="COMMON",
                              preferredLanguage="ro", isChild=False, isPlusOne=False, plusOneAllowed=False,
                              needsTransport=False, needsAccommodation=False))
    write("/budget", dict(name="Buget nuntă", targetTotalMinor=8000000, contingencyPercent=0, status="ACTIVE"), "PUT")
    for i, (name, amount) in enumerate((("Locație", 35000), ("Foto și video", 8000), ("Muzică", 6000),
                                       ("Flori și decor", 4500), ("Transport", 2000))):
        write("/budget/categories", dict(name=name, allocatedMinor=amount * 100, position=i))
    verify_tabs(owner, base)


def verify_tabs(owner, base, expected=None):
    guests = qa.api._request(owner, base + "/guests")["items"]
    ledger = qa.api._request(owner, base + "/budget")
    require(len(guests) == 6 and all(g["lastName"] == "Dobre" for g in guests)
            and len(ledger["categories"]) == 5 and not ledger["items"]
            and ledger["summary"]["targetTotalMinor"] == 8000000
            and sum(row["allocatedMinor"] for row in ledger["categories"]) == 5550000
            and not qa.api._request(owner, base + "/timeline")["phases"], "Datele filelor sunt diferite.")
    if expected is not None:
        require(ledger == expected, "Bugetul s-a modificat fără salvare.")
    record("tab-data", guests=6, categories=5, phases=0, ledger_compared=expected is not None)
    return ledger


def dimensions(config):
    return tuple(map(int, config[0].split("x")))


def capture(nodes, filename, config):
    require(not any(n.get("password") == "true" or any(
        re.search(r"@|://|token=|[a-zA-Z0-9_-]{43}", n.get(k, ""), re.I)
        for k in ("text", "content-desc", "hint")) for n in nodes), "M094 — captură nesigură.")
    ui.capture(c.target / filename, *dimensions(config))
    record("capture", png=filename, config=config)


def bounds(node):
    return ui.bounds(node.attrib)


def tap(node):
    # Ajutoarele de tastare și atingere ale profilului de referință sunt limitate la 500 px.
    x, y, r, b = bounds(node)
    require(node.get("enabled") == node.get("clickable") == "true", "M094 — comandă inactivă.")
    c.local.tap((x+r)//2, (y+b)//2)


def measure(node, rect, config):
    l, t, right, bottom = rect
    box = x, y, r, b = bounds(node)
    require(l <= x < r <= right and t <= y < b <= bottom, "M094 — element tăiat de bara de jos sau ecran.")
    if node.get("clickable") == "true":
        require(node.get("enabled") == node.get("focusable") == "true"
                and min(r-x, b-y) >= round(48 * int(config[1]) / 160), "M094 — țintă sub 48 dp sau fără focus.")
    return box


def navigation(nodes, active, config):
    width, height = dimensions(config)
    scroll, = [n for n in nodes if n.get("class") == "android.widget.ScrollView"]
    viewport = left, top, right, edge = bounds(scroll)
    require(0 <= left < right <= width and 0 <= top < edge < height, "M094 — limite de derulare incorecte.")
    buttons = [n for n in nodes if n.get("class") == "android.widget.Button" and bounds(n)[1] >= edge]
    require(tuple(n.get("text") for n in buttons) == TABS and
            [n.get("text") for n in buttons if n.get("selected") == "true"] == [active],
            "M094 — filele sau selecția din bara de jos sunt incorecte.")
    last = left
    limits = []
    for node in buttons:
        require(node.get("clickable") == "true", "M094 — filă inactivă.")
        _, y, last, b = measure(node, (last, edge, right, height), config)
        limits.append((y, b))
    require(len(set(limits)) == 1 and limits[0][1] <= height - round(24 * int(config[1]) / 160),
            "M094 — file nealiniate sau acoperite de bara de gesturi.")
    record("navigation", active=active, config=config, viewport=viewport,
           tabs={name: bounds(n) for name, n in zip(TABS, buttons)})
    return viewport, dict(zip(TABS, buttons))


def home(config, filename=None):
    nodes = w.wait_page(c.TITLE, "Nuntă · Proprietar · 12 septembrie 2027 · Brașov", "PLANUL TĂU")
    if filename:
        account, = [n for n in nodes if n.get("content-desc") == "Setările contului"]
        require(c.TITLE == WEDDING.title and account.get("text") == "AD" and not c.rotation.fields(nodes),
                "M094 — Acasă nu corespunde nunții sintetice.")
        capture(nodes, filename, config)
    viewport, tabs = navigation(nodes, HOME, config)
    if filename and config in (BASE, PHONE):
        require({"Continuă configurarea", "Ai completat 0 din 4 pași", "Numele și data"} <=
                {n.get("text") for n in nodes}, "M049 — configurarea inițială nu este vizibilă.")
        switch, = [n for n in nodes if n.get("class") == "android.widget.Button"
                   and n.get("text") == "Schimbă evenimentul"]
        gap = viewport[3] - bounds(switch)[3]
        record("home-switch", config=config, png=filename, bounds=bounds(switch), viewport=viewport, gap=gap)
        require(switch.get("clickable") == "true" and gap > 0,
                "M049 — ultima comandă este inactivă sau atinge bara de jos.")
        measure(switch, viewport, config)
        shortcuts = {}
        for label in ("Sarcini", "Calendar", "Programul zilei"):
            item, = [n for n in nodes if n.get("text") == label]
            command, = [n for n in nodes if n.get("clickable") == "true" and item in n.iter()]
            shortcuts[label] = measure(command, viewport, config)
        record("home-shortcuts", config=config, png=filename, boxes=shortcuts)
        row = list(shortcuts.values())
        require(len({(y, b) for x, y, r, b in row}) == 1 and
                all(a[2] < b[0] for a, b in zip(row, row[1:])) and row[0][3] < bounds(switch)[1],
                "M049 — scurtăturile nu încap pe un rând separat la text standard.")
    return tabs


def menu(config, filename=None):
    nodes = c.screen(MORE)
    if filename:
        capture(nodes, filename, config)
    viewport, tabs = navigation(nodes, MORE, config)
    buttons = [n for n in nodes if n.get("clickable") == "true" and n not in tabs.values()]
    names = tuple(n.get("content-desc") or n.get("text") for n in buttons)
    require(names == HEADER + ROWS, "M094 — antet sau rânduri absente ori în altă ordine.")
    require(buttons[0].get("class") == "android.widget.ImageButton"
            and all(n.get("class") == "android.widget.Button" for n in buttons[1:])
            and buttons[1].get("text") == "AD",
            "M094 — identitate sau roluri native incorecte.")
    require(tuple(n.get("text") for n in buttons[2:]) == (HEADER[2], *ROWS),
            "M094 — etichete vizibile incorecte.")
    labels = [n for n in nodes if n.get("class") == "android.widget.TextView" and n.get("text")]
    require(tuple(n.get("text") for n in labels) == (MORE, SUBTITLE, "ORGANIZARE", "SPAȚIUL MEU"),
            "M094 — titlu, eveniment sau secțiuni incorecte.")
    controls = dict(zip(names, buttons)) | tabs
    boxes = {name: measure(n, viewport, config) for name, n in zip(names, buttons)}
    brand, = [node for node in nodes if node.get("content-desc") == "Sarbato"]
    boxes["Sarbato"] = measure(brand, viewport, config)
    for node in labels:
        boxes[node.get("text")] = measure(node, viewport, config)
    for i, (x, y, r, b) in enumerate(boxes.values()):
        require(all(r <= x0 or b <= y0 or x >= x1 or y >= y1
                    for x0, y0, x1, y1 in list(boxes.values())[:i]), "M094 — elemente suprapuse.")
    stack = (MORE, SUBTITLE, HEADER[2], "ORGANIZARE", *ROWS[:4], "SPAȚIUL MEU", *ROWS[4:])
    require(all(boxes[a][3] <= boxes[b][1] for a, b in zip(stack, stack[1:])),
            "M094 — ordine vizuală incorectă.")
    geometry = dict(content=boxes, viewport=viewport, tabs={key: bounds(n) for key, n in tabs.items()})
    record("menu", config=config, **geometry)
    return controls, geometry


def focus(reader):
    # Fără UI Automator în timpul citirii. Ierarhia activă conține comenzile din meniu și cele cinci file.
    blocks = re.split(r"(?m)^[ \t]*ACTIVITY[ \t]+", reader.shell("dumpsys", "activity", _access.ENTRY))
    active = [b for b in blocks if "mResumed=true" in b and "View Hierarchy:" in b]
    require(len(active) == 1, "M094 — activitate în prim-plan neidentificată.")
    rows = re.findall(r"^\s*android\.widget\.(ImageButton|Button)\{[\da-fA-F]+\s+VF\S*C\S*\s+(\S+)",
                      active[0].partition("View Hierarchy:")[2], re.M)
    require([kind for kind, _ in rows] == ["ImageButton"] + ["Button"] * (len(ORDER)-1),
            "M094 — structură nativă diferită.")
    focused = [key for key, (_, state) in zip(ORDER, rows) if state[1:2] == "F"]
    require(len(focused) <= 1, "M094 — focus ambiguu.")
    return focused[0] if focused else None


def accessibility():
    c.step("M094 · Tab cu TalkBack")
    with talkback() as reader:
        for _ in range(len(ORDER)+2):
            reader.tab()
            if focus(reader) == ORDER[0]:
                break
        for i, key in enumerate(ORDER):
            if i:
                reader.tab()
            actual = focus(reader)
            record("tab", expected=key, actual=actual, talkback=True)
            require(actual == key, "M094 — ordinea Tab este incorectă.")
            ui.capture(c.target / f"M094-tab-{i:02d}.png", *dimensions(BASE))
            reader.check()
            require(focus(reader) == key, "M094 — focus schimbat în timpul capturii.")


def visit(config, suffix):
    c.step("M094 · Acasă și fila Mai mult · " + config[0])
    require(ui.display() == config and not _access.bound(), "M094 — profil incorect.")
    tabs = home(config, "M049" + suffix + ".png")
    for label, frame, markers in (
            ("Plan", "M050", (c.TITLE, "Etape", "Sarcini", "Calendar",
                              "Nu ai încă etape. Poți începe cu sarcini și repere individuale.")),
            ("Invitați", "M058", ("Persoane", "6 persoane")),
            ("Buget", "M085", (c.TITLE, "Buget total", "CATEGORII", "Locație"))):
        c.step(frame + " · " + label + " · " + config[0])
        tap(tabs[label])
        nodes = w.wait_page(label, *markers)
        capture(nodes, frame + suffix + ".png", config)
        viewport, tabs = navigation(nodes, label, config)
        if label == "Buget":
            plus, = [n for n in nodes if n.get("content-desc") == "Adaugă o categorie"]
            heading, = [n for n in nodes if n.get("class") == "android.widget.TextView"
                        and n.get("text") == label]
            rect = measure(plus, viewport, config)
            title = measure(heading, viewport, config)
            require(plus.get("clickable") == "true" and rect[0] >= title[2]
                    and rect[1] <= (title[1] + title[3]) // 2 < rect[3], "Plusul categoriei nu este în antet.")
            record("category-action", config=config, bounds=rect)
            tap(plus)
            form = w.wait_page("Categorie nouă", "Denumire", "Sumă alocată (RON)", "Salvează")
            capture(form, "M085-category" + suffix + ".png", config)
            c.back()
            nodes = w.wait_page(label, *markers)
            _, tabs = navigation(nodes, label, config)
    tap(tabs[MORE])
    controls, initial = menu(config, "M094" + suffix + ".png")
    for key in ("Unelte", "Setări"):
        c.step("M094 · " + key + " și revenire · " + config[0])
        tap(controls[key])
        if key == "Unelte":
            nodes = w.wait_page(key, *TOOLS)
            capture(nodes, "M094-tools" + suffix + ".png", config)
            c.back()
        else:
            nodes = w.wait_page("Setări și cont", "Ana Dima", "Profil", "EVENIMENT", c.TITLE)
            back, = [n for n in nodes if n.get("content-desc") == "Înapoi"]
            measure(back, (0, 0, *dimensions(config)), config)
            tap(back)
        controls, geometry = menu(config)
        require(geometry == initial, "M094 — geometrie schimbată la revenire.")
        record("returned", source=key, config=config)
    tap(controls[HOME])
    home(config)
    return initial


def exercise(owner):
    require(ui.display() == BASE and not _access.bound(), "M094 — profil inițial incorect.")
    workspace = prepare(owner)
    base = "/workspaces/" + workspace
    before = verify_tabs(owner, base)
    c.sign_in(expected=events.LIST)
    w.wait_page(events.LIST, c.TITLE, WEDDING.display_date, WEDDING.location)
    c.click(c.TITLE)
    initial = visit(BASE, "")
    verify_tabs(owner, base, before)
    try:
        ui.configure(PHONE)
        visit(PHONE, "-1224x2700")
        verify_tabs(owner, base, before)
    finally:
        ui.configure(BASE)
        record("restored", config=ui.display())
    tap(home(BASE)[MORE])
    _, geometry = menu(BASE, "M094-restored.png")
    require(geometry == initial, "M094 — geometrie schimbată după revenirea la profilul inițial.")
    accessibility()
    require(not _access.bound() and ui.display() == BASE, "M094 — profil modificat după TalkBack.")
    controls, geometry = menu(BASE)
    require(geometry == initial, "M094 — geometrie schimbată după TalkBack.")
    tap(controls[HOME])
    home(BASE)
    c.back()
    w.wait_page(events.LIST, c.TITLE)
    verify(owner, workspace)
    verify_tabs(owner, base, before)
    c.click("Deconectare")
    runner.login.welcome()
    runner.login.qa.no_saved_session()
    capture([n for n in c.local.snapshot() if n.get("package") == c.local.PKG], "M002.png", BASE)
    record("verified", logout=True, profiles=2, tabs=len(TABS), focus=len(ORDER))


if __name__ == "__main__":
    if len(sys.argv) != 2:
        sys.exit("Utilizare — android-more-menu.py OUT")
    c.target = Path(sys.argv[1])
    c.target.mkdir(parents=True, exist_ok=False)
    signal.signal(signal.SIGTERM, lambda *_: sys.exit(143))
    try:
        runner.run(exercise, 1055)
        print("PASS M094 · cinci file la două dimensiuni, Unelte, Setări, revenire și Tab cu TalkBack.")
    except (Exception, SystemExit) as exc:
        lines = [(Path(f.filename).name, f.lineno) for f in traceback.extract_tb(exc.__traceback__)]
        record("failure", error=type(exc).__name__, lines=lines)
        print("FAIL M094", c.stage, type(exc).__name__, lines, flush=True)
        sys.exit(1)
