#!/usr/bin/env python3
"""M194–195. Android assigns an intact QA household after declining an undersized table."""
from importlib.util import module_from_spec, spec_from_file_location
from pathlib import Path
from urllib.request import Request
from uuid import UUID, uuid4
import json
import signal
import sys
import traceback

sys.dont_write_bytecode = True
spec = spec_from_file_location("seating", Path(__file__).with_name("android-logistics-flow.py"))
seating = module_from_spec(spec)
spec.loader.exec_module(seating)
runner, c, w, qa, require = seating.runner, seating.c, seating.w, seating.qa, seating.require

HEIGHT = 1057  # Both P65 reference PNGs are 500 × 1057.
GROUP = "Familia Test"
NAMES = ("Ioana Test", "Mihai Test")
SMALL, LARGE = "Masa 3", "Masa 4"
REASON = "VerificareLocala"
KEEP = "Păstrează familia împreună"
ACTION = "Așază la masa 4"


def fixture(owner):
    base, moment = seating.prepare(owner)
    workspace = base.split("/")[-1]
    grants = qa.api._request(owner, base + "/bootstrap")["membership"]["capabilities"]
    require({"guest.read", "guest.write", "seating.read", "seating.write", "seating.assign"} <= set(grants),
            "Lipsesc permisiuni de așezare.")
    require(not qa.api._request(owner, base + "/guests")["items"], "Participanți preexistenți.")

    def create(route, data):
        headers = {"Content-Type": "application/json", "X-CSRF-Token": qa.workspace.csrf(owner),
                   "Idempotency-Key": str(uuid4())}
        request = Request(qa.api._BASE + base + route, method="POST", headers=headers, data=json.dumps(data).encode())
        with owner.open(request, timeout=16) as response:
            require(response.status == 201, "Crearea datelor locale a eșuat.")
            row = json.load(response)["data"]
            require(row["workspaceId"] == workspace, "Date create în alt spațiu.")
            return str(UUID(row["id"]))

    household = create("/households", dict(name=GROUP, side="COMMON", preferredLanguage="ro"))
    guests = set()
    for person in NAMES:
        first, last = person.split()
        guests.add(create("/guests", dict(firstName=first, lastName=last, householdId=household,
                                         email=None, phone=None, preferredLanguage="ro", side="COMMON")))
    require(len(guests) == 2, "Grupul nu are doi membri distincți.")
    venue = create("/venue-spaces", dict(weddingEventId=moment, name=seating.ROOM, widthUnits=100,
                                         heightUnits=70, unit="arbitrary_grid"))
    plan_id = create("/seating-plans", dict(name=seating.PLAN, venueSpaceId=venue, weddingEventId=moment))
    route = "/seating-plans/" + plan_id
    tables = {}
    for position, title in enumerate((SMALL, LARGE)):
        # Equal nominal capacities. Only the first table has a reserved chair.
        seats = [dict(position=0, label="A", status="available"),
                 dict(position=1, label="B", status="reserved" if title == SMALL else "available")]
        tables[title] = create(route + "/tables", dict(name=title, label=title, shape="round", capacity=2,
                              x=55 + 175 * position, y=50, width=84, height=84, position=position, seats=seats))
    c.note("fixture", members=2, tables=2, available=[1, 2], invitations=0)

    def verify(expected):
        plan = qa.api._request(owner, base + route)
        summary, = qa.api._request(owner, base + "/seating-plans")["items"]
        require(plan["id"] == summary["id"] == plan_id and plan["workspaceId"] == workspace
                and plan["weddingEventId"] == moment and plan["venueSpaceId"] == venue
                and plan["status"] == "draft" and plan["publishedSnapshotId"] is None
                and plan["version"] == summary["version"] and summary["tableCount"] == 2,
                "Plan, versiune sau spațiu incorect.")
        rows = plan["assignments"]
        require(len(rows) == summary["assignmentCount"] == expected
                and {a["guestId"] for a in rows} == (guests if expected else set())
                and len({a["id"] for a in rows}) == expected, "Grup separat sau înregistrări duplicate.")
        # No RSVP was sent. Nest marks explicit manual overrides as conflicts.
        require(all(a["workspaceId"] == workspace and a["weddingEventId"] == moment and a["seatingPlanId"] == plan_id
                    and a["seatingTableId"] == tables[LARGE] and a["seatingSeatId"] is None
                    and a["source"] == "manual" and not a["locked"] and a["overrideReason"] == REASON
                    and a["status"] == "conflict" for a in rows), "Masa, locul fix sau motivul diferă.")
        require({g["id"] for g in plan["guests"]} == (guests if expected else set())
                and all(g["householdId"] == household and g["assigned"] and not g["eligible"] for g in plan["guests"]),
                "Grup sau eligibilitate neașteptată.")
        require([t["name"] for t in plan["tables"]] == [SMALL, LARGE], "Mese sau ordine diferite.")
        chair_ids = set()
        for table in plan["tables"]:
            title = table["name"]
            seats = table["seats"]
            require(table["id"] == tables[title] and table["capacity"] == len(seats) == 2
                    and table["assigned"] == (0 if title == SMALL else expected)
                    and [s["status"] for s in seats] == ["available", "reserved" if title == SMALL else "available"]
                    and table["assigned"] <= sum(s["status"] == "available" for s in seats)
                    and all(s["workspaceId"] == workspace and s["tableId"] == table["id"] for s in seats),
                    "Rezervare sau capacitate pierdută.")
            chair_ids.update(s["id"] for s in seats)
        require(len(chair_ids) == 4, "Locuri duplicate.")
        c.note("api-readback", version=plan["version"], assignments=expected, reserved=1, published=False)
        return plan["version"], sorted(chair_ids), sorted((a["id"], a["version"]) for a in rows)

    return base, verify


