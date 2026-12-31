#!/usr/bin/env python3
"""G12 native Android seating. Only the conference fixture is created outside the UI."""
from datetime import datetime, timedelta, timezone
from importlib.util import module_from_spec, spec_from_file_location
from pathlib import Path
from urllib.request import Request
from uuid import UUID, uuid4
import json
import signal
import sys
import traceback

sys.dont_write_bytecode = True
spec = spec_from_file_location("seating_runner", Path(__file__).with_name("android-budget-flow.py"))
runner = module_from_spec(spec)
spec.loader.exec_module(runner)
c, w, qa, require = runner.c, runner.w, runner.qa, runner.require
PLAN, ROOM, TABLE, ZONE = "PlanConferinta", "SalaNord", "MasaVerde", "Fereastra"
HEIGHT = 1057 if "seats" in sys.argv[2:] else 1055
MAP = "Planul sălii. Lista meselor și a zonelor este disponibilă mai jos."


def capture(label):
    c.capture(label, HEIGHT)


def prepare(owner):
    if sys.argv[2:] in (["flexible"], ["seats"]):
        base, grants = w.prepare(owner)
        grants = runner.test_plan(owner, base, "PLUS")
        require({"seating.read", "seating.write", "calendar.read", "rsvp.read"} <= grants, "Acces incomplet.")
        session, = qa.api._request(owner, base + "/rsvp-dashboard?limit=1")["events"]
        require(session["title"] == w.SESSION and session["startAt"] is None
                and all(row.get("sourceId") != session["id"] for row in qa.api._request(
                    owner, base + "/calendar-events")["items"]), "Momentul flexibil are o altă dată.")
        require(not qa.api._request(owner, base + "/seating-plans")["items"]
                and not qa.api._request(owner, base + "/venue-spaces")["items"], "Există deja date logistice.")
        c.note("fixture", eventType="conference", sessions=1, date=None, venues=0, plans=0)
        return base, str(UUID(session["id"]))

    # The shared tour fixture has a flexible date. NestJS calendar-events excludes
    # undated moments, so give this synthetic conference one session in range.
    def write(path, data, method="POST", version=None):
        headers = {"Content-Type": "application/json", "X-CSRF-Token": qa.workspace.csrf(owner)}
        if version is not None:
            headers["If-Match"] = str(version)
        if method == "POST":
            headers["Idempotency-Key"] = str(uuid4())
        request = Request(qa.api._BASE + path, method=method, headers=headers, data=json.dumps(data).encode())
        with owner.open(request, timeout=16) as response:
            require(response.status in (200, 201), "Pregătirea conferinței a eșuat.")
            return json.load(response)["data"]

    require(not qa.api._request(owner, "/workspaces"), "Contul nou nu este gol.")
    workspace = write("/workspaces", {"title": c.TITLE, "eventType": "conference"})
    base = "/workspaces/" + str(UUID(workspace["id"]))
    route = base + "/onboarding"
    draft = qa.api._request(owner, route)
    date = (datetime.now(timezone.utc).date() + timedelta(days=7)).isoformat()
    data = {key: {"confirmed": True} for key in (
        "couple", "dateEvents", "location", "guests", "budget", "style", "existingProgress", "planningPreferences")}
    data["couple"].update(title=c.TITLE, eventType="conference", organizerName="EchipaTest")
    data["dateEvents"].update(civil=False, religious=False, reception=False, flexibleDate=False,
                              date=date, extraEvents=[w.SESSION])
    data["location"].update(city="Brasov", country="Romania")
    data["budget"].update(currency="RON")
    saved = write(route, data, method="PATCH", version=draft["version"])
    result = write(route + "/complete", {}, version=saved["version"])
    grants = runner.test_plan(owner, base, "PLUS")
    event, = qa.api._request(owner, "/workspaces")
    require(result["completed"] and result["planGeneration"] == "not_started"
            and event["id"] == workspace["id"] and event["title"] == c.TITLE
            and event["eventType"] == "conference" and event["role"] == "couple_owner"
            and {"seating.read", "seating.write", "calendar.read"} <= grants,
            "Spațiu sau permisiuni neașteptate.")
    moments = qa.api._request(owner, base + "/calendar-events")["items"]
    moment, = (m for m in moments if m["sourceType"] == "wedding_event" and m["title"] == w.SESSION)
    moment_id = UUID(moment["sourceId"])
    require(moment_id.int != 0 and moment["startAt"][:10] == date, "Momentul din calendar nu corespunde.")
    require(not qa.api._request(owner, base + "/seating-plans")["items"]
            and not qa.api._request(owner, base + "/venue-spaces")["items"], "Există deja date logistice.")
    c.note("fixture", eventType="conference", sessions=1, date=date, venues=0, plans=0)
    return base, str(moment_id)


