#!/usr/bin/env python3
"""Private conference, real transport and lodging writes from Android, independent API audit."""
from datetime import datetime, timedelta, timezone
from importlib.util import module_from_spec, spec_from_file_location
from pathlib import Path
from urllib.request import Request
from uuid import UUID, uuid4
from zoneinfo import ZoneInfo
import json
import re
import signal
import sys
import traceback

sys.dont_write_bytecode = True
HEIGHT = 1281 if sys.argv[2:] == ["detail"] else 1055
spec = spec_from_file_location("travel_runner", Path(__file__).with_name("android-budget-flow.py"))
runner = module_from_spec(spec)
spec.loader.exec_module(runner)
c, w, qa, require = runner.c, runner.w, runner.qa, runner.require
PLAN, BUS, ROUTE = "NavetaCentrala", "AutocarVerde", "LiniaNord"
HOTEL, ROOM, STAY = "HotelMunte", "CameraAlba", "SejurEchipa"
REASON = "ConfirmareDirecta"


def fixture(owner):
    # The standard flexible-date fixture has no dated wedding_event in calendar-events.
    # Only the conference and the participant are seeded. All travel writes use the UI.
    c.step("conferință cu dată și participant fără cereri sau invitații")
    require(not qa.api._request(owner, "/workspaces"), "Contul nou nu este gol.")

    def write(path, data, method="POST", version=None):
        headers = {"Content-Type": "application/json", "X-CSRF-Token": qa.workspace.csrf(owner)}
        if method == "POST":
            headers["Idempotency-Key"] = str(uuid4())
        if version is not None:
            headers["If-Match"] = str(version)
        req = Request(qa.api._BASE + path, method=method, headers=headers, data=json.dumps(data).encode())
        with owner.open(req, timeout=16) as response:
            require(response.status in (200, 201), "Pregătire API eșuată.")
            c.note("fixture-write", method=method, status=response.status)
            return json.load(response)["data"]

    event = write("/workspaces", {"title": c.TITLE, "eventType": "conference"})
    base = "/workspaces/" + str(UUID(event["id"]))
    day = (datetime.now(timezone.utc).date().replace(day=1) + timedelta(days=32)).replace(day=12)
    draft = qa.api._request(owner, base + "/onboarding")
    data = {key: {"confirmed": True} for key in ("couple", "dateEvents", "location", "guests",
                                                 "budget", "style", "existingProgress", "planningPreferences")}
    data["couple"].update(title=c.TITLE, eventType="conference", organizerName="EchipaTest")
    data["dateEvents"].update(civil=False, religious=False, reception=False, flexibleDate=False,
                              date=day.isoformat(), extraEvents=[w.SESSION])
    data["location"].update(city="Brasov", country="Romania")
    data["budget"].update(currency="RON")
    saved = write(base + "/onboarding", data, "PATCH", draft["version"])
    done = write(base + "/onboarding/complete", {}, version=saved["version"])
    require(done["completed"] and done["planGeneration"] == "not_started", "Configurare incompletă.")
    grants = runner.test_plan(owner, base, "PLUS")
    workspace, = qa.api._request(owner, "/workspaces")
    require(workspace["id"] == event["id"] and workspace["role"] == "couple_owner"
            and workspace["eventType"] == "conference" and workspace["status"] == "active"
            and workspace["eventDate"] == day.isoformat(), "Eveniment sau dată incorectă.")
    require({"guest.read", "guest.write", "calendar.read", "transport.read", "transport.write",
             "transport.assign", "accommodation.read", "accommodation.write", "accommodation.assign"}
            <= grants, "Acces incomplet.")
    moments = qa.api._request(owner, base + "/calendar-events")["items"]
    moment, = (m for m in moments if m["sourceType"] == "wedding_event" and m["title"] == w.SESSION)
    group = write(base + "/households", {"name": c.GROUP})
    first, last = c.PERSON.split()
    guest = write(base + "/guests", dict(householdId=group["id"], firstName=first, lastName=last))
    require(guest["workspaceId"] == workspace["id"] and guest["householdId"] == group["id"],
            "Participant din alt spațiu sau grup.")
    for suffix in ("transport-plans", "accommodation-properties", "accommodation-stays"):
        require(not qa.api._request(owner, base + "/" + suffix)["items"], "Date logistice preexistente.")
    return base, day, moment["sourceId"], guest


