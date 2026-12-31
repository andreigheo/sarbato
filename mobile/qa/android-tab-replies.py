#!/usr/bin/env python3
"""M058 → M073 → M058. Aceeași nuntă în tema deschisă la 100% și în cea închisă la 150%."""
from importlib.util import module_from_spec, spec_from_file_location
from pathlib import Path
import signal
import sys
import traceback

from PIL import Image

sys.dont_write_bytecode = True
from android_event_identity_profiles import _swipe
from android_profiles import profile

spec = spec_from_file_location("replies_menu", Path(__file__).with_name("android-more-menu.py"))
menu = module_from_spec(spec)
spec.loader.exec_module(menu)
runner, c, w, qa, ui = menu.runner, menu.c, menu.w, menu.qa, menu.ui
record, require = menu.record, menu.require
CONFIG = ui.PROFILES["compact"]
PEOPLE, REPLIES, LIST = "Invitați", "Confirmări", "Persoane"
GROUP = "Familia Dobre"
NAMES = {first + " Dobre" for first in ("Irina", "Ștefan", "Diana", "Cristian", "Bianca", "Radu")}
HOME = "Acasă · " + c.TITLE
ACCOUNT = "Setări și cont · Ana Dima"
HEADER = {HOME, "Notificări", ACCOUNT,
          "Adaugă persoană sau grup", LIST, "Invitație", REPLIES, *menu.TABS}
DIRECTORY = HEADER | NAMES | {"Mese, meniuri și transport", "Caută în listă", "Caută",
                              "Filtrează și gestionează lista"}
OVERVIEW = HEADER | {GROUP, "Fără răspuns · 6", "Plan de mese", "Meniuri", "Transport și cazare",
                     "Caută persoana sau grupul", "Starea grupului", "Caută"}
CONTROL_IDS = {name: name for name in DIRECTORY | OVERVIEW}
CONTROL_IDS.update({HOME: "Siglă", ACCOUNT: "Cont", GROUP: "Grup"})
CONTROL_IDS.update({name: f"Persoană-{i}" for i, name in enumerate(sorted(NAMES), 1)})


def readback(owner, base):
    guests, groups, replies = (qa.api._request(owner, base + path)
                               for path in ("/guests", "/households", "/rsvp-dashboard"))
    group, = groups["items"]
    row, = replies["items"]
    people = {g["id"]: g["firstName"] + " " + g["lastName"] for g in guests["items"]}
    require(len(guests["items"]) == len(people) == group["guestsCount"] == 6 and
            set(people.values()) == NAMES and group["name"] == row["householdName"] == GROUP and
            all(g["householdId"] == group["id"] == row["householdId"] for g in guests["items"]),
            "M058 — persoane sau grup diferite.")
    require(replies["summary"]["totalGuests"] == replies["summary"]["noResponse"] == 6 and
            row["submission"] is None and len(row["members"]) == 6 and
            {m["guestId"]: m["name"] for m in row["members"]} == people and
            all(m["status"] == "no_response" for m in row["members"]),
            "M073 — răspunsuri neașteptate.")
    record("readback", guests=6, households=1, no_response=6)
    return guests, groups, replies


def label(node, replies):
    if node.get("class") == "android.widget.EditText":
        return "Caută persoana sau grupul" if replies else "Caută în listă"
    if node.get("class") == "android.widget.Spinner":
        return "Starea grupului"
    # directoryGuest and peopleRow put the avatar before the title. Depending
    # on Android's accessibility tree, its initials may be exposed or omitted.
    if node.get("class") == "android.widget.LinearLayout":
        titles = {GROUP} if replies else NAMES
        matches = [child.get("text") for child in node.iter("node") if child.get("text") in titles]
        if matches:
            return matches[0] if len(matches) == 1 else ""
    # The home shortcut is a card. Status rows use a description with the count.
    return node.get("content-desc") or node.get("text") or next(
        (n.get("text") for n in node.iter("node") if n.get("text")), "")


def check_row(node, title):
    texts = [n.get("text") for n in node.iter("node") if n.get("text")]
    initials = "".join(word[0] for word in title.split()).upper()
    if texts and texts[0] == initials:
        texts = texts[1:]
    require(len(texts) >= 2 and texts[0] == title, "Titlu sau descriere de rând lipsă.")
    if title == GROUP:
        members = " ".join(" ".join(texts[1:]).split())
        require(members.count(" · Fără răspuns") == 6 and
                all(name + " · Fără răspuns" in members for name in NAMES),
                "M073 — grupul nu conține cele șase persoane.")
    else:
        require(texts[1:] == [GROUP + " · Fără răspuns"],
                "M058 — asociere sau răspuns diferit pe rând.")


