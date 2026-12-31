#!/usr/bin/env python3
"""M060 · Familia Pop, meniuri și alocări din planul publicat, localQa 500×1055."""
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
spec = spec_from_file_location("couple", Path(__file__).with_name("android-search-couple.py"))
couple = module_from_spec(spec)
spec.loader.exec_module(couple)
c, w, qa, require = couple.c, couple.w, couple.qa, couple.require
multi, group = couple.multi, couple.group
PLAN, TABLE = "Sala Nord", "Masa 4"
DETAILS = ("Vegetarian · Masa 4", "Clasic · Masa 4")


def fixture(owner):
    # The existing private fixture requires an empty account and creates the
    # only conference, two confirmed guests and their individual menu choices.
    family = couple.fixture(owner)
    summary, people, answer = family()
    workspace, = qa.api._request(owner, "/workspaces")
    wid = str(UUID(workspace["id"]))
    base = "/workspaces/" + wid
    moment, = {str(UUID(reply["eventId"])) for member in answer["members"] for reply in member["responses"]}
    guests = [p["id"] for p in people]
    require(workspace["title"] == c.TITLE and workspace["role"] == "couple_owner"
            and workspace["eventType"] == "conference" and summary["workspaceId"] == wid
            and len(set(guests)) == 2 and all(p["workspaceId"] == wid for p in people),
            "M060 — conferința sau membrii nu corespund.")

    def get(path):
        return qa.api._request(owner, base + path)

    def create(path, **values):
        return couple.change.create(owner, base, path, values)

    grants = multi.runner.test_plan(owner, base, "PLUS")
    require({"guest.read", "guest.read_pii", "menu.read", "seating.read", "seating.write",
             "seating.assign", "seating.publish"} <= grants and not get("/seating-plans")["items"]
            and not get("/venue-spaces")["items"], "M060 — acces incomplet sau plan preexistent.")
    c.step("M060 · o masă și două locuri distincte în singurul plan al conferinței")
    venue = create("/venue-spaces", weddingEventId=moment, name=PLAN, widthUnits=100,
                   heightUnits=70, unit="arbitrary_grid")
    plan = create("/seating-plans", weddingEventId=moment, venueSpaceId=venue, name=PLAN)
    path = "/seating-plans/" + plan
    table = create(path + "/tables", name=TABLE, label="4", shape="round", capacity=2,
                   x=50, y=50, width=84, height=84, position=0,
                   seats=[dict(position=i, label=str(i + 1), status="available") for i in range(2)])
    draft = get(path)
    row, = draft["tables"]
    seats = {s["position"]: s["id"] for s in row["seats"]}
    require(draft["workspaceId"] == wid and draft["id"] == plan and draft["weddingEventId"] == moment
            and draft["status"] == "draft" and not draft["assignments"] and row["id"] == table
            and set(seats) == {0, 1} and len(set(seats.values())) == 2
            and {g["id"] for g in draft["guests"] if g["eligible"]} == set(guests),
            "M060 — plan, locuri sau eligibilitate incorecte.")

    def write(suffix, method, version, values):
        headers = {"Content-Type": "application/json", "X-CSRF-Token": qa.workspace.csrf(owner),
                   "If-Match": str(version), "Idempotency-Key": str(uuid4())}
        request = Request(qa.api._BASE + base + path + suffix, method=method, headers=headers,
                          data=json.dumps(values).encode())
        with owner.open(request, timeout=16) as response:
            require(response.status in (200, 201), "M060 — alocare sau publicare refuzată.")
            return json.load(response)["data"]

    allocated = write("/assignments", "PUT", draft["version"], dict(assignments=[
        dict(guestId=person, tableId=table, seatId=seats[i]) for i, person in enumerate(guests)]))
    require(allocated["changed"] == 2 and allocated["version"] == draft["version"] + 1,
            "M060 — alocare incompletă.")
    published = write("/publish", "POST", allocated["version"], {})
    snapshot = published["snapshot"]
    require(snapshot["workspaceId"] == wid and snapshot["seatingPlanId"] == plan
            and snapshot["guestCount"] == snapshot["seatCount"] == 2 and snapshot["tableCount"] == 1,
            "M060 — versiunea publicată nu corespunde.")

    def audit():
        listed, = get("/seating-plans")["items"]
        current = get(path)
        require(all(p["workspaceId"] == wid and p["weddingEventId"] == moment and p["id"] == plan
                    and p["name"] == PLAN and p["venueSpaceId"] == venue and p["status"] == "published"
                    and p["version"] == allocated["version"] + 1
                    and p["activeSnapshotId"] == p["publishedSnapshotId"] == snapshot["id"]
                    for p in (listed, current)) and current["hasUnpublishedChanges"] is False
                and listed["tableCount"] == 1 and listed["assignmentCount"] == 2,
                "M060 — planul publicat s-a schimbat.")
        desk, = current["tables"]
        rows = current["assignments"]
        require(desk["id"] == table and desk["name"] == TABLE and desk["label"] == "4"
                and desk["assigned"] == desk["capacity"] == len(rows) == 2
                and {a["guestId"]: a["seatingSeatId"] for a in rows} == dict(zip(guests, (seats[0], seats[1])))
                and all(a["workspaceId"] == wid and a["weddingEventId"] == moment
                        and a["seatingPlanId"] == plan and a["seatingTableId"] == table
                        and a["status"] == "active" and a["overrideReason"] is None for a in rows),
                "M060 — alocări schimbate sau în conflict.")
        require({g["id"]: g["menu"]["name"] for g in current["guests"] if g["assigned"] and g["eligible"]
                 and g["householdId"] == summary["id"]} == dict(zip(guests, couple.MENUS, strict=True)),
                "M060 — meniurile din plan nu corespund grupului.")
        return family(), sorted((a["id"], a["version"]) for a in rows), desk["version"]

    return audit


