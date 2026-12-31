#!/usr/bin/env python3
"""M184–186. Private assignments, two consenting synthetic file selections, no gallery release."""
from datetime import datetime, timedelta, timezone
from http.client import HTTPConnection
from importlib.util import module_from_spec, spec_from_file_location
import json
from pathlib import Path
import re
import signal
import sys
import traceback
from time import monotonic, sleep
from urllib.request import Request
from uuid import UUID, uuid4
from zoneinfo import ZoneInfo

sys.dont_write_bytecode = True
spec = spec_from_file_location("guide_gallery", Path(__file__).with_name("android-gallery-flow.py"))
gallery = module_from_spec(spec)
spec.loader.exec_module(gallery)
runner, c, w, qa, require = gallery.runner, gallery.c, gallery.w, gallery.qa, gallery.require
g = gallery.guest
g.rotation, g.login = c.rotation, runner.login
g.GROUP, g.NAMES, g.ILLUSTRATED = "Familia Pop", ("Ioana Pop", "Mihai Pop"), True
picker = gallery.load("android-scan-flow")
picker.c = picker.media.c = c
TABLE_ONLY = sys.argv[2:] == ["table"]
PHOTO_RETURN = sys.argv[2:] == ["photos"]
HEIGHT = 1055 if TABLE_ONLY else 1056
MENUS = ("Vegetarian", "Clasic")
PICKUP, ARRIVAL = "Gara Brașov", "Casa din Brașov"
HOTEL, ROOM = "Hotel Test", "Camera 12"
TABLE = "Masa 4"
CONSENT = "Am acordul persoanelor din fotografii."
SEND = "Trimite 2 fotografii"
GUIDE = "Ghidul zilei"


def write(owner, base, path, values, version=None, method="POST"):
    headers = {"Content-Type": "application/json", "X-CSRF-Token": qa.workspace.csrf(owner),
               "Idempotency-Key": str(uuid4())}
    if version is not None:
        headers["If-Match"] = str(version)
    req = Request(qa.api._BASE + base + path, method=method, headers=headers, data=json.dumps(values).encode())
    with owner.open(req, timeout=16) as response:
        require(response.status in (200, 201), "Datele de test nu au fost acceptate.")
        return json.load(response)["data"]


def confirm(owner, base, group, people, link):
    menu_ids = [str(UUID(write(owner, base, "/menus", dict(name=name, audience="ADULT",
                          status="ACTIVE", position=i))["id"])) for i, name in enumerate(MENUS)]
    form = qa.api._request(owner, base + "/rsvp-form")
    config = dict(form["published"]["config"], menuSelection=True)
    draft = write(owner, base, "/rsvp-form", dict(config=config), form["version"], "PUT")
    write(owner, base, "/rsvp-form/publish", {}, draft["version"])
    before = g.public_read(link, "rsvp/bootstrap")
    event, = before["events"]
    require(before["household"]["id"] == group and event["title"] == w.SESSION and event["rsvpEnabled"]
            and {row["id"] for row in before["menus"]} == set(menu_ids)
            and {row["id"] for row in before["household"]["members"]} == set(people)
            and before["rsvp"]["submissionId"] is None, "Grupul privat nu corespunde.")
    payload = dict(token=link.split("?token=", 1)[1], version=before["rsvp"]["version"],
                   idempotencyKey=str(uuid4()), members=[dict(guestId=person, menuId=menu,
                   events=[dict(eventId=event["id"], attendance="CONFIRMED")]) for person, menu in zip(people, menu_ids)])
    host, port = c.rotation.API
    require(host == "127.0.0.1" and port != 4000, "API privată neidentificată.")
    connection = HTTPConnection(host, port, timeout=16)
    try:
        connection.request("PUT", "/api/v1/guest/rsvp", json.dumps(payload).encode(),
                           {"Content-Type": "application/json"})
        response = connection.getresponse()
        require(response.status == 200 and json.load(response)["version"] == payload["version"] + 1,
                "Prezența sintetică nu a fost confirmată.")
    finally:
        connection.close()
    rsvp = g.public_read(link, "rsvp/bootstrap")["rsvp"]
    require({s["guestId"]: s["menuId"] for s in rsvp["selections"]} == dict(zip(people, menu_ids)),
            "Meniurile participanților diferă.")
    return event, rsvp