def logistics():
    w.enter_more()
    c.click("Logistică")
    w.wait_page("Logistică", c.TITLE, "Transport", "Cazare")


def transport_page():
    c.click("Transport")
    w.wait_page("Transport", c.TITLE, "Plan nou", "Cereri · 0")


def accommodation_page():
    c.click("Cazare")
    w.wait_page("Cazare", c.TITLE, "Sejururi", "Proprietăți", "Cereri · 0")


def next_day():
    # The DatePicker opens at the departure (12th). Use day 13 of the visible month,
    # independent of the Android locale. Never guess a screen coordinate.
    _, nodes = c.intents.wait_for(c.local, "Button", "OK", timeout=16)
    require(any(n.get("resource-id") == "android:id/button1" for n in nodes), "Dialog de dată absent.")
    matches = [n for n in nodes if n.get("clickable") == "true" and n.get("enabled") == "true"
               and (n.get("text", "").strip() == "13"
                    or re.search(r"(?<!\d)13(?!\d)", n.get("content-desc", "")))]
    require(len(matches) == 1, "Ziua următoare nu este identificată unic.")
    runner.rotation.tap(matches[0])
    c.dialog_button("OK")
    c.dialog_button("OK")


def create_transport(get, moment):
    c.step("M076 · plan și vehicul pentru sesiunea conferinței")
    transport_page()
    c.click("Plan nou")
    w.wait_page("Alege momentul", w.SESSION)
    c.click(w.SESSION)
    c.screen("Plan de transport")
    c.fill("Nume plan", PLAN)
    c.click("Creează planul")
    w.wait_page(PLAN, "Adaugă vehicul")
    plan, = get("/transport-plans")["items"]
    require(plan["weddingEventId"] == moment and plan["name"] == PLAN, "Moment incorect.")
    path = "/transport-plans/" + str(UUID(plan["id"]))
    c.click("Adaugă vehicul")
    c.screen("Vehicul")
    c.fill("Nume", BUS)
    c.fill("Locuri", "2")
    c.click("Salvează")
    w.wait_page(PLAN, BUS, "Locuri · 2", "Adaugă traseu")
    vehicle, = get(path)["vehicles"]
    require(vehicle["vehicleType"] == "bus" and vehicle["capacity"] == 2, "Vehicul greșit.")
    c.step("traseu cu ore identice respins înainte de scriere")
    c.click("Adaugă traseu")
    c.screen("Traseu nou")
    c.fill("Nume traseu", ROUTE)
    c.fill("Plecare din", "Gara")
    c.fill("Destinație", "SalaNord")
    c.click("Plecare · Fără dată")
    c.dialog_button("OK")
    c.dialog_button("OK")
    c.click("Sosire · Fără dată")
    c.dialog_button("OK")
    c.dialog_button("OK")
    arrival, = (node.get("text", "") for node in runner.rotation.snapshot()
                if node.get("class") == "android.widget.Button" and node.get("text", "").startswith("Sosire · "))
    require(arrival.endswith("10:00"), "Ora de sosire implicită diferă.")
    c.click("Salvează traseul")
    c.screen("Alege o plecare și o sosire ulterioară.")
    require(not get(path)["routes"], "Traseu cu interval nul salvat.")
    c.dialog_button("Am înțeles")
    c.click(arrival)
    next_day()
    c.click("Salvează traseul")
    w.wait_page(PLAN, ROUTE)
    original, = get(path)["routes"]
    require(original["vehicleId"] == vehicle["id"] and original["capacityOverride"] is None,
            "Vehicul sau capacitate inițială incorectă.")
    c.step("M197 · limită de un loc și repartizare manuală")
    c.click("Editează traseul")
    c.screen("Editează traseul")
    c.fill("Limită de locuri, opțional", "1")
    c.capture("M197", HEIGHT)
    c.click("Salvează traseul")
    w.wait_page(PLAN, ROUTE)
    updated, = get(path)["routes"]
    require(updated["id"] == original["id"] and updated["version"] > original["version"]
            and updated["capacityOverride"] == 1 and not updated["assignments"], "Editarea a duplicat traseul.")
    c.click("Repartizează pasageri")
    w.wait_page("Repartizează pasageri", ROUTE, "Locuri ocupate · 0/1", c.PERSON)
    c.fill("Motiv dacă nu există o cerere", REASON)
    c.click("Adaugă pasagerul")
    w.wait_page(PLAN, ROUTE)
    c.capture("M076", HEIGHT)
    c.click("Repartizează pasageri")
    nodes = w.wait_page("Repartizează pasageri", "Locuri ocupate · 1/1", c.PERSON)
    require(not any(n.get("text") == "Adaugă pasagerul" for n in nodes), "Capacitate depășibilă.")
    c.capture("transport-full", HEIGHT)
    for title in (PLAN, "Transport", "Logistică"):
        c.back()
        w.wait_page(title)


