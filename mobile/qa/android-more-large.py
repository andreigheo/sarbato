#!/usr/bin/env python3
"""M094 · conferință cu nume lung, text 200%, temă închisă, fără bara fixă."""
from importlib.util import module_from_spec, spec_from_file_location
import json
from pathlib import Path
import signal
import sys
import traceback
from urllib.request import Request
from uuid import UUID, uuid4

from PIL import Image

sys.dont_write_bytecode = True
spec = spec_from_file_location("large_menu", Path(__file__).with_name("android-more-menu.py"))
menu = module_from_spec(spec)
spec.loader.exec_module(menu)
c, w, qa, require = menu.c, menu.w, menu.qa, menu.require
ui, record = menu.ui, menu.record
LARGE = ("640x1136", "320", "2.0", "yes", False)
c.TITLE = "Forumul de educație și cultură pentru comunitățile din Transilvania și Bucovina"
EVENT = menu.events.EVENTS[2]._replace(title=c.TITLE, date="2027-09-12",
                                     display_date="12 septembrie 2027", location="Brașov")
DETAIL = " · ".join((EVENT.title, EVENT.display_date, EVENT.location))
ORDER = ("Sarbato", *menu.HEADER[:2], menu.MORE, DETAIL, menu.HEADER[2],
         "ORGANIZARE", *menu.ROWS[:4], "SPAȚIUL MEU", *menu.ROWS[4:])
COMMANDS = menu.HEADER + menu.ROWS


def prepare(owner):
    require(not qa.api._request(owner, "/workspaces"), "Contul inițial are deja evenimente.")
    data = dict(title=EVENT.title, eventType=EVENT.kind, organizerName="Test Mobil", eventDate=EVENT.date,
                location=EVENT.location, timezone="Europe/Bucharest")
    request = Request(qa.api._BASE + "/workspaces", method="POST", data=json.dumps(data).encode(),
                      headers={"Content-Type": "application/json", "Idempotency-Key": str(uuid4()),
                               "X-CSRF-Token": qa.workspace.csrf(owner)})
    with owner.open(request, timeout=16) as response:
        require(response.status == 201, "Conferința nu a fost creată.")
        event = json.load(response)["data"]
    menu.events.verify_event(event, EVENT)
    return "/workspaces/" + str(UUID(event["id"]))


def readback(owner, base):
    event, = qa.api._request(owner, "/workspaces")
    menu.events.verify_event(event, EVENT)
    prefs = qa.api._request(owner, "/me/preferences")
    require(base == "/workspaces/" + event["id"] and prefs["theme"] == "system",
            "Eveniment diferit sau tema contului nu urmează sistemul.")
    w.assert_empty(owner, base)
    return (event, prefs, *(qa.api._request(owner, base + path)
            for path in ("/onboarding", "/budget", "/guests", "/tasks")))


def snapshot():
    return [n for n in c.local.snapshot() if n.get("package") == c.local.PKG]


def frame(nodes):
    scroll, = [n for n in nodes if n.get("class") == "android.widget.ScrollView"]
    rect = left, top, right, bottom = menu.bounds(scroll)
    width, height = menu.dimensions(LARGE)
    require(0 <= left < right <= width and 0 <= top < bottom and 48 <= height-bottom < 96,
            "Zona de derulare este acoperită sau rezervă încă loc pentru bara fixă.")
    require(not any(n.get("class") == "android.widget.Button" and
                    (menu.bounds(n)[1] >= bottom or n.get("selected") == "true") for n in nodes),
            "Bară fixă sau selecție rămasă la 200%.")
    return scroll, rect


def capture(nodes, filename, rect):
    menu.capture(nodes, filename, LARGE)
    with Image.open(c.target / filename) as source:
        histogram = source.crop(rect).convert("L").histogram()
    fraction = sum(histogram[:100]) / sum(histogram)
    record("appearance", png=filename, darkArea=round(fraction, 3))
    require(fraction > .60, "Tema întunecată nu acoperă zona de conținut.")


def open_from_home():
    nodes = w.wait_page(c.TITLE)
    for index in range(16):
        scroll, rect = frame(nodes)
        require(not any(n.get("text") == "Acasă" and n.get("class") == "android.widget.Button"
                        for n in nodes), "Fila Acasă este încă fixă.")
        buttons = [n for n in nodes if n.get("class") == "android.widget.Button" and n.get("text") == menu.MORE]
        if buttons and c.login.roles.inside(buttons[0].attrib, rect):
            button, = buttons
            box = menu.measure(button, rect, LARGE)
            require(index > 0, "Accesul prin derulare nu a fost exercitat.")
            capture(nodes, "M094-large-entry.png", rect)
            record("home-entry", swipes=index, bounds=box, fixedBar=False)
            menu.tap(button)
            return
        c.login.roles.swipe(scroll.attrib)
        nodes = snapshot()
    raise RuntimeError("Mai mult nu a fost găsit în conținutul Acasă.")


def key(label):
    return "detalii" if label == DETAIL else label