def open_plan(assigned):
    seating.plans()
    c.controls(f"Mese · 2   Persoane · {assigned}")
    c.click(seating.PLAN)
    w.wait_page(seating.PLAN, "Confirmări · 0   Locuri · 4", f"Persoane așezate · {assigned}")


def exercise(owner):
    c.sign_in()
    c.step("G12 · două mese cu aceeași capacitate și un loc rezervat")
    base, verify = fixture(owner)
    initial = verify(0)
    w.assert_empty(owner, base)
    w.restore()
    open_plan(0)

    c.step("M194 · selecția implicită păstrează grupul")
    c.click("Așază un grup")
    w.wait_page("Alege grupul", GROUP)
    c.click(GROUP)
    nodes = w.wait_page("Așază grupul", "Selectează invitații", GROUP, *NAMES)
    for control in c.inspect_controls((GROUP, *NAMES, KEEP), nodes).values():
        require(control.get("checked") == "true", "Selecția grupului este incompletă.")
    c.controls("Au nevoie de 2 locuri.")
    c.capture("M194", HEIGHT)
    c.click(NAMES[0])
    c.controls("Selectează cel puțin o persoană.")
    require(c.controls(NAMES[1]).get("checked") == "false", "Deselectarea a separat grupul.")
    c.click(GROUP)
    c.controls("Au nevoie de 2 locuri.")
    c.fill("Motiv pentru persoanele fără confirmare", REASON)
    c.controls("Locuri insuficiente · 1 din 2")
    c.controls("Locuri disponibile · 2")
    c.click(SMALL)

    c.step("M195 · alternativa exclude locul rezervat")
    nodes = w.wait_page("Schimbă masa", "Un singur loc liber", "Selectează o masă disponibilă", ACTION)
    option, = (n for n in nodes if n.get("class") == "android.widget.RadioButton")
    require(option.get("text") == LARGE + " · 2 locuri libere" and option.get("checked") == "true",
            "Este oferită o masă care nu poate primi întregul grup.")
    c.capture("M195", HEIGHT)
    require(verify(0) == initial, "Selectarea unei alternative a modificat planul.")
    c.click(ACTION)
    c.screen("Așază grupul")
    c.capture("03-confirm", HEIGHT)
    c.dialog_button("Anulează")
    w.wait_page("Schimbă masa", "Un singur loc liber", ACTION)
    require(verify(0) == initial, "Anularea a schimbat planul sau locurile.")

    c.step("M194 · confirmare unică și recitire")
    c.click(ACTION)
    c.screen("Așază grupul")
    c.dialog_button("Confirmă")
    w.wait_page(seating.PLAN, "Persoane așezate · 2")
    saved = verify(2)
    require(saved[0] == initial[0] + 1 and saved[1] == initial[1], "Nu a fost o singură actualizare a planului.")
    c.controls("1. Masa 3 · 0/2")
    c.controls("2. Masa 4 · 2/2")
    c.capture("04-saved", HEIGHT)

    c.step("G12 · ambii membri la aceeași masă după repornire")
    w.restore()
    open_plan(2)
    c.click("2. Masa 4 · 2/2")
    w.wait_page("Locuri la masă", LARGE, "Persoane · 2   Locuri utilizabile · 2", *NAMES)
    c.controls("Fără loc fix")
    c.controls("Masa este plină. Poți alege locuri fixe pentru persoanele deja așezate.")
    c.controls("Fără alocare fixă")
    c.capture("05-reopened", HEIGHT)
    c.back()
    w.wait_page(seating.PLAN, "Persoane așezate · 2")
    c.click("1. Masa 3 · 0/2")
    w.wait_page("Locuri la masă", SMALL, "Persoane · 0   Locuri utilizabile · 1", "Rezervat")
    require(verify(2) == saved, "Așezarea nu a persistat după repornire.")
    w.assert_empty(owner, base)
    c.back()
    w.wait_page(seating.PLAN, "Persoane așezate · 2")
    c.back()
    w.wait_page("Planul meselor", seating.PLAN)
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
    if len(sys.argv) != 2:
        sys.exit("Utilizare: android-seating-group-flow.py DIRECTOR_NOU")
    c.target = Path(sys.argv[1])
    c.target.mkdir(parents=True, exist_ok=False)
    signal.signal(signal.SIGTERM, lambda *_: sys.exit(143))
    try:
        runner.run(exercise, HEIGHT)
        print("PASS M194–195 · grup, alternativă, anulare, persistență și loc rezervat.")
    except (Exception, SystemExit) as exc:
        frames = [f.lineno for f in traceback.extract_tb(exc.__traceback__)]
        c.note("failure", error=type(exc).__name__, lines=frames)
        print("FAIL grup la masă", c.stage, type(exc).__name__, frames)
        sys.exit(1)
    finally:
        (c.target / "audit.json").write_text(json.dumps(c.diagnostics, ensure_ascii=False, indent=2))