def allocate(owner, base, group, people, link, event):
    def get(path):
        return qa.api._request(owner, base + path)

    def create(path, **values):
        return str(UUID(write(owner, base, path, values)["id"]))

    def assign(plan, entries, key="assignments"):
        result = write(owner, base, plan + "/" + key, {key: entries}, get(plan)["version"], "PUT")
        require(result["changed"] == 2, "Alocări incomplete.")

    moment = event["id"]
    venue = create("/venue-spaces", weddingEventId=moment, name="Sala Test",
                   widthUnits=100, heightUnits=70, unit="arbitrary_grid")
    seating = "/seating-plans/" + create("/seating-plans", name="Plan Test", venueSpaceId=venue, weddingEventId=moment)
    table = create(seating + "/tables", name=TABLE, label=TABLE, shape="round", capacity=8, x=50, y=50,
                   width=84, height=84, position=0,
                   seats=[dict(position=i, label=str(i+1), status="available") for i in range(8)])
    row, = get(seating)["tables"]
    seats = {seat["label"]: seat["id"] for seat in row["seats"]}
    assign(seating, [dict(guestId=person, tableId=table, seatId=seats[str(i + 2)]) for i, person in enumerate(people)])
    zone = ZoneInfo(event["timezone"])
    at = datetime.fromisoformat(event["startAt"].replace("Z", "+00:00")).astimezone(zone)
    departure = at.replace(hour=18, minute=15, second=0, microsecond=0).astimezone(timezone.utc)
    transport = "/transport-plans/" + create("/transport-plans", weddingEventId=moment, name="Drum Test")
    vehicle = create(transport + "/vehicles", name="Autobuz Test", vehicleType="bus", capacity=2)
    route = create(transport + "/routes", name="Ruta A", vehicleId=vehicle, direction="to_event",
                   originName=PICKUP, destinationName=ARRIVAL, departureAt=departure.strftime("%Y-%m-%dT%H:%M:%SZ"),
                   arrivalAt=(departure + timedelta(minutes=30)).strftime("%Y-%m-%dT%H:%M:%SZ"))
    assign(transport, [dict(routeId=route, guestId=person, seatCount=1, overrideReason="Test local") for person in people])
    hotel = create("/accommodation-properties", name=HOTEL, type="hotel", address="Strada Test",
                   city="Brașov", country="Romania")
    room = create("/accommodation-properties/" + hotel + "/rooms", name=ROOM, capacityAdults=2, capacityChildren=0)
    dates = dict(checkInDate=at.date().isoformat(), checkOutDate=(at.date() + timedelta(days=1)).isoformat())
    stay = "/accommodation-stays/" + create("/accommodation-stays", name="Sejur Test", propertyId=hotel, **dates)
    assign(stay, [dict(roomId=room, guestId=person, householdId=group, overrideReason="Test local", **dates)
                  for person in people], "allocations")

    # Only the token-bound household may see these assignments. No public page or recipient delivery.
    plans = {"seating": seating, "transport": transport, "accommodation": stay}
    visible = set()
    for key, path in plans.items():
        operations = gallery.guest_call(link, "bootstrap")["operations"]
        require({name for name in plans if operations[name]} == visible, "Un plan în lucru a devenit vizibil.")
        current = get(path)
        write(owner, base, path + "/publish", {}, current["version"])
        require(get(path)["status"] == "published", "Plan neconfirmat.")
        visible.add(key)
    ops = gallery.guest_call(link, "bootstrap")["operations"]
    def instant(raw):
        parsed = datetime.fromisoformat(raw.replace("Z", "+00:00"))
        return parsed if parsed.tzinfo else parsed.replace(tzinfo=timezone.utc)
    require(all(instant(r["departureAt"]) == departure and
                instant(r["arrivalAt"]) == departure + timedelta(minutes=30)
                for r in ops["transport"]), "Orele de transport diferă de valorile publicate.")
    require(all(len(ops[key]) == 2 and {r["guestId"] for r in ops[key]} == set(people) for key in plans)
            and {r["guestId"]: r["seatLabel"] for r in ops["seating"]} == dict(zip(people, ("2", "3")))
            and all(r["tableLabel"] == TABLE for r in ops["seating"])
            and all(r["routeId"] == route and r["originName"] == PICKUP and r["destinationName"] == ARRIVAL
                    for r in ops["transport"])
            and all(r["propertyName"] == HOTEL and r["roomName"] == ROOM for r in ops["accommodation"]),
            "Alocările personale nu corespund.")
    c.note("verified-plans", members=2, drafts_hidden=True, plans=3)


