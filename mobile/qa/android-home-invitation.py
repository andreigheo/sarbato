#!/usr/bin/env python3
"""M049. Private wedding, Bujor draft and two low-priority tasks on light Android."""
from datetime import datetime, timedelta, timezone
from importlib.util import module_from_spec, spec_from_file_location
import json
from pathlib import Path
import re
import signal
import sys
import traceback
from urllib.request import Request
from uuid import UUID, uuid4
from zoneinfo import ZoneInfo

from PIL import Image, ImageChops

sys.dont_write_bytecode = True
from android_event_setup import MONTHS
from android_profiles import _layout as display
spec = spec_from_file_location("home_fixture", Path(__file__).with_name("android-dark-home-flow.py"))
fixture = module_from_spec(spec)
spec.loader.exec_module(fixture)
runner, c, w, qa, require = fixture.runner, fixture.c, fixture.w, fixture.qa, fixture.require
HEIGHT = 1055
BASE = ("500x1055", "200", "1.0", "no", False)
PHONE = ("1224x2700", "442", "1.0", "no", False)
DATE = "2027-09-12"
TASKS = ("Compară ofertele DJ", "Confirmă fotograful")
WEEKDAYS = ("Lun", "Mar", "Mie", "Joi", "Vin", "Sâm", "Dum")
EDIT = "Continuă editarea"
POPULATED = sys.argv[2:] == ["populated"]
NAMES = ("Irina", "Ștefan", "Diana", "Cristian", "Bianca", "Radu")
COUNT = f"{len(NAMES)} persoane" if POPULATED else "Lista este goală"


