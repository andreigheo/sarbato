#!/usr/bin/env python3
"""M197–198. Private PLUS conference. android-travel-overlap.py OUTPUT [transport|stay]."""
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

sys.dont_write_bytecode = True
spec = spec_from_file_location("travel", Path(__file__).with_name("android-travel-flow.py"))
travel = module_from_spec(spec)
spec.loader.exec_module(travel)
runner, c, w, qa, require = travel.runner, travel.c, travel.w, travel.qa, travel.require
HEIGHT = 1281
CROSS, NEXT, OTHER_BUS = "LiniaVest", "LiniaEst", "AutocarAlb"
PASSENGERS, EDIT = "Repartizează pasageri", "Editează traseul"
SECOND = "SejurInvitati"
REASON = "Motiv pentru separarea grupului sau lipsa cererii"
SAVE_ROOM = "Salvează repartizarea"
MONTHS = "ianuarie februarie martie aprilie mai iunie iulie august septembrie octombrie noiembrie decembrie".split()


def seed(owner, base, day, moment, guest, mode):
    def write(path, data, version=None):
        headers = {"Content-Type": "application/json", "Idempotency-Key": str(uuid4()),
                   "X-CSRF-Token": qa.workspace.csrf(owner)}
        if version is not None:
            headers["If-Match"] = str(version)
        req = Request(qa.api._BASE + base + path, method="POST" if version is None else "PUT",
                      headers=headers, data=json.dumps(data).encode())
        with owner.open(req, timeout=16) as response:
            require(response.status in (200, 201), "Datele private nu au fost acceptate.")
            return json.load(response)["data"]

    def create(path, **values):
        return str(UUID(write(path, values)["id"]))

    def assign(plan, key, **values):
        current = qa.api._request(owner, base + plan)
        require(current["status"] == "draft" and current["workspaceId"] == guest["workspaceId"],
                "Planul inițial nu este o schiță privată.")
        item = dict(guestId=guest["id"], overrideReason=travel.REASON, **values)
        require(write(plan + "/" + key, {key: [item]}, current["version"])["changed"] == 1,
                "Alocarea de control nu s-a salvat.")

    paths = {}
    if mode != "stay":
        zone = ZoneInfo(qa.api._request(owner, base + "/bootstrap")["workspace"]["timezone"])
        start = datetime(day.year, day.month, day.day, 9, tzinfo=zone).astimezone(timezone.utc)
        def stamp(minutes):
            return (start + timedelta(minutes=minutes)).strftime("%Y-%m-%dT%H:%M:%SZ")
        plan = "/transport-plans/" + create("/transport-plans", name=travel.PLAN, weddingEventId=moment)
        paths["bus"] = plan
        bus, other = (create(plan + "/vehicles", name=name, capacity=2, vehicleType="bus")
                      for name in (travel.BUS, OTHER_BUS))
        for name, vehicle, direction, offset in ((travel.ROUTE, bus, "to_event", 0),
                                                  (CROSS, other, "from_event", 30),
                                                  (NEXT, bus, "to_event", 60)):
            route = create(plan + "/routes", name=name, vehicleId=vehicle, direction=direction, originName="Gara",
                           destinationName="SalaNord", departureAt=stamp(offset), arrivalAt=stamp(offset + 60))
            if name == travel.ROUTE:
                assign(plan, "assignments", routeId=route, seatCount=1)
    if mode != "transport":
        hotel = create("/accommodation-properties", name=travel.HOTEL, type="hotel", address="StradaMica",
                       city="Brasov", country="Romania")
        room = create("/accommodation-properties/" + hotel + "/rooms", name=travel.ROOM, floor="1",
                      capacityAdults=2, capacityChildren=0)
        for name, begin, end in ((travel.STAY, 0, 2), (SECOND, 1, 4)):
            dates = dict(checkInDate=(day + timedelta(days=begin)).isoformat(),
                         checkOutDate=(day + timedelta(days=end)).isoformat())
            stay = "/accommodation-stays/" + create("/accommodation-stays", propertyId=hotel, name=name, **dates)
            paths[name] = stay
            if name == travel.STAY:
                assign(stay, "allocations", roomId=room, householdId=guest["householdId"], **dates)
    return paths


def route_action(route, action):
    w.wait_page(travel.PLAN, travel.ROUTE)
    for _ in range(6):
        nodes = c.rotation.snapshot()
        matches = [n for n in nodes if n.get("content-desc") == action + " · " + route and
                   n.get("enabled") == n.get("clickable") == "true"]
        if len(matches) == 1:
            _, top, _, bottom = map(int, re.findall(r"-?\d+", matches[0].get("bounds")))
            if bottom - top >= 46 and 45 < (top+bottom)//2 < HEIGHT-55:
                c.rotation.tap(matches[0])
                if action == EDIT:
                    w.wait_page(EDIT, "Nume traseu")
                    require(c.controls("Nume traseu", editor=True).get("text") == route, "Alt traseu deschis.")
                else:
                    w.wait_page(action, route)
                return
        c.local.shell("input", "swipe", "482", "1000", "482", "615", "650")
        c.sleep(.35)
    raise c.rotation.Failure("Acțiunea traseului nu este identificată unic.")