def person(expected, page):
    def selected():
        rows = [n for n in c.rotation.snapshot() if n.get("content-desc", "").endswith(" · Alege persoana din grup")]
        require(len(rows) == 1 and rows[0].get("enabled") == "true", "Selectorul persoanei lipsește.")
        return rows[0]

    w.wait_page(page)
    item = selected()
    label = expected + " · Alege persoana din grup"
    if item.get("content-desc") != label:
        c.rotation.tap(item)
        c.screen("Pentru cine?")
        c.click(expected)
        deadline = monotonic() + 18
        while monotonic() < deadline:
            if any(n.get("content-desc") == label for n in c.rotation.snapshot()):
                break
            sleep(.25)
    require(selected().get("content-desc") == label, "Alt participant a fost selectat.")


def guide():
    c.step("M184 · traseu și anulare înainte de aplicația de hărți")
    c.click(GUIDE)
    try:
        nodes = w.wait_page(GUIDE)
    except c.rotation.Failure:
        nodes = [n for n in c.local.snapshot() if n.get("package") == c.local.PKG]
        known = (GUIDE, "Direct", "Cum ajung", "Locul meu și transportul", "Fotografii",
                 "Invitație indisponibilă", "Reîncarcă", "Prezență confirmată", "Se verifică…")
        c.note("guide-page", count=len(nodes), markers=[x for x in known if any(
            n.get("text") == x for n in nodes)])
        if nodes and any(n.get("text") in known for n in nodes):
            c.capture("guide-incomplete", HEIGHT)
        raise
    c.capture("guide", HEIGHT)
    c.inspect_controls((c.TITLE, g.GROUP + " · 2 persoane"), nodes)
    c.click("Cum ajung")
    person(g.NAMES[0], "Cum ajung")
    c.controls("Îmbarcare · " + PICKUP)
    c.controls("Coborâre · " + ARRIVAL)
    stops = [n.get("text", "") for n in c.rotation.snapshot()]
    c.capture("M184", HEIGHT)
    require(any(t.startswith("Plecare · ") and "18:15" in t for t in stops)
            and any(t.startswith("Sosire · ") and "18:45" in t for t in stops), "Orar local diferit.")
    c.click("Ruta A")
    _, nodes = c.intents.wait_for(c.local, "Button", "Am înțeles", timeout=15)
    require(any("2 locuri pentru grupul tău" in n.get("text", "") and "Vehicul · Autobuz Test" in n.get("text", "")
                for n in nodes), "Rezumat de grup incomplet.")
    c.dialog_button("Am înțeles")
    c.click("Deschide harta")
    nodes = c.screen("Deschizi harta?")
    c.dialog_button("Renunță")
    require(any(PICKUP in n.get("text", "") for n in nodes), "Destinație incorectă în dialog.")
    c.step("M185 · meniu și loc individual în cadrul aceluiași grup")
    c.click("Locul meu")
    for i in (0, 1):
        person(g.NAMES[i], "Locul meu")
        c.controls(TABLE)
        c.controls("Locul " + str(i+2))
        c.controls("Meniu · " + MENUS[i])
        c.controls(HOTEL + " · " + ROOM)
        labels = {n.get("text") for n in c.rotation.snapshot()}
        require("Meniu · " + MENUS[1-i] not in labels and "Locul " + str(3-i) not in labels,
                "Datele celuilalt participant sunt vizibile.")
        c.capture("M185" if i == 0 else "M185-member", HEIGHT)
    c.click("Vezi programul")
    w.wait_page(GUIDE, c.TITLE)
    c.controls("Fotografii")


def consent(checked):
    node = c.controls(CONSENT)
    require(node.get("checked") == str(checked).lower() and node.get("checkable") == "true",
            "Acordul nu este în starea așteptată.")
    for _ in range(5):
        nodes = c.rotation.snapshot()
        send = next((n for n in nodes if n.get("text") == SEND), None)
        if send is not None:
            require(send.get("enabled") == str(checked).lower(), "Trimiterea nu respectă acordul.")
            return
        c.local.shell("input", "swipe", "482", "735", "482", "620", "520")
        sleep(.3)
    raise c.rotation.Failure("Controlul de trimitere lipsește.")