def prepare(owner):
    def write(path, data, method="POST", version=None):
        headers = {"Content-Type": "application/json", "X-CSRF-Token": qa.workspace.csrf(owner)}
        if method == "POST":
            headers["Idempotency-Key"] = str(uuid4())
        if version is not None:
            headers["If-Match"] = str(version)
        req = Request(qa.api._BASE + path, method=method, headers=headers, data=json.dumps(data).encode())
        with owner.open(req, timeout=16) as response:
            require(response.status in (200, 201), "Date inițiale neconfirmate.")
            return json.load(response)["data"]

    require(qa.api._request(owner, "/workspaces") == [], "Cont inițial diferit.")
    if POPULATED:
        profile = dict(firstName="Ana", lastName="Dima")
        qa.api._request(owner, "/me", method="PATCH", csrf=qa.workspace.csrf(owner), body=profile)
        user = qa.api._request(owner, "/me")["user"]
        require(user["email"] == c.local.EMAIL and all(user[k] == v for k, v in profile.items()),
                "M049 — profil diferit de contul de test.")
        c.TITLE = "Ana & Mihai"
    created = write("/workspaces", dict(title=c.TITLE, eventType="wedding", partnerOneName="Ana",
                    partnerTwoName="Mihai", eventDate=DATE, location="Brașov", timezone="Europe/Bucharest"))
    base = "/workspaces/" + str(UUID(created["id"]))
    require(created["title"] == c.TITLE and created["eventType"] == "wedding"
            and created["role"] == "couple_owner", "Eveniment neașteptat.")
    if re.fullmatch(r"/tmp/sarbato-registration-[A-Za-z0-9]{6}/[a-z0-9-]+", str(c.target)):
        with c.target.with_suffix(".event").open("x", encoding="utf-8") as marker:
            marker.write(c.TITLE + "\n")

    route = base + "/onboarding"
    draft = qa.api._request(owner, route)
    data = {k: {"confirmed": True} for k in ("couple", "dateEvents", "location", "guests", "budget",
                                             "style", "existingProgress", "planningPreferences")}
    data["couple"].update(title=c.TITLE, eventType="wedding", partnerOne="Ana", partnerTwo="Mihai")
    data["dateEvents"].update(date=DATE, exactDate=DATE, reception=True, flexibleDate=False)
    data["location"].update(country="România", city="Brașov", venueSelected=False)
    data["guests"].update(guestCount=86)
    data["budget"].update(amount=50000, currency="RON")
    data["style"].update(styles=["garden"])
    data["planningPreferences"].update(assistanceLevel="guided")
    data["currentStep"] = 8
    saved = write(route, data, "PATCH", draft["version"])
    result = write(route + "/complete", {}, version=saved["version"])
    event, = qa.api._request(owner, "/workspaces")
    require(result["completed"] and result["planGeneration"] == "not_started"
            and event["id"] == created["id"] and event["title"] == c.TITLE and event["eventDate"] == DATE
            and event["location"] == "Brașov" and event["status"] == "active"
            and {"invitation.read", "invitation.write", "task.read", "task.write", "planning.read",
                 "timeline.read", "calendar.read", "guest.read"} <= set(event["capabilities"]),
            "Configurarea nunții sau accesul nu corespund.")
    initial = fixture.seed(owner, base)
    if POPULATED:
        household = write(base + "/households", dict(name="Familia Dobre", side="COMMON", preferredLanguage="ro"))
        for first in NAMES:
            write(base + "/guests", dict(householdId=household["id"], firstName=first, lastName="Dobre",
                  side="COMMON", preferredLanguage="ro", isChild=False, isPlusOne=False, plusOneAllowed=False,
                  needsTransport=False, needsAccommodation=False))
    require(not qa.api._request(owner, base + "/tasks")["items"], "Sarcini inițiale neașteptate.")
    # NOT_STARTED always wins over invitation.publish. START leaves the tasks in the weekly list.
    workspace = qa.api._request(owner, base + "/bootstrap")["workspace"]
    require(workspace["id"] == event["id"] and workspace["timezone"] == "Europe/Bucharest",
            "M049 — eveniment sau fus orar diferit.")
    zone = ZoneInfo(workspace["timezone"])
    today = datetime.now(zone).replace(second=0, microsecond=0)
    # The first local date differs from its UTC date. A swapped time must also be detectable.
    expected = ((today + timedelta(days=2)).replace(hour=0, minute=25),
                (today + timedelta(days=4)).replace(hour=17, minute=45))
    for position, title in enumerate(TASKS):
        due = expected[position].astimezone(timezone.utc).isoformat().replace("+00:00", "Z")
        task = write(base + "/tasks", dict(title=title, priority="low", dueAt=due, position=position))
        require(task["status"] == "not_started" and task["title"] == title, "Sarcină inițială diferită.")
        key = str(UUID(task["id"]))
        version = task["version"]
        started = write(base + "/tasks/" + key + "/transitions",
                        dict(transition="START", version=version), version=version)
        require(started["id"] == key and started["status"] == "in_progress", "Sarcina nu a fost începută.")
    tasks = read_tasks(owner, base)
    deadlines = {task["title"]: datetime.fromisoformat(task["dueAt"].replace("Z", "+00:00")).astimezone(zone)
                 for task in tasks.values()}
    require(tuple(deadlines[title] for title in TASKS) == expected, "M049 — termenele salvate diferă.")
    return base, initial, tasks, deadlines


def read_tasks(owner, base):
    tasks = qa.api._request(owner, base + "/tasks")["items"]
    dashboard = qa.api._request(owner, base + "/dashboard")
    if POPULATED:
        guests = qa.api._request(owner, base + "/guests")
        require(dashboard["guestCrm"]["activeGuests"] == guests["summary"]["totalGuests"] ==
                len(guests["items"]) == len(NAMES) and
                {(g["firstName"], g["lastName"]) for g in guests["items"]} == {(s, "Dobre") for s in NAMES},
                "M049 — numărul curent nu corespunde listei.")
        c.note("home-guests", estimate=86, active=len(NAMES))
    plan = dashboard["planning"]
    require(len(tasks) == 2 and {t["title"] for t in tasks} == set(TASKS)
            and all(t["status"] == "in_progress" and t["priority"] == "low" for t in tasks)
            and dashboard["nextBestAction"]["type"] == "invitation.publish"
            and plan["dueThisWeek"] == plan["totalTasks"] == 2 and plan["completedTasks"] == plan["overdueTasks"] == 0
            and {t["id"] for t in dashboard["urgentTasks"]} == {t["id"] for t in tasks},
            "Recomandarea sau sarcinile săptămânii nu corespund.")
    return {t["id"]: t for t in tasks}


def screenshot(nodes, name, config):
    require(not any(n.get("password") == "true" or any(
        re.search(r"@|://|token=|[a-zA-Z0-9_-]{43}", n.get(k, ""), re.I)
        for k in ("text", "content-desc", "hint")) for n in nodes), "M049 — captură nesigură.")
    path = c.target / (name + ".png")
    display.capture(path, *map(int, config[0].split("x")))
    c.note("capture", png=path.name, profile=config)
    return path