def inspect_group(returned=False):
    nodes = w.wait_page(couple.FAMILY, couple.CONFIRMED, *couple.NAMES, "ORGANIZARE")
    rows = []
    for name, detail in zip(couple.NAMES, DETAILS, strict=True):
        row = group.row(nodes, name)
        require([n.get("text") for n in row.iter("node") if n.get("text")] == [name, detail],
                "M060 — meniul sau masa nu apar lângă persoana corectă.")
        rows.append(list(map(int, re.findall(r"-?\d+", row.get("bounds")))))
    require(rows[0][3] <= rows[1][1], "M060 — rânduri inversate sau suprapuse.")
    if not returned:
        group.capture(nodes, "M060")
    c.note("household", returned=returned, confirmed=2, assigned=2, distinctSeats=True, rows=rows)


def exercise(owner):
    c.step("M060 · profil de referință și cont sintetic")
    require(multi.ui.display() == ("500x1055", "200", "1.0", "no", False), "M060 — profil diferit.")
    c.sign_in()
    audit = fixture(owner)
    before = audit()
    w.restore()
    w.enter_more()
    c.click(multi.FIELD)
    w.wait_page("Căutare", "Caută")
    c.fill(multi.FIELD, couple.TERM)
    c.click("Caută")
    c.rotation.tap(couple.result())
    c.step("M060 · meniuri și masă pentru ambele persoane, apoi revenire din plan")
    inspect_group()
    c.click("Mese")
    w.wait_page("Planul meselor", c.TITLE, PLAN, "Mese · 1   Persoane · 2")
    c.back()
    inspect_group(returned=True)
    c.back()
    couple.result()
    c.back()
    w.more()
    require(audit() == before, "M060 — consultarea a modificat grupul, răspunsurile sau alocările.")
    c.click("Schimbă evenimentul")
    w.wait_page("Evenimentele mele", c.TITLE)
    c.click("Deconectare")
    multi.runner.login.welcome()
    multi.runner.login.qa.no_saved_session()
    c.note("verified", publishedPlans=1, unchanged=True, returnedToSearch=True, campaigns=0, logout=True)


if __name__ == "__main__":
    if len(sys.argv) != 2:
        sys.exit("android-household-seating.py OUTPUT")
    c.target = Path(sys.argv[1])
    c.target.mkdir(mode=0o700, parents=True, exist_ok=False)
    signal.signal(signal.SIGTERM, lambda *_: sys.exit(143))
    try:
        multi.runner.run(exercise, multi.HEIGHT)
        print("PASS M060 · două meniuri, două locuri la Masa 4, revenire și recitire.")
    except (Exception, SystemExit) as exc:
        frames = [(Path(f.filename).name, f.lineno) for f in traceback.extract_tb(exc.__traceback__)]
        c.note("failure", error=type(exc).__name__, frames=frames)
        print("FAIL M060", c.stage, type(exc).__name__, frames, flush=True)
        sys.exit(1)
    finally:
        (c.target / "audit.json").write_text(json.dumps(c.diagnostics, ensure_ascii=False, indent=2), encoding="utf-8")