def photos(owner, base, group, link, event):
    from contextlib import contextmanager
    from hashlib import sha256

    @contextmanager
    def source(slot, image):
        # Keep recovery metadata outside the exported evidence. Each URI gets its
        # own record so an interruption between insertions is also recoverable.
        journal = c.target.parent / f"guest-guide-flow.source{slot}.json"
        picker.media.make_png = lambda: image
        recorded = False
        try:
            with picker.media.local_png() as name:
                uri = picker.source_uri(name, image)
                with journal.open("x", encoding="utf-8") as file:
                    recorded = True
                    json.dump(dict(title=c.TITLE, workspace=base.split("/")[-1], port=c.rotation.API[1],
                                   name=name, uri=uri, digest=sha256(image).hexdigest()), file)
                yield name, uri
        finally:
            if recorded and c.local.shell("content", "query", "--uri", uri, "--projection", "_id").strip() == b"No result found.":
                journal.unlink(missing_ok=True)

    c.step("M186 · două imagini sintetice, acord și anulare")
    def rows():
        return qa.api._request(owner, base + "/guest-moments")["items"]

    def empty():
        require(not rows() and not gallery.guest_call(link, "moments")["items"],
                "O imagine a fost transmisă înainte de confirmare.")

    empty()
    c.click("Fotografii")
    w.wait_page("Fotografii", "Alege o fotografie")
    first = gallery.test_pattern()
    second = picker.media.make_png()
    with gallery.storage.local_storage():
        with source(1, first) as (name, first_uri):
            with source(2, second) as (other, second_uri):
                try:
                    c.click("Alege o fotografie")
                    c.screen("Pentru ce moment?")
                    picker.OPEN = event["title"]
                    picker.choose(name)
                    c.controls("Adaugă o fotografie")
                    picker.OPEN = "Adaugă o fotografie"
                    picker.choose(other)
                    nodes = w.wait_page("Fotografii", event["title"], "Editează fotografia 2")
                    require({"Fotografia 1 din 2", "Fotografia 2 din 2"} <= {n.get("content-desc") for n in nodes},
                            "Lipsesc previzualizările celor două imagini.")
                    c.click("Cine vede fotografiile?")
                    _, nodes = c.intents.wait_for(c.local, "Button", "Am înțeles", timeout=15)
                    require(any("Ei decid ce publică și cine are acces la galerie." in n.get("text", "")
                                for n in nodes), "Vizibilitatea imaginilor nu este explicată.")
                    c.dialog_button("Am înțeles")
                    consent(False)
                    c.capture("M186-no-consent", HEIGHT)
                    c.click(CONSENT)
                    consent(True)
                    c.click(CONSENT)
                    consent(False)
                    empty()
                    c.click(CONSENT)
                    consent(True)
                    c.capture("M186", HEIGHT)
                    if PHOTO_RETURN:
                        c.step("M186 · revenire la selecția locală fără acord implicit")
                        life = gallery.load("android-guest-return")
                        life.local = c.local
                        task = life.activity(True)
                        instance = life.instance(False)
                        c.local.shell("input", "keyevent", "KEYCODE_HOME")
                        life.activity(False, task)
                        life.instance(True, instance)
                        empty()
                        c.local.shell("am", "task", "focus", task[1].decode("ascii"))
                        life.activity(True, task)
                        life.instance(False, instance)
                        nodes = w.wait_page("Fotografii", event["title"], "Editează fotografia 2")
                        require({"Fotografia 1 din 2", "Fotografia 2 din 2"} <=
                                {n.get("content-desc") for n in nodes}, "Selecția locală s-a pierdut.")
                        consent(False)
                        c.capture("M186-return", HEIGHT)
                        empty()
                        c.note("resumed", same_instance=True, photos=2, consent=False, sent=0)
                        c.click(CONSENT)
                        consent(True)
                    c.click(SEND)
                    c.screen("Trimiți 2 fotografii?")
                    c.dialog_button("Renunță")
                    empty()
                    c.click(SEND)
                    c.screen("Trimiți 2 fotografii?")
                    c.dialog_button("Confirm și trimit")
                    w.wait_page("Trimitere finalizată", "2 fotografii trimise")
                    c.capture("M186-confirmed", HEIGHT)
                    picker.source_uri(name, first, first_uri)
                    picker.source_uri(other, second, second_uri)
                finally:
                    picker.close_picker()
        deadline = monotonic() + 120
        while True:
            pending = rows()
            require(len(pending) == 2 and all(r["householdId"] == group and r["weddingEventId"] == event["id"]
                    and r["workspaceId"] == base.split("/")[-1] and not r["publishedAt"] for r in pending),
                    "Fotografii lipsă, în alt grup sau publicate.")
            if all(r["status"] == "PENDING_REVIEW" for r in pending):
                break
            require(monotonic() < deadline and all(r["status"] not in ("REJECTED", "DELETED") for r in pending),
                    "Verificarea imaginilor nu s-a încheiat.")
            sleep(2)
        require({(r["media"]["width"], r["media"]["height"]) for r in pending} == {(160, 90), (64, 64)}
                and all(r["media"]["moderationStatus"] == "AUTOMATED_SAFE" for r in pending)
                and {r["id"] for r in gallery.guest_call(link, "moments")["items"]} == {r["id"] for r in pending}
                and not gallery.guest_call(link, "gallery")["items"], "Galeria sau imaginile personale diferă.")
        c.note("verified-moments", awaiting_review=2, published=0, cancellation=True)