def measure(nodes):
    scroll, rect = frame(nodes)
    boxes, full = {}, {}
    for node in nodes:
        label = node.get("content-desc") or node.get("text")
        if not label and node.get("clickable") != "true":
            continue
        require(label in ORDER and label not in boxes, "Element neașteptat sau duplicat în M094.")
        kind = ("ImageButton" if label == "Notificări" else "Button" if label in COMMANDS else
                "ImageView" if label == "Sarbato" else "TextView")
        require(node.get("class") == "android.widget." + kind and
                (node.get("clickable") == "true") == (label in COMMANDS), "Rol incorect în meniu.")
        box = x, y, r, b = menu.bounds(node)
        require(rect[0] <= x < r <= rect[2] and rect[1] <= y < b <= rect[3] and
                all(x >= r0 or r <= x0 or y >= b0 or b <= y0 for x0, y0, r0, b0 in boxes.values()),
                "Elemente suprapuse sau ieșite din zona sigură.")
        boxes[label] = box
        if c.login.roles.inside(node.attrib, rect):
            menu.measure(node, rect, LARGE)
            full[label] = node
    require(boxes and tuple(boxes) == tuple(label for label in ORDER if label in boxes),
            "Ordinea elementelor nu corespunde meniului.")
    return scroll, rect, boxes, full


def walk():
    c.step("M094 · conținut întreg la 200% și ultima acțiune")
    nodes = w.wait_page(menu.MORE, DETAIL)
    reached = set()
    for index in range(14):
        scroll, rect, boxes, full = measure(nodes)
        if index == 0:
            initial = boxes
            require(all(label in full for label in ORDER[:5]) and "Setări" not in full,
                    "Antet incomplet sau derulare neexercitată.")
            require(boxes[DETAIL][3] - boxes[DETAIL][1] > 3 * 48,
                    "Numele lung, data și orașul nu au loc pe mai multe rânduri.")
        reached.update(full)
        filename = f"M094-large-{index:02d}.png"
        capture(nodes, filename, rect)
        record("layout", png=filename, viewport=rect, visible={key(k): v for k, v in boxes.items()},
               complete=[key(k) for k in full], fixedBar=False)
        if "Setări" in full:
            require(index > 0 and reached == set(ORDER), "Unele texte sau controale nu au fost văzute integral.")
            menu.tap(full["Setări"])
            return initial
        c.login.roles.swipe(scroll.attrib)
        nodes = snapshot()
    raise RuntimeError("Ultimul rând nu este accesibil.")


def back_to_home(initial):
    c.step("M094 · Setări și revenire fără editare")
    nodes = w.wait_page("Setări și cont", "Test Mobil", "Profil")
    _, rect = frame(nodes)
    back, = [n for n in nodes if n.get("content-desc") == "Înapoi"]
    menu.measure(back, rect, LARGE)
    capture(nodes, "M094-large-settings.png", rect)
    menu.tap(back)
    nodes = w.wait_page(menu.MORE, DETAIL)
    _, rect, boxes, _ = measure(nodes)
    require(initial == boxes and ui.display() == LARGE, "Geometria la revenire sau profilul diferă.")
    capture(nodes, "M094-large-return.png", rect)
    record("returned", last="Setări", controls=len(COMMANDS), headerRestored=True)
    c.back()
    frame(w.wait_page(c.TITLE))


def exercise(owner):
    c.step("M094 · conferință privată cu titlu lung")
    require(ui.display() == menu.BASE and not menu._access.bound(), "Profil inițial incorect.")
    base = prepare(owner)
    c.sign_in(expected=menu.events.LIST)
    w.wait_page(menu.events.LIST, c.TITLE)
    c.click(c.TITLE)
    w.home()
    before = readback(owner, base)
    try:
        ui.configure(LARGE)
        c.step("M094 · acces din Acasă fără bară fixă")
        open_from_home()
        back_to_home(walk())
    finally:
        ui.configure(menu.BASE)
        record("restored", config=ui.display())
    w.home()
    c.back()
    w.wait_page(menu.events.LIST, c.TITLE)
    require(readback(owner, base) == before, "Conferința, preferințele sau datele organizatorului s-au schimbat.")
    c.click("Deconectare")
    c.login.welcome()
    c.login.qa.no_saved_session()
    record("verified", large=LARGE, unchanged=True, logout=True, eventTitleLength=len(c.TITLE))


if __name__ == "__main__":
    if len(sys.argv) != 2:
        sys.exit("Utilizare — android-more-large.py OUT")
    c.target = Path(sys.argv[1])
    c.target.mkdir(mode=0o700, parents=True, exist_ok=False)
    signal.signal(signal.SIGTERM, lambda *_: sys.exit(143))
    try:
        menu.runner.run(exercise, 1055)
        print("PASS M094 · text 200%, temă închisă, nume lung, ultimul rând și revenire fără modificări.")
    except (Exception, SystemExit) as exc:
        frames = [(Path(f.filename).name, f.lineno) for f in traceback.extract_tb(exc.__traceback__)]
        record("failure", error=type(exc).__name__, lines=frames)
        print("FAIL M094 large", c.stage, type(exc).__name__, frames, flush=True)
        sys.exit(1)