def audit(owner, base, moment_id, capacity):
    workspace_id = base.split("/")[-1]
    room, = qa.api._request(owner, base + "/venue-spaces")["items"]
    summary, = qa.api._request(owner, base + "/seating-plans")["items"]
    plan_id = str(UUID(summary["id"]))
    plan = qa.api._request(owner, base + "/seating-plans/" + plan_id)
    require(room["name"] == ROOM and (room["widthUnits"], room["heightUnits"], room["unit"]) ==
            (100, 70, "arbitrary_grid") and room["deletedAt"] is None, "Sala nu corespunde.")
    require(all(row["workspaceId"] == workspace_id and row["weddingEventId"] == moment_id for row in
                (room, summary, plan)), "Datele provin din alt spațiu sau alt moment.")
    require(plan["id"] == plan_id and plan["version"] == summary["version"]
            and plan["name"] == summary["name"] == PLAN and plan["venueSpaceId"] == summary["venueSpaceId"] == room["id"]
            and plan["status"] == summary["status"] == "draft" and plan["publishedSnapshotId"] is None
            and len(plan["tables"]) == summary["tableCount"] == int(capacity > 0)
            and not plan["floorObjects"] and not plan["assignments"] and summary["assignmentCount"] == 0,
            "Planul sau centralizarea meselor nu corespunde.")
    table_id, table_version, seats = None, None, 0
    if capacity:
        table, = plan["tables"]
        table_id = str(UUID(table["id"]))
        table_version = table["version"]
        seats = len(table["seats"])
        require(table["seatingPlanId"] == plan_id and table["workspaceId"] == workspace_id
                and table["name"] == table["label"] == TABLE and table["shape"] == "round"
                and table["zone"] == ZONE and table["capacity"] == capacity and table["assigned"] == 0
                and not table["locked"] and table["deletedAt"] is None, "Masa nu corespunde.")
        require((table["x"], table["y"], table["width"], table["height"], table["rotation"], table["position"])
                == (55, 50, 84, 84, 0, 0), "Geometria mesei s-a schimbat.")
        require(all(s["tableId"] == table_id and s["workspaceId"] == workspace_id for s in table["seats"])
                and len({s["id"] for s in table["seats"]}) == seats, "Locuri duplicate sau atribuite altei mese.")
    c.note("api-readback", planVersion=plan["version"], tableVersion=table_version, tables=len(plan["tables"]),
           capacity=capacity, seats=seats, assignments=0, published=False)
    return room["id"], plan_id, plan["version"], table_id, table_version, seats


def plans():
    w.enter_more()
    c.click("Logistică")
    w.wait_page("Logistică", c.TITLE, "Planul meselor")
    c.click("Planul meselor")
    w.wait_page("Planul meselor", c.TITLE, "Plan nou")


def detail(capacity, screenshot):
    nodes = w.wait_page(PLAN, c.TITLE, f"Confirmări · 0   Locuri · {capacity}", "Persoane așezate · 0")
    if capacity:
        require(any(node.get("content-desc") == MAP for node in nodes), "Planul grafic nu este accesibil.")
    capture(screenshot)
    if capacity:
        c.controls(f"1. {TABLE} · 0/{capacity}")
        c.controls(ZONE)