def bujor_bounds(image, region):
    # The decorative cover is intentionally absent from the accessibility tree.
    # Isolate red embroidery, excluding the plum button, pale surface and dividers.
    x, y, _, _ = region
    red, green, blue = image.crop(region).split()
    mask = ImageChops.subtract(red, ImageChops.lighter(green, blue)).point(lambda v: 255 if v > 35 else 0)
    box = mask.getbbox()
    require(box is not None, "M049 — coperta Bujor lipsește.")
    l, t, r, b = box
    require(.3 < mask.histogram()[255] / ((r-l)*(b-t)) < .85, "M049 — copertă goală sau incompletă.")
    return x+l, y+t, x+r, y+b


def home(capture=None, config=BASE):
    width, height = map(int, config[0].split("x"))
    density = int(config[1]) / 160
    minimum = round(48 * density)
    nodes = w.wait_page(c.TITLE, "URMĂTORUL PAS", "Invitația ta", EDIT, "PLANUL TĂU")
    texts = " ".join(n.get("text", "") for n in nodes)
    require("12 septembrie 2027" in texts and "Brașov" in texts, "Data sau localitatea lipsesc.")
    if POPULATED:
        account, = [n for n in nodes if n.get("content-desc") == "Setările contului"]
        require(account.get("text") == "AD" and "86 persoane" not in texts,
                "M049 — inițiale diferite sau estimarea apare ca număr activ.")

    def control(text, kind="Button"):
        node, = [n for n in nodes if n.get("text") == text and n.get("class") == "android.widget." + kind]
        x, y, right, bottom = display.bounds(node.attrib)
        require(0 <= x < right <= width and 0 <= y < bottom <= height, "M049 — control în afara ecranului.")
        if kind == "Button":
            require(min(right-x, bottom-y) >= minimum and node.get("focusable") == node.get("enabled")
                    == node.get("clickable") == "true", "Control sub 48 dp sau inactiv.")
        return node

    tabs = {name: control(name) for name in ("Acasă", "Plan", "Invitați", "Buget", "Mai mult")}
    require([name for name, tab in tabs.items() if tab.get("selected") == "true"] == ["Acasă"],
            "Fila activă diferă.")
    edit = control(EDIT)
    if not capture:
        return
    path = screenshot(nodes, capture, config)
    scroll, = [n for n in nodes if n.get("class") == "android.widget.ScrollView"]
    left, top, right, edge = display.bounds(scroll.attrib)
    nav = {key: display.bounds(node.attrib) for key, node in tabs.items()}
    require(0 <= left < right <= width and 0 <= top < edge <= min(b[1] for b in nav.values()),
            "M049 — bara de jos acoperă zona de derulare.")
    labels = ("URMĂTORUL PAS", "Invitația ta", "PLANUL TĂU", "De urmărit",
              *TASKS, "Lista de invitați", COUNT)
    boxes = {key: display.bounds(control(key, "TextView").attrib) for key in labels}
    shortcuts = {}
    for title in TASKS:
        shortcut, = [n for n in nodes if n.get("content-desc", "").startswith("Calendar · " + title + " · ")]
        x, y, r, b = display.bounds(shortcut.attrib)
        require(shortcut.get("class") == "android.widget.Button"
                and shortcut.get("enabled") == shortcut.get("clickable") == shortcut.get("focusable") == "true"
                and min(r-x,b-y) >= minimum and boxes[title][2] <= x < r <= right
                and top <= y < b <= edge and max(y, boxes[title][1]) < min(b, boxes[title][3])
                and re.search(r" · \d\d:\d\d$", shortcut.get("text", ""))
                and not any(n.get("text") == "Termen: " + title for n in nodes),
                "M049 — scadență dublată, ascunsă sau greu de apăsat.")
        shortcuts[title] = (x, y, r, b)
    # This is static copy next to the heading, not a separate tap target.
    period = "Următoarele 7 zile · 2 sarcini"
    boxes[period] = display.bounds(control(period, "TextView").attrib)
    ax, ay, ar, ab = boxes["De urmărit"]
    bx, by, br, bb = boxes[period]
    require(ar <= bx and max(ay, by) < min(ab, bb) and bb <= boxes[TASKS[0]][1],
            "M049 — sumarul săptămânii e deplasat sau se suprapune cu titlul ori sarcinile.")
    boxes[EDIT] = x, y, r, b = display.bounds(edit.attrib)
    boxes["title"] = display.bounds(control(c.TITLE, "TextView").attrib)
    require(all(left <= x0 < r0 <= right and top <= y0 < b0 <= edge for x0,y0,r0,b0 in boxes.values()),
            "M049 — rând acoperit de navigare.")
    order = ("title", *labels[:2], EDIT, *labels[2:])
    require(all(boxes[a][3] <= boxes[z][1] for a,z in zip(order, order[1:])),
            "M049 — suprapunere sau ordine diferită.")
    require("Propunerea de plan" not in texts.split("Invitația ta")[0], "Configurarea acoperă recomandarea.")
    with Image.open(path) as source:
        image = source.convert("RGB")
    hist = image.crop((left, top, right, edge)).convert("L").histogram()
    require(sum(hist[156:]) / sum(hist) >= .60, "Tema luminoasă nu acoperă suprafața principală.")
    if config == BASE:
        c.note("light-home", title=fixture.contrast(image, control(c.TITLE, "TextView"), False),
               card=fixture.contrast(image, control("Invitația ta", "TextView"), False))
    heading = boxes["URMĂTORUL PAS"]
    middle = (heading[0]+heading[2])//2
    region = (middle, heading[3], heading[2], boxes["PLANUL TĂU"][1])
    cover = l, t, end, bottom = bujor_bounds(image, region)
    geometry = dict(content=boxes, cover=cover, tabs=nav, deadlines=shortcuts)
    c.note("geometry", image=path.name, profile=config, **geometry)
    scale = min(width / 500 * .75, density * .56)
    require(x == boxes["Invitația ta"][0] == heading[0] and round(242*scale) <= r-x
            and r <= middle and b-y == minimum,
            "M049 — butonul de editare depășește coloana sau ocupă mai multe rânduri.")
    require(abs(end-l-round(192*scale)) <= 2 and abs(bottom-t-round(231*scale)) <= 2
            and abs(l+end-middle-heading[2]) <= 4 and abs(t+bottom-boxes["Invitația ta"][1]-b) <= 4,
            "M049 — coperta și comanda de editare nu sunt aliniate sau dimensionate corect.")
    return geometry