def exercise(owner):
    require(g.share.local.SERIAL == c.local.SERIAL and g.share.PKG == c.local.PKG, "Expeditor QA incorect.")
    base, group, people, _, version, link = g.fixture(owner)
    grants = runner.test_plan(owner, base, "PRO")
    require({"seating.publish", "transport.publish", "accommodation.publish", "guest_moment.read",
             "gallery.read", "menu.write", "rsvp.configure"} <= grants, "Acces logistic incomplet.")
    c.step("M186 · acces privat la fotografii" if PHOTO_RETURN else "alocări private și vizibilitatea înainte de publicarea planurilor")
    event, rsvp = confirm(owner, base, group, people, link)
    if not PHOTO_RETURN:
        allocate(owner, base, group, people, link, event)
    g.share.private_share(link, allow_resume=PHOTO_RETURN)
    c.screen("Pentru " + g.GROUP)
    if PHOTO_RETURN:
        c.click(GUIDE)
        w.wait_page(GUIDE, c.TITLE)
        photos(owner, base, group, link, event)
    elif TABLE_ONLY:
        c.step("M072 · masă comună, transport, cazare și locuri separate")
        c.click(GUIDE)
        nodes = w.wait_page(GUIDE, c.TITLE, TABLE, g.GROUP + " · 2 persoane")
        c.capture("M072", HEIGHT)
        tz = datetime.fromisoformat(event["startAt"].replace("Z", "+00:00")).astimezone(ZoneInfo(event["timezone"])).tzname()
        c.inspect_controls(("Prezență confirmată",), nodes)

        def open_row(prefix):
            target, = [n for n in c.rotation.snapshot() if n.get("content-desc", "").startswith(prefix)
                       and n.get("clickable") == "true"]
            c.rotation.tap(target)

        open_row("Program · ")
        c.controls(w.SESSION)
        c.back()
        c.screen("Pentru " + g.GROUP)
        c.click(GUIDE)
        w.wait_page(GUIDE, TABLE)
        open_row("Transport · Ruta A · 18:15 " + tz)
        w.wait_page("Cum ajung")
        c.controls("Îmbarcare · " + PICKUP)
        c.back()
        w.wait_page(GUIDE, TABLE)
        open_row("Cazare · Hotel Test · Camera 12")
        w.wait_page("Locul meu")
        c.controls(HOTEL + " · " + ROOM)
        for i in (0, 1):
            person(g.NAMES[i], "Locul meu")
            c.inspect_controls((TABLE, "Locul " + str(i+2), "Meniu · " + MENUS[i]))
            c.capture("personal-" + str(i+1), HEIGHT)
    else:
        guide()
        photos(owner, base, group, link, event)
    site = qa.api._request(owner, base + "/invitation-site")
    require(site["accessPolicy"] == "token_only" and site["published"]["id"] == version
            and g.public_read(link, "rsvp/bootstrap")["rsvp"] == rsvp
            and not qa.api._request(owner, base + "/campaigns")["items"]
            and not qa.api._request(owner, base + "/galleries")["items"],
            "Invitația sau răspunsul s-a schimbat ori există distribuire.")
    runner.login.qa.no_saved_session()


if __name__ == "__main__":
    c.target = Path(sys.argv[1])
    c.target.mkdir(parents=True, exist_ok=False)
    signal.signal(signal.SIGTERM, lambda *_: sys.exit(143))
    try:
        runner.run(exercise, HEIGHT)
        if PHOTO_RETURN:
            print("PASS M186 · selecție păstrată, acord reînnoit, două imagini în verificare și zero publicări.")
        else:
            print("PASS M072 masă, transport, cazare și locuri individuale." if TABLE_ONLY else "PASS M184–186 ghid privat, alocări, acord și două imagini locale nepublicate.")
    except (Exception, SystemExit) as exc:
        frames = [f.lineno for f in traceback.extract_tb(exc.__traceback__)]
        c.note("failure", error=type(exc).__name__, lines=frames)
        print("FAIL M184–186", c.stage, type(exc).__name__, frames)
        sys.exit(1)
    finally:
        (c.target / "audit.json").write_text(json.dumps(c.diagnostics, ensure_ascii=False, indent=2))