def create_stay(get):
    c.step("M077 · proprietate, cameră și sejur de o noapte")
    accommodation_page()
    c.click("Adaugă proprietate")
    c.screen("Proprietate")
    c.fill("Nume", HOTEL)
    c.fill("Adresă", "StradaMica")
    c.fill("Localitate", "Brasov")
    c.click("Salvează")
    w.wait_page(HOTEL, "StradaMica", "Adaugă cameră")
    c.click("Adaugă cameră")
    c.screen("Cameră")
    c.fill("Nume cameră", ROOM)
    c.fill("Etaj", "1")
    c.click("Salvează")
    w.wait_page(HOTEL, ROOM, "Adaugă sejur")
    c.click("Adaugă sejur")
    c.screen("Sejur nou")
    c.fill("Nume sejur", STAY)
    c.click("Adaugă sejur")
    w.wait_page(STAY, ROOM, c.GROUP)
    stay, = get("/accommodation-stays")["items"]
    path = "/accommodation-stays/" + str(UUID(stay["id"]))
    c.step("M198 · confirmare explicită înainte de alocarea camerei")
    c.click(c.GROUP)
    w.wait_page("Repartizare cameră", c.PERSON)
    c.fill("Motiv pentru separarea grupului sau lipsa cererii", REASON)
    c.capture("M198", HEIGHT)
    c.click("Salvează repartizarea")
    c.screen("Repartizezi grupul?")
    room, = get(path)["rooms"]
    require(not room["allocations"], "Alocare înainte de confirmare.")
    c.dialog_button("Confirmă")
    w.wait_page(STAY, ROOM, "Eliberează " + ROOM)
    c.capture("allocated-stay", HEIGHT)
    c.click(ROOM)
    w.wait_page(ROOM, c.PERSON, "Transport", "Salvează repartizarea")
    c.capture("M078", HEIGHT)
    c.back()
    w.wait_page(STAY, ROOM, "Eliberează " + ROOM)
    c.back()
    w.wait_page("Cazare", HOTEL, STAY)
    c.capture("M077", HEIGHT)