def editor_roundtrip(config, suffix):
    require(display.display() == config, "M049 — profil diferit.")
    initial = home("M049" + suffix, config)
    x, y, right, bottom = initial["content"][EDIT]
    c.local.tap((x+right)//2, (y+bottom)//2)
    nodes = w.wait_page("Invitația mea", "Schiță salvată")
    screenshot(nodes, "editor" + suffix, config)
    c.back()
    require(home("M049" + suffix + "-editor-back", config) == initial,
            "M049 — geometria s-a schimbat după revenirea din editor.")
    return initial


def calendar_roundtrips(deadlines, initial_geometry):
    for index, title in enumerate(TASKS):
        due = deadlines[title]
        time = due.strftime("%H:%M")
        date = f"{due.day} {MONTHS[due.month - 1]} {due.year}"
        c.step(f"M049 · termenul {index + 1} · ziua selectată și ora locală în calendar")
        shortcut, = [n for n in c.rotation.snapshot()
                     if n.get("content-desc", "").startswith("Calendar · " + title + " · ")]
        spoken = shortcut.get("content-desc", "")
        require(shortcut.get("text") == f"{WEEKDAYS[due.weekday()]} · {time}"
                and spoken.startswith(f"Calendar · {title} · {due.day} ")
                and spoken.endswith(f" {due.year} · {time}"),
                "M049 — ziua sau ora afișată ori anunțată diferă de termen.")
        c.rotation.tap(shortcut)
        marker = "Termen: " + title
        nodes = w.wait_page("Calendar", marker)
        # A week includes other dates, so the task title alone cannot prove selection.
        require(any(n.get("content-desc") == "Alege o dată · " + date for n in nodes)
                and any(n.get("selected") == "true" and n.get("content-desc", "").endswith(", " + date)
                        for n in nodes), "M049 — calendarul a selectat altă zi.")
        row, = [n for n in nodes if n.get("clickable") == n.get("enabled") == "true"
                and any(child.get("text") == marker for child in n.iter("node"))]
        require(any(child.get("text") == time for child in row.iter("node")),
                "M049 — ora din calendar nu corespunde sarcinii selectate.")
        suffix = "" if index == 0 else "-2"
        c.capture("calendar" + suffix, HEIGHT)
        c.back()
        require(home("M049-calendar-back" + suffix) == initial_geometry,
                "M049 — revenire diferită din calendar.")
        c.note("home-calendar-day", task=index + 1, date=due.date().isoformat(), time=time, returned=True)
    c.note("home-calendar", deadlines=len(deadlines), duplicates=0, returned=True)


def exercise(owner):
    c.step("M049 · nuntă privată, schiță Bujor și sarcini începute")
    c.sign_in()
    base, initial, tasks, deadlines = prepare(owner)
    theme = qa.api._request(owner, fixture.PREFS)["theme"]
    require(theme in ("light", "system"), "Tema contului nu este luminoasă.")
    w.restore()
    c.step("M049 · recomandarea deschide editorul fără publicare")
    initial_geometry = editor_roundtrip(BASE, "")
    calendar_roundtrips(deadlines, initial_geometry)
    c.step("M049 · sarcină din săptămâna curentă și revenire")
    c.click(TASKS[0])
    w.wait_page("Sarcină", TASKS[0], "În lucru · Prioritate mică", c.TITLE)
    c.capture("task", HEIGHT)
    c.back()
    home()
    c.step("M049 · lista de invitați și revenire")
    c.click("Lista de invitați")
    if POPULATED:
        nodes = w.wait_page("Invitați", "Persoane", COUNT)
        require(any("Dobre" in n.get("text", "") for n in nodes), "M049 — lipsește grupul de control.")
        screenshot(nodes, "guest-list", BASE)
    else:
        w.wait_page(c.TITLE, "Pe cine inviți?", "Adaugă primul invitat")
        c.capture("guest-empty", HEIGHT)
    c.back()
    home()
    c.step("M049 · etapele aceluiași eveniment și revenire")
    c.click("Etapele planului")
    w.wait_page("Plan", c.TITLE, "Etape", "Sarcini", "Calendar")
    c.capture("plan", HEIGHT)
    c.back()
    require(home("M049-back") == initial_geometry, "M049 — geometrie diferită după revenirea din plan.")
    c.step("M049 · telefon, deschiderea aceleiași schițe și revenire")
    try:
        display.configure(PHONE)
        editor_roundtrip(PHONE, "-phone")
    finally:
        display.configure(BASE)
    require(home("M049-restored") == initial_geometry, "M049 — geometrie diferită după restaurare.")
    require(read_tasks(owner, base) == tasks and qa.api._request(owner, fixture.PREFS)["theme"] == theme
            and qa.api._request(owner, base + fixture.SITE) == initial
            and qa.api._request(owner, base + "/rsvp-form") is None
            and not qa.api._request(owner, base + "/campaigns")["items"]
            and not qa.api._request(owner, base + "/invitation-recipients")["items"]
            and not qa.api._request(owner, base + "/plan-proposals")["items"],
            "Schiță, plan sau preferințe modificate după navigare.")
    c.note("verified", profiles=2, tasks=len(tasks), template="bujor", published=False, recipients=0, campaigns=0)
    fixture.account()
    c.click("Deconectare")
    runner.login.welcome()
    runner.login.qa.no_saved_session()


if __name__ == "__main__":
    c.target = Path(sys.argv[1])
    c.target.mkdir(parents=True, exist_ok=False)
    signal.signal(signal.SIGTERM, lambda *_: sys.exit(143))
    try:
        runner.run(exercise, HEIGHT)
        print("PASS M049 · două profiluri, copertă Bujor, editor și revenire, sarcină și etape fără modificări")
    except (Exception, SystemExit) as exc:
        frames = [f.lineno for f in traceback.extract_tb(exc.__traceback__)]
        c.note("failure", error=type(exc).__name__, lines=frames)
        print("FAIL M049", c.stage, type(exc).__name__, frames)
        sys.exit(1)
    finally:
        (c.target / "audit.json").write_text(json.dumps(c.diagnostics, ensure_ascii=False, indent=2))