def select(old, new):
    c.click(old)
    option, _ = c.intents.wait_for(c.local, "CheckedTextView", new, timeout=12)
    c.rotation.tap(option)
    c.controls(new)


def routes(plan):
    return {r["name"]: r for r in plan["routes"]}


def transport(read, guest):
    c.step("M197 · pasager ocupat și sens deja repartizat")
    original = read("bus")
    before = routes(original)
    first, = before[travel.ROUTE]["assignments"]
    require(first["guestId"] == guest["id"] and not before[NEXT]["assignments"]
            and not before[CROSS]["assignments"] and before[NEXT]["departureAt"] == before[travel.ROUTE]["arrivalAt"],
            "Intervalele de control nu sunt adiacente.")
    travel.transport_page()
    c.click(travel.PLAN)
    for route, reason, suffix in ((CROSS, "Persoane cu trasee suprapuse · 1", "passenger"),
                                  (NEXT, "Persoane deja repartizate pe același sens · 1", "direction")):
        route_action(route, PASSENGERS)
        nodes = w.wait_page(PASSENGERS, route, reason, "Nu mai există pasageri disponibili.")
        require(not any(n.get("text") in (c.PERSON, "Adaugă pasagerul") for n in nodes),
                "Pasagerul indisponibil poate fi selectat.")
        c.capture("M197-" + suffix, HEIGHT)
        c.back()

    c.step("M197 · respingerea vehiculului deja folosit")
    route_action(CROSS, EDIT)
    select(OTHER_BUS, travel.BUS)
    c.click("Salvează traseul")
    c.screen("Vehiculul este folosit pe alt traseu în acest interval.")
    c.capture("M197-vehicle", HEIGHT)
    c.dialog_button("Am înțeles")
    require(read("bus") == original, "Conflictul a schimbat o cursă sau un pasager.")
    c.back()

    c.step("M197 · cursa de întoarcere începe la sosirea primei curse")
    route_action(NEXT, EDIT)
    select("Spre eveniment", "De la eveniment")
    c.capture("M197-adjacent", HEIGHT)
    c.click("Salvează traseul")
    route_action(NEXT, PASSENGERS)
    c.controls(c.PERSON)
    c.fill("Motiv dacă nu există o cerere", travel.REASON)
    c.click("Adaugă pasagerul")
    w.wait_page(travel.PLAN, travel.ROUTE)
    saved = read("bus")
    after = routes(saved)
    passenger, = after[NEXT]["assignments"]
    require(after[CROSS] == before[CROSS] and after[travel.ROUTE] == before[travel.ROUTE]
            and after[NEXT]["id"] == before[NEXT]["id"] and after[NEXT]["direction"] == "from_event"
            and after[NEXT]["version"] > before[NEXT]["version"] and passenger["guestId"] == guest["id"]
            and passenger["routeId"] == after[NEXT]["id"] and passenger["status"] == "assigned"
            and passenger["overrideReason"] == travel.REASON and after[NEXT]["vehicleId"] == before[travel.ROUTE]["vehicleId"]
            and after[NEXT]["departureAt"] == after[travel.ROUTE]["arrivalAt"], "Întoarcerea nu corespunde.")
    route_action(NEXT, EDIT)
    select("De la eveniment", "Spre eveniment")
    c.click("Salvează traseul")
    c.screen("Un pasager este deja repartizat pe alt traseu în același sens.")
    c.dialog_button("Am înțeles")
    require(read("bus") == saved, "Mutarea pasagerului pe același sens a trecut.")
    for page in (travel.PLAN, "Transport", "Logistică"):
        c.back()
        w.wait_page(page)