def audit(owner, base, day, moment, guest):
    def get(path):
        return qa.api._request(owner, base + path)

    event, = qa.api._request(owner, "/workspaces")
    require(base == "/workspaces/" + event["id"] and event["eventDate"] == day.isoformat(),
            "Spațiu sau dată schimbată.")
    zone = ZoneInfo(get("/bootstrap")["workspace"]["timezone"])
    plan, = get("/transport-plans")["items"]
    plan = get("/transport-plans/" + str(UUID(plan["id"])))
    bus, = plan["vehicles"]
    route, = plan["routes"]
    passenger, = route["assignments"]
    require(plan["name"] == PLAN and plan["weddingEventId"] == moment
            and bus["name"] == BUS and bus["capacity"] == 2 and bus["transportPlanId"] == plan["id"]
            and route["name"] == ROUTE and route["vehicleId"] == bus["id"]
            and route["originName"] == "Gara" and route["destinationName"] == "SalaNord"
            and route["direction"] == "to_event" and route["capacityOverride"] == 1
            and passenger["seatCount"] == 1 and passenger["routeId"] == route["id"]
            and passenger["transportRequestId"] is None, "Transport diferit de selecția Android.")
    tomorrow = day + timedelta(days=1)
    for field, expected in (("departureAt", day), ("arrivalAt", tomorrow)):
        instant = datetime.fromisoformat(route[field].replace("Z", "+00:00")).astimezone(zone)
        require(instant.date() == expected and (instant.hour, instant.minute) == (10, 0), "Interval modificat.")
    hotel, = get("/accommodation-properties")["items"]
    stay, = get("/accommodation-stays")["items"]
    stay = get("/accommodation-stays/" + str(UUID(stay["id"])))
    room, = stay["rooms"]
    allocation, = room["allocations"]
    require(hotel["name"] == HOTEL and hotel["address"] == "StradaMica" and hotel["city"] == "Brasov"
            and hotel["type"] == "hotel" and hotel["id"] == stay["propertyId"] == room["propertyId"]
            and stay["name"] == STAY and room["name"] == ROOM and room["floor"] == "1"
            and room["capacityAdults"] == 2 and room["capacityChildren"] == 0
            and allocation["householdId"] == guest["householdId"] and allocation["roomId"] == room["id"]
            and allocation["stayId"] == stay["id"] and allocation["accommodationRequestId"] is None,
            "Cazare diferită de selecția Android.")
    for row in (stay, allocation):
        require(row["checkInDate"][:10] == day.isoformat() and row["checkOutDate"][:10] == tomorrow.isoformat(),
                "Sejurul nu are intervalul ales.")
    for row in (passenger, allocation):
        require(row["status"] == "assigned" and row["guestId"] == guest["id"]
                and row["overrideReason"] == REASON, "Alocare manuală incorectă.")
    rows = (plan, bus, route, passenger, hotel, room, stay, allocation)
    require(all(row["workspaceId"] == event["id"] for row in rows), "Alocare din alt eveniment.")
    w.assert_empty(owner, base)
    c.note("verified", seats=1, capacity=1, adults=1, nights=1, invitations=0)
    return tuple((row["id"], row["version"]) for row in rows)


def exercise(owner):
    c.sign_in()
    base, day, moment, guest = fixture(owner)
    w.restore()
    logistics()
    create_transport(lambda path: qa.api._request(owner, base + path), moment)
    create_stay(lambda path: qa.api._request(owner, base + path))
    before = audit(owner, base, day, moment, guest)
    c.step("repartizări după repornire la rece")
    w.restore()
    logistics()
    transport_page()
    c.click(PLAN)
    w.wait_page(PLAN, ROUTE, BUS)
    c.click("Repartizează pasageri")
    w.wait_page("Repartizează pasageri", ROUTE, "Locuri ocupate · 1/1", c.PERSON)
    c.capture("restored-passenger", HEIGHT)
    for title in (PLAN, "Transport", "Logistică"):
        c.back()
        w.wait_page(title)
    accommodation_page()
    c.click(STAY)
    w.wait_page(STAY, ROOM, "Eliberează " + ROOM, c.GROUP)
    c.capture("restored-room", HEIGHT)
    require(audit(owner, base, day, moment, guest) == before,
            "Repornirea a schimbat o repartizare sau o versiune.")
    w.restore()
    c.click("Schimbă evenimentul")
    w.wait_page("Evenimentele mele", c.TITLE)
    c.click("Deconectare")
    runner.login.welcome()
    runner.login.qa.no_saved_session()


if __name__ == "__main__":
    c.target = Path(sys.argv[1])
    c.target.mkdir(parents=True, exist_ok=False)
    signal.signal(signal.SIGTERM, lambda *_: sys.exit(143))
    try:
        runner.run(exercise, HEIGHT)
        print("PASS transport și cazare cu repartizare manuală, verificare API și repornire.")
    except (Exception, SystemExit) as exc:
        frames = [f.lineno for f in traceback.extract_tb(exc.__traceback__)]
        c.note("failure", error=type(exc).__name__, lines=frames)
        print("FAIL transport și cazare", c.stage, type(exc).__name__, frames)
        sys.exit(1)
    finally:
        (c.target / "audit.json").write_text(json.dumps(c.diagnostics, ensure_ascii=False, indent=2))