def viewport(nodes):
    scroll, = [n for n in nodes if n.get("class") == "android.widget.ScrollView"]
    rect = left, top, right, bottom = menu.bounds(scroll)
    width, height = menu.dimensions(CONFIG)
    require(0 <= left < right <= width and 0 <= top < bottom <= height,
            "Limitele zonei de derulare depășesc ecranul.")
    return scroll.attrib, rect


def snapshot():
    return [n for n in c.local.snapshot() if n.get("package") == c.local.PKG]


def seek(target, upwards=False):
    for _ in range(24):
        nodes = snapshot()
        scroll, rect = viewport(nodes)
        for node in nodes:
            if node.get("clickable") != "true" or label(node, False) != target:
                continue
            _, y, _, b = menu.bounds(node)
            if rect[1] < y < b < rect[3]:
                menu.measure(node, rect, CONFIG)
                menu.tap(node)
                return
        _swipe(scroll, upwards=upwards)
    raise AssertionError("Comandă negăsită la derulare.")


def scan(frame, replies=False):
    expected = OVERVIEW if replies else DIRECTORY
    active = REPLIES if replies else LIST
    require(ui.display() == CONFIG and not menu._access.bound(), "Profilul de control s-a schimbat.")
    nodes = w.wait_page(c.TITLE if replies else PEOPLE, LIST, REPLIES)
    seen, captions = set(), set()
    for index in range(24):
        scroll, rect = viewport(nodes)
        filename = f"{frame}-compact-{index:02d}.png"
        menu.capture(nodes, filename, CONFIG)
        with Image.open(c.target / filename) as image:
            histogram = image.crop(rect).convert("L").histogram()
        dark = sum(histogram[:100]) / sum(histogram)
        require(dark >= .60, "Tema închisă nu acoperă pagina.")
        captions.update(n.get("text") for n in nodes if n.get("text"))
        boxes = {}
        for node in nodes:
            if node.get("clickable") != "true":
                continue
            x, y, r, b = menu.bounds(node)
            # A clipped row is counted only in another, overlapping viewport.
            if not rect[1] < y < b < rect[3]:
                continue
            key = label(node, replies)
            c.note("target", image=filename, control=CONTROL_IDS.get(key, "necunoscut"),
                   kind=node.get("class"), bounds=(x, y, r, b),
                   text_nodes=sum(bool(n.get("text")) for n in node.iter("node")))
            require(key in expected and key not in boxes, "Acțiune necunoscută sau duplicată.")
            if key in (LIST, "Invitație", REPLIES, *menu.TABS):
                require(node.get("selected") == str(key in (active, PEOPLE)).lower(),
                        "Selecția filei nu corespunde paginii.")
            if key in NAMES or key == GROUP:
                check_row(node, key)
            require(all(r <= x0 or x >= r0 or b <= y0 or y >= b0 for x0, y0, r0, b0 in boxes.values()),
                    "Acțiuni suprapuse.")
            boxes[key] = menu.measure(node, rect, CONFIG)
        seen.update(boxes)
        record("geometry", image=filename, viewport=rect,
               controls={CONTROL_IDS[key]: box for key, box in boxes.items()}, dark=round(dark, 3),
               missing=sorted(CONTROL_IDS[key] for key in expected - seen))
        if menu.MORE in boxes:
            require(set(menu.TABS) <= boxes.keys() and expected == seen, "Acțiuni inaccesibile la derulare.")
            required = {"0 din 6", "Răspunsuri pe grupuri", "Caută persoana sau grupul",
                        "Starea grupului", "Toate grupurile"} if replies else {"6 persoane", *NAMES}
            require(required <= captions, "Număr, filtru sau persoane lipsă.")
            record("walk", page=frame, actions=len(seen), frames=index + 1, guests=6)
            return
        _swipe(scroll)
        nodes = snapshot()
    raise AssertionError("Nu s-a ajuns la ultima acțiune.")


def set_theme(owner, theme):
    qa.api._request(owner, "/me/preferences", method="PATCH", csrf=qa.workspace.csrf(owner),
                    body={"theme": theme})
    require(qa.api._request(owner, "/me/preferences")["theme"] == theme, "Tema nu s-a salvat.")