def exercise(owner):
    c.sign_in()
    c.step("conferință sintetică cu dată flexibilă" if sys.argv[2:] else "conferință sintetică datată")
    base, moment = prepare(owner)
    w.restore()
    c.step("G12 · plan și spațiu nou")
    plans()
    c.controls("Nu ai creat încă un plan de mese.")
    capture("01-empty")
    c.click("Plan nou")
    w.wait_page("Alege momentul", w.SESSION)
    c.click(w.SESSION)
    w.wait_page("Plan nou", "Nume plan", "Numele spațiului nou")
    c.fill("Nume plan", PLAN)
    c.fill("Numele spațiului nou", ROOM)
    capture("02-plan")
    c.click("Creează planul")
    detail(0, "03-room")
    initial = audit(owner, base, moment, 0)

    c.step("M193 · adăugare masă rotundă")
    c.click("Masă nouă")
    w.wait_page("Masă nouă", "Nume masă", "Capacitate")
    c.fill("Nume masă", TABLE)
    require(c.controls("Capacitate", editor=True).get("text") == "8", "Capacitatea implicită diferă.")
    c.fill("Zonă", ZONE)
    capture("M193")
    require(audit(owner, base, moment, 0) == initial, "Masa a apărut înainte de salvare.")
    c.click("Adaugă masa")
    detail(8, "M074")
    created = audit(owner, base, moment, 8)
    require(created[:2] == initial[:2] and created[2] > initial[2], "Planul inițial nu a fost actualizat.")

    c.step("G12 · schimbare capacitate pe aceeași masă")
    c.click("Editează " + TABLE)
    w.wait_page("Editează masa", "Capacitate")
    require(c.controls("Nume masă", editor=True).get("text") == TABLE
            and c.controls("Zonă", editor=True).get("text") == ZONE, "Editorul nu a păstrat masa.")
    capacity = c.controls("Capacitate", editor=True)
    require(capacity.get("text") == "8", "Se editează altă masă.")
    c.rotation.tap(capacity)
    c.local.shell("input", "keyevent", "KEYCODE_MOVE_END", "KEYCODE_DEL")
    c.fill("Capacitate", "6")
    capture("04-edit-capacity")
    c.click("Salvează")
    detail(6, "05-updated")
    edited = audit(owner, base, moment, 6)
    require(edited[:2] == created[:2] and edited[3] == created[3] and edited[2] > created[2]
            and edited[4] > created[4] and edited[5] == 6, "Versiuni sau locuri neactualizate.")

    c.step("M074 · recitire în aplicație și în NestJS după repornire")
    w.restore()
    plans()
    c.controls("Mese · 1   Persoane · 0")
    c.click(PLAN)
    detail(6, "06-restored")
    c.click("Poziție · " + TABLE)
    w.wait_page(TABLE, "Poziție orizontală", "Poziție verticală")
    for label, expected in (("Poziție orizontală", 55), ("Poziție verticală", 50), ("Lățime", 84),
                            ("Înălțime", 84), ("Rotire în grade", 0)):
        raw = c.controls(label, editor=True).get("text", "").replace(",", ".")
        require(float(raw) == expected, "Poziție sau dimensiuni diferite după repornire.")
    capture("07-geometry")
    c.back()
    w.wait_page(PLAN, "Persoane așezate · 0")
    require(audit(owner, base, moment, 6) == edited, "Date modificate după repornire sau consultarea poziției.")
    if HEIGHT == 1057:
        c.step("Loc individual accesibil, fără publicare")
        c.click(f"1. {TABLE} · 0/6")
        w.wait_page("Locuri la masă", TABLE)
        state = qa.api._request(owner, base + "/seating-plans/" + edited[1])
        first = min(state["tables"][0]["seats"], key=lambda s: s["position"])
        require(not first["accessible"], "Loc deja accesibil.")
        c.click("Locul " + first["label"])
        w.wait_page("Editează locul", "Loc accesibil")
        c.click("Loc accesibil")
        c.click("Salvează locul")
        w.wait_page(PLAN, "Persoane așezate · 0")
        state = qa.api._request(owner, base + "/seating-plans/" + edited[1])
        seat, = (s for s in state["tables"][0]["seats"] if s["id"] == first["id"])
        require(seat["accessible"] and seat["version"] > first["version"] and not state["assignments"]
                and seat["status"] == first["status"] and state["publishedSnapshotId"] is None, "Loc neverificat.")
        c.click(f"1. {TABLE} · 0/6")
        w.wait_page("Locuri la masă", TABLE)
        c.controls("Disponibil · Accesibil")
        capture("08-accessible")
        c.back()
        w.wait_page(PLAN, "Persoane așezate · 0")
    w.assert_empty(owner, base)
    c.back()
    w.wait_page("Planul meselor", PLAN)
    c.back()
    w.wait_page("Logistică", c.TITLE)
    c.back()
    w.more()
    c.click("Schimbă evenimentul")
    w.wait_page("Evenimentele mele", c.TITLE)
    c.click("Deconectare")
    runner.login.welcome()
    runner.login.qa.no_saved_session()


if __name__ == "__main__":
    if len(sys.argv) not in (2, 3) or sys.argv[2:] not in ([], ["flexible"], ["seats"]):
        sys.exit("Utilizare: android-logistics-flow.py DIRECTOR_NOU [flexible|seats]")
    c.target = Path(sys.argv[1])
    c.target.mkdir(parents=True, exist_ok=False)
    signal.signal(signal.SIGTERM, lambda *_: sys.exit(143))
    try:
        runner.run(exercise, HEIGHT)
        print("PASS G12 · sală, plan, masă, capacitate și recitire după repornire.", flush=True)
    except (Exception, SystemExit) as exc:
        frames = [f.lineno for f in traceback.extract_tb(exc.__traceback__)]
        c.note("failure", error=type(exc).__name__, lines=frames)
        print("FAIL logistică", c.stage, type(exc).__name__, frames, flush=True)
        sys.exit(1)
    finally:
        (c.target / "audit.json").write_text(json.dumps(c.diagnostics, ensure_ascii=False, indent=2))