def lodging(read, day, guest):
    c.step("M198 · al doilea sejur începe înainte de eliberarea camerei")
    original, second = read(travel.STAY), read(SECOND)
    allocation, = original["rooms"][0]["allocations"]
    start, boundary, end = (day + timedelta(days=n) for n in (1, 2, 4))
    require(allocation["guestId"] == guest["id"] and allocation["checkOutDate"][:10] == boundary.isoformat()
            and second["checkInDate"][:10] == start.isoformat() and not second["rooms"][0]["allocations"],
            "Intervalele de cazare nu se suprapun în datele inițiale.")

    def date_label(value):
        return f"{value.day} {MONTHS[value.month-1]} {value.year}"

    def unchanged():
        require(read(travel.STAY) == original and read(SECOND) == second, "Alocare modificată fără confirmare.")

    travel.accommodation_page()
    c.click(SECOND)
    w.wait_page(SECOND, travel.ROOM, c.GROUP)
    c.click(c.GROUP)
    w.wait_page("Repartizare cameră", c.PERSON)
    c.fill(REASON, travel.REASON)
    c.click(SAVE_ROOM)
    conflict = c.screen("Cazare suprapusă")
    text = " ".join(n.get("text", "") for n in conflict)
    require(c.PERSON in text and travel.STAY in text and f"{day.day} – {date_label(boundary)}" in text,
            "Conflictul nu identifică persoana, sejurul și perioada deja ocupată.")
    c.capture("M198-conflict", HEIGHT)
    c.dialog_button("Am înțeles")
    unchanged()

    c.step("M198 · sosire exact la plecarea din primul sejur")
    caption = "Sosire · " + date_label(start)
    date_button = c.controls(caption)
    require(date_button.get("content-desc") == caption + " · " + c.PERSON, "Dată fără identitatea pasagerului.")
    c.rotation.tap(date_button)
    nodes = c.screen("OK", "Button")
    chosen, = [n for n in nodes if n.get("text") == str(boundary.day)
               and n.get("content-desc") and n.get("enabled") == "true"]
    c.rotation.tap(chosen)
    c.dialog_button("OK")
    c.inspect_controls(("Sosire · " + date_label(boundary), "Plecare · " + date_label(end)))
    require(c.controls(REASON, editor=True).get("text") == travel.REASON, "Motiv pierdut după corectare.")
    c.capture("M198-adjacent", HEIGHT)
    for answer in ("Anulează", "Confirmă"):
        c.click(SAVE_ROOM)
        dialog = c.screen("Repartizezi grupul?")
        summary = " ".join(n.get("text", "") for n in dialog)
        require(c.PERSON in summary and travel.ROOM in summary and date_label(boundary) in summary
                and date_label(end) in summary, "Confirmarea arată altă repartizare.")
        unchanged()
        c.dialog_button(answer)
        if answer == "Anulează":
            c.controls("Sosire · " + date_label(boundary))
            unchanged()
    w.wait_page(SECOND, travel.ROOM, "Eliberează " + travel.ROOM)
    saved = read(SECOND)
    room, = saved["rooms"]
    row, = room["allocations"]
    require(read(travel.STAY) == original and saved["version"] > second["version"]
            and row["guestId"] == guest["id"] and row["householdId"] == guest["householdId"]
            and row["roomId"] == room["id"] == allocation["roomId"] and row["stayId"] == second["id"]
            and row["checkInDate"][:10] == boundary.isoformat() and row["checkOutDate"][:10] == end.isoformat()
            and row["status"] == "assigned" and row["overrideReason"] == travel.REASON,
            "Sejurul valid sau alocarea precedentă s-a modificat neașteptat.")


def exercise(owner):
    mode = sys.argv[2] if len(sys.argv) == 3 else "both"
    c.sign_in()
    base, day, moment, guest = travel.fixture(owner)
    paths = seed(owner, base, day, moment, guest, mode)

    def read(key):
        row = qa.api._request(owner, base + paths[key])
        require(row["workspaceId"] == guest["workspaceId"] and paths[key].endswith("/" + row["id"])
                and row["status"] == "draft" and row["publishedAt"] is None,
                "Planul nu mai este o schiță privată a conferinței.")
        return row

    w.restore()
    travel.logistics()
    if "bus" in paths:
        transport(read, guest)
    if SECOND in paths:
        lodging(read, day, guest)
    state = {key: read(key) for key in paths}
    c.step("recitire după repornire și verificarea absenței invitațiilor")
    w.restore()
    travel.logistics()
    if "bus" in paths:
        travel.transport_page()
        c.click(travel.PLAN)
        route_action(NEXT, PASSENGERS)
        w.wait_page(PASSENGERS, NEXT, "Locuri ocupate · 1/2", c.PERSON)
        for page in (travel.PLAN, "Transport", "Logistică"):
            c.back()
            w.wait_page(page)
    if SECOND in paths:
        travel.accommodation_page()
        c.click(SECOND)
        w.wait_page(SECOND, travel.ROOM, "Eliberează " + travel.ROOM)
    require(state == {key: read(key) for key in paths}, "Date diferite după repornire.")
    w.assert_empty(owner, base)
    c.note("verified", mode=mode, published=False, invitations=0)
    w.restore()
    c.click("Schimbă evenimentul")
    w.wait_page("Evenimentele mele", c.TITLE)
    c.click("Deconectare")
    runner.login.welcome()
    runner.login.qa.no_saved_session()


if __name__ == "__main__":
    if len(sys.argv) < 2 or sys.argv[2:] not in ([], ["transport"], ["stay"]):
        sys.exit(__doc__)
    c.target = Path(sys.argv[1])
    c.target.mkdir(parents=True, exist_ok=False)
    signal.signal(signal.SIGTERM, lambda *_: sys.exit(143))
    try:
        runner.run(exercise, HEIGHT)
        print("PASS suprapuneri", sys.argv[2] if len(sys.argv) == 3 else "M197–198")
    except (Exception, SystemExit) as exc:
        frames = [f.lineno for f in traceback.extract_tb(exc.__traceback__)]
        c.note("failure", error=type(exc).__name__, lines=frames)
        print("FAIL suprapuneri", c.stage, type(exc).__name__, frames)
        sys.exit(1)
    finally:
        (c.target / "audit.json").write_text(json.dumps(c.diagnostics, ensure_ascii=False, indent=2))