def reference_page(replies=False):
    markers = ("0 din 6", "participă") if replies else ("6 persoane",)
    nodes = w.wait_page(c.TITLE if replies else PEOPLE, LIST, "Invitație", REPLIES, *markers)
    rect, _ = menu.navigation(nodes, PEOPLE, menu.BASE)
    selected = REPLIES if replies else LIST
    controls = {}
    for key in (LIST, "Invitație", REPLIES):
        button, = [n for n in nodes if n.get("class") == "android.widget.Button" and n.get("text") == key]
        require(button.get("clickable") == "true" and button.get("selected") == str(key == selected).lower(),
                "Fila interioară este inactivă sau selecția este incorectă.")
        menu.measure(button, rect, menu.BASE)
        controls[key] = button
    return nodes, rect, controls


def reference():
    c.step("M073 · Confirmări la 500 × 1055 în tema deschisă")
    menu.tap(menu.home(menu.BASE)[PEOPLE])
    _, _, buttons = reference_page()
    menu.tap(buttons[REPLIES])
    nodes, rect, _ = reference_page(replies=True)
    require(ui.display() == menu.BASE and not menu._access.bound(), "Profilul de referință s-a schimbat.")
    menu.capture(nodes, "M073.png", menu.BASE)
    with Image.open(c.target / "M073.png") as image:
        histogram = image.crop(rect).convert("L").histogram()
    light = sum(histogram[156:]) / sum(histogram)
    require(light >= .60, "Tema deschisă nu acoperă pagina.")
    record("reference", image="M073.png", viewport=rect, light=round(light, 3), selected=REPLIES)
    c.back()
    reference_page()


def exercise(owner):
    require(ui.display() == menu.BASE and not menu._access.bound(), "Profil inițial diferit.")
    workspace = menu.prepare(owner)
    base = "/workspaces/" + workspace
    before = readback(owner, base)
    set_theme(owner, "light")
    c.sign_in(expected=menu.events.LIST)
    w.wait_page(menu.events.LIST, c.TITLE, menu.WEDDING.display_date, menu.WEDDING.location)
    c.click(c.TITLE)
    reference()
    require(readback(owner, base) == before, "Datele s-au schimbat la verificarea în tema deschisă.")
    # Reload the same mobile session to pick up the owner's updated preference.
    set_theme(owner, "dark")
    w.restore()
    menu.home(menu.BASE)
    try:
        with profile("compact"):
            c.step("M058 · deschiderea listei la 150%")
            c.screen(c.TITLE)
            seek(PEOPLE)
            scan("M058")
            c.step("M073 · Confirmări și membrii grupului")
            seek(REPLIES, upwards=True)
            scan("M073", replies=True)
            c.step("M058 · Înapoi din Confirmări și recitirea listei")
            c.back()
            scan("M058-return")
            require(readback(owner, base) == before, "Datele listei sau răspunsurile s-au schimbat.")
            c.back()
            c.screen(c.TITLE)
    finally:
        record("restored", config=ui.display())
    require(ui.display() == menu.BASE and not menu._access.bound(), "Profil nerestaurat.")
    menu.home(menu.BASE)
    c.back()
    w.wait_page(menu.events.LIST, c.TITLE)
    menu.verify(owner, workspace)
    menu.verify_tabs(owner, base)
    c.click("Deconectare")
    runner.login.welcome()
    runner.login.qa.no_saved_session()
    record("verified", unchanged=True, returned=True, logout=True)


if __name__ == "__main__":
    if len(sys.argv) != 2:
        sys.exit("Utilizare — android-tab-replies.py OUT")
    c.target = Path(sys.argv[1])
    c.target.mkdir(parents=True, exist_ok=False)
    signal.signal(signal.SIGTERM, lambda *_: sys.exit(143))
    try:
        runner.run(exercise, 1055)
        print("PASS M058 → M073 → M058 · text 150%, temă închisă, șase persoane păstrate. M073 la 100% în tema deschisă.")
    except (Exception, SystemExit) as exc:
        lines = [(Path(f.filename).name, f.lineno) for f in traceback.extract_tb(exc.__traceback__)]
        record("failure", error=type(exc).__name__, lines=lines)
        print("FAIL M058/M073", c.stage, type(exc).__name__, lines, flush=True)
        sys.exit(1)
