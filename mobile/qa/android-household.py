#!/usr/bin/env python3
"""M060 · cele patru pictograme ale grupului, destinațiile și revenirea."""
from importlib.util import module_from_spec, spec_from_file_location
from pathlib import Path
from urllib.request import Request
from uuid import UUID, uuid4
import json
import secrets
import signal
import sys
import traceback

from PIL import Image

sys.dont_write_bytecode = True
from android_event_identity_profiles import _swipe

spec = spec_from_file_location("household_menu", Path(__file__).with_name("android-more-menu.py"))
menu = module_from_spec(spec)
spec.loader.exec_module(menu)
runner, c, w, qa, ui = menu.runner, menu.c, menu.w, menu.qa, menu.ui
record, require = menu.record, menu.require
COMPACT = ("640x1136", "320", "1.3", "no", False)
PEOPLE = "Participanți"
menu.TABS = (menu.HOME, "Plan", PEOPLE, "Buget", menu.MORE)
c.TITLE = "Forum" + secrets.token_hex(4)
c.GROUP = "Familia Pop"
NAMES = (c.PERSON, "Mihai Pop")
ACTIONS = {
    "Invitație": ("Distribuire", "Invitație nepublicată"),
    "Transport": ("Transport", "Cereri · 0"),
    "Cazare": ("Cazare", "Sejururi", "Proprietăți"),
    "Mese": ("Planul meselor", "Nu ai creat încă un plan de mese."),
}


def fixture(owner):
    require(not qa.api._request(owner, "/workspaces"), "Contul inițial nu este gol.")
    base, grants = w.prepare(owner, dated=True)
    require({"guest.read", "guest.write", "guest.read_pii", "invitation.read", "transport.read",
             "accommodation.read", "seating.read", "rsvp.read"} <= grants, "Acces incomplet.")

    def create(path, body):
        req = Request(qa.api._BASE + base + path, method="POST", data=json.dumps(body).encode(),
                      headers={"Content-Type": "application/json", "Idempotency-Key": str(uuid4()),
                               "X-CSRF-Token": qa.workspace.csrf(owner)})
        with owner.open(req, timeout=16) as response:
            row = json.load(response)["data"]
            require(response.status == 201 and row["workspaceId"] == base.split("/")[-1],
                    "Creare neconfirmată în conferința privată.")
            return str(UUID(row["id"]))

    group = create("/households", dict(name=c.GROUP, side="COMMON", preferredLanguage="ro"))
    people = {create("/guests", dict(firstName=first, lastName=last, householdId=group,
                                     needsTransport=False, needsAccommodation=False)): first + " " + last
              for first, last in (name.split() for name in NAMES)}

    def readback():
        event, = qa.api._request(owner, "/workspaces")
        require(event["title"] == c.TITLE and event["eventType"] == "conference"
                and base == "/workspaces/" + event["id"], "Alt eveniment.")
        w.assert_empty(owner, base)
        def read(path):
            return qa.api._request(owner, base + path)

        household, = read("/households")["items"]
        require(household["id"] == group and household["name"] == c.GROUP and household["guestsCount"] == 2
                and {p["id"] for p in read("/guests")["items"]} == people.keys(), "Alt grup sau alți membri.")
        guests = [read("/guests/" + key) for key in people]
        for person in guests:
            require(person["workspaceId"] == event["id"] and person["householdId"] == group
                    and person["firstName"] + " " + person["lastName"] == people[person["id"]]
                    and person["status"] == "active" and not person["email"] and not person["phone"]
                    and not person["communication"], "Membru, contact sau comunicări neașteptate.")
        for path in ("/seating-plans", "/transport-plans", "/accommodation-properties",
                     "/accommodation-stays", "/transport-requests", "/accommodation-requests"):
            require(not read(path)["items"], "Date logistice neașteptate.")
        replies = read("/rsvp-dashboard")
        require(replies["summary"]["noResponse"] == 2, "Răspunsuri neașteptate.")
        record("readback", households=1, participants=2, invitations=0, replies=0)
        return household, guests, replies

    return readback


def open_group(config):
    nodes = w.wait_page(c.TITLE, "PLANUL TĂU")
    _, tabs = menu.navigation(nodes, menu.HOME, config)
    menu.tap(tabs[PEOPLE])
    nodes = w.wait_page(PEOPLE, "Persoane", "2 persoane", c.PERSON)
    viewport, _ = menu.navigation(nodes, PEOPLE, config)
    row, = [n for n in nodes if n.get("clickable") == "true" and
            any(child.get("text") == c.PERSON for child in n.iter("node"))]
    menu.measure(row, viewport, config)
    menu.tap(row)
    w.wait_page(c.PERSON, c.GROUP, "Adult")
    c.back()
    return group_page()


def group_page():
    return w.wait_page(c.GROUP, *NAMES, "Confirmări · 0 din 2", "ORGANIZARE")


def links(config, suffix, nodes):
    """Only turn visible ink inside the left icon slot into a tap point."""
    seen = {}
    for index in range(8):
        scroll, = [n for n in nodes if n.get("class") == "android.widget.ScrollView"]
        viewport = menu.bounds(scroll)
        filename = "M060" + suffix + (f"-{index}" if index else "") + ".png"
        menu.capture(nodes, filename, config)
        with Image.open(c.target / filename) as image:
            ink = image.convert("L").point(lambda v: 255 if v < 155 else 0)
        previous_bottom = viewport[1]
        for node in nodes:
            if node.get("clickable") != "true":
                continue
            labels = [child.get("text") for child in node.iter("node") if child.get("text")]
            if not labels or labels[0] not in ACTIONS:
                continue
            key = labels[0]
            x, y, r, b = menu.bounds(node)
            if not viewport[1] < y < b < viewport[3] or key in seen:
                continue
            menu.measure(node, viewport, config)
            require(y >= previous_bottom, "Acțiunile grupului se suprapun.")
            previous_bottom = b
            expected = {"Invitație": ["Nepregătită"], "Mese": []}.get(key, ["Solicitări · 0"])
            require(labels[1:] == expected, "Detaliul acțiunii diferă.")
            label, = [child for child in node.iter("node") if child.get("text") == key]
            end = menu.bounds(label)[0]
            require(x < end < r, "Spațiul pentru pictogramă lipsește.")
            box = ink.crop((x, y + 2, end, b - 2)).getbbox()
            require(box and box[0] > 0 and box[2] < end - x, "Pictogramă lipsă sau tăiată.")
            left, top, right, bottom = box
            point = (x + (left + right) // 2, y + 2 + (top + bottom) // 2)
            seen[key] = point
            record("icon", action=key, image=filename, bounds=(x, y, r, b), tap=point,
                   width=right-left, height=bottom-top)
        if len(seen) == len(ACTIONS):
            require(tuple(seen) == tuple(ACTIONS), "Ordinea acțiunilor diferă.")
            return seen
        # Only the reference profile taps the recorded coordinates. Never
        # reuse a target from a different viewport after a swipe.
        require(config != menu.BASE, "Cele patru comenzi nu încap pe profilul de referință.")
        _swipe(scroll.attrib)
        nodes = [n for n in c.local.snapshot() if n.get("package") == c.local.PKG]
    raise AssertionError("Acțiuni inaccesibile în fișa grupului.")


def back_from(key):
    c.back()
    # Older builds exit to the global module. Keep testing the remaining
    # actions while tracking any loss of the household context separately.
    fallback = "Biblioteca de modele" if key == "Invitație" else "Logistică"
    deadline = c.monotonic() + 26
    while c.monotonic() < deadline:
        nodes = [n for n in c.local.snapshot() if n.get("package") == c.local.PKG]
        titles = [n.get("text") for n in nodes if n.get("class") == "android.widget.TextView" and n.get("text")]
        if titles and titles[0] == c.GROUP:
            record("back", action=key, destination="M060")
            return group_page()
        if fallback in titles:
            record("back", action=key, destination=fallback)
            c.back()
            if fallback == "Logistică":
                w.more()
                c.back()
            w.home()
            return None
        c.sleep(.3)
    raise AssertionError("Destinație necunoscută la revenire.")


def exercise(owner):
    require(ui.display() == menu.BASE and not menu._access.bound(), "Profil inițial diferit.")
    readback = fixture(owner)
    original = readback()
    c.sign_in(expected=menu.events.LIST)
    w.wait_page(menu.events.LIST, c.TITLE)
    c.click(c.TITLE)
    w.home()
    lost = []
    try:
        for config in (menu.PHONE, COMPACT, menu.BASE):
            ui.configure(config)
            c.step("M060 · fișa grupului · " + config[0])
            nodes = open_group(config)
            if config != menu.BASE:
                links(config, "-" + config[0], nodes)
                c.back()
                w.wait_page(PEOPLE, "Persoane", "2 persoane")
                c.back()
                w.home()
                continue
            for index, (key, (title, *markers)) in enumerate(ACTIONS.items()):
                c.step("M060 · pictograma " + key)
                if nodes is None:
                    nodes = open_group(config)
                points = links(config, f"-return-{index}" if index else "", nodes)
                c.local.tap(*points[key])
                nodes = w.wait_page(title, c.TITLE, *markers)
                menu.capture(nodes, f"M060-open-{index}.png", config)
                record("opened", action=key, page=title)
                nodes = back_from(key)
                if nodes is None:
                    lost.append(key)
                require(readback() == original, "Date modificate după deschiderea acțiunii.")
            if nodes is not None:
                c.back()
                w.wait_page(PEOPLE, "Persoane", "2 persoane")
                c.back()
                w.home()
    finally:
        if ui.display() != menu.BASE:
            ui.configure(menu.BASE)
        record("restored", config=ui.display())
    c.back()
    w.wait_page(menu.events.LIST, c.TITLE)
    c.click("Deconectare")
    runner.login.welcome()
    runner.login.qa.no_saved_session()
    record("route", opened=4, lost_context=lost, unchanged=True, logout=True)
    require(not lost, "Înapoi părăsește fișa grupului.")


if __name__ == "__main__":
    if len(sys.argv) != 2:
        sys.exit("Utilizare — android-household.py OUT")
    c.target = Path(sys.argv[1])
    c.target.mkdir(parents=True, exist_ok=False)
    signal.signal(signal.SIGTERM, lambda *_: sys.exit(143))
    try:
        runner.run(exercise, 1055)
        print("PASS M060 · patru pictograme, trei profiluri, deschidere și revenire fără scrieri.")
    except (Exception, SystemExit) as exc:
        lines = [(Path(f.filename).name, f.lineno) for f in traceback.extract_tb(exc.__traceback__)]
        record("failure", error=type(exc).__name__, lines=lines)
        print("FAIL M060", c.stage, type(exc).__name__, lines, flush=True)
        sys.exit(1)
