#!/usr/bin/env python3
"""M223 · Native edit of a single private conference item at 500 × 1050."""
from datetime import datetime, timedelta, timezone
from importlib.util import module_from_spec, spec_from_file_location
from pathlib import Path
from urllib.request import Request
from uuid import UUID, uuid4
from zoneinfo import ZoneInfo
import json
import signal
import sys
import traceback

sys.dont_write_bytecode = True
spec = spec_from_file_location("day_checks", Path(__file__).with_name("android-day-checks-flow.py"))
checks = module_from_spec(spec)
spec.loader.exec_module(checks)
runner, c, w, qa, require = checks.runner, checks.c, checks.w, checks.qa, checks.require
day = checks.day
HEIGHT = 1050
EDIT, SAVE, CONFIRM = "Editează momentul", "Salvează momentul", "Actualizezi momentul?"
LOCATION, DESCRIPTION, CRITICAL = "Loc, opțional", "Descriere, opțional", "Moment critic"
NOTE, OTHER_NOTE = "ControlScena", "VerificareTehnica"
CONFLICT = "Datele s-au schimbat. Verifică ultima versiune înainte de a salva."


def exercise(owner):
    c.sign_in()
    base, _ = w.prepare(owner, dated=True)
    grants = runner.test_plan(owner, base, "PRO")
    require({"wedding_day.read", "wedding_day.write"} <= grants, "Acces incomplet la program.")

    def get(path):
        return qa.api._request(owner, base + path)

    workspace = get("/bootstrap")["workspace"]
    require(base == "/workspaces/" + str(UUID(workspace["id"])) and workspace["eventType"] == "conference"
            and not get(day.PLANS)["items"], "Este necesară o conferință nouă.")
    w.assert_empty(owner, base)
    session, = (event for event in get(day.CENTER)["availableEvents"] if event["title"] == w.SESSION)
    date = workspace["eventDate"][:10]
    zone = workspace["timezone"]
    start = datetime.fromisoformat(date + "T10:00:00").replace(tzinfo=ZoneInfo(zone))

    def write(path, data, version=None):
        headers = {"Content-Type": "application/json", "X-CSRF-Token": qa.workspace.csrf(owner)}
        if version is None:
            headers["Idempotency-Key"] = str(uuid4())
        else:
            headers["If-Match"] = str(version)
        request = Request(qa.api._BASE + base + path, method="POST" if version is None else "PATCH",
                          data=json.dumps(data).encode(), headers=headers)
        with owner.open(request, timeout=16) as response:
            require(response.status in (200, 201), "Pregătirea programului a eșuat.")
            result = json.load(response)["data"]
            require(result["workspaceId"] == workspace["id"] and result["weddingEventId"] == session["id"],
                    "Alt spațiu sau altă sesiune.")
            return result

    def instant(minutes):
        return (start + timedelta(minutes=minutes)).astimezone(timezone.utc)

    def stamp(minutes):
        return instant(minutes).isoformat().replace("+00:00", "Z")

    plan = write(day.PLANS, dict(name=w.SESSION, weddingEventId=session["id"], timezone=zone, operationalDate=date))
    route = day.PLANS + "/" + str(UUID(plan["id"]))
    endpoint = route + "/run-of-show"
    require(plan["status"] == "DRAFT" and not plan["runOfShow"], "Planul inițial nu este gol.")
    for index, name in enumerate((day.ITEM, day.OTHER)):
        write(endpoint + "/items", dict(title=name, position=index, plannedStartAt=stamp(60 * index),
                                        plannedEndAt=stamp(60 * index + 10), isGuestVisible=False, isCritical=False))

    def read():
        rows = get(endpoint)["items"]
        require(tuple(row["title"] for row in rows) == (day.ITEM, day.OTHER) and all(
            row["workspaceId"] == workspace["id"] and row["planId"] == plan["id"]
            and row["weddingEventId"] == session["id"] and row["position"] == index
            and not row["isGuestVisible"] and row["status"] == "NOT_STARTED"
            and not row["actualStartAt"] and not row["actualEndAt"]
            for index, row in enumerate(rows)), "Program modificat în afara selecției.")
        return rows

    original, untouched = read()
    require(not original["locationName"] and not original["description"] and not original["isCritical"],
            "Câmpuri completate înaintea editării.")

    def verify(before, note, end, critical):
        row, other = read()
        require(other == untouched and row["id"] == original["id"] and row["version"] == before["version"] + 1
                and row["description"] == note and row["locationName"] == day.PLACE
                and row["isCritical"] is critical and row["plannedStartAt"] == original["plannedStartAt"]
                and (row["plannedEndAt"] is None if end is None else
                     datetime.fromisoformat(row["plannedEndAt"].replace("Z", "+00:00")) == instant(end)),
                "Editarea a schimbat alte momente, versiunea sau intervalul greșit.")
        c.note("verified-edit", version=row["version"], critical=critical, endMinutes=end)
        return row

    def reopen():
        checks.center()
        c.click("Program")
        checks.schedule()
        c.click(day.ITEM)
        return w.wait_page(day.ITEM, "Neînceput")

    def form():
        c.click(EDIT)
        w.wait_page(EDIT, "Titlu", LOCATION)
        require(c.controls("Titlu", editor=True).get("text") == day.ITEM, "Alt moment în formular.")

    def submit(expect_end):
        c.click(SAVE)
        nodes = c.screen(CONFIRM)
        require(any(day.ITEM in text and "Doar acest moment" in text and zone in text and "10:00" in text
                    and ("10:30" in text) == expect_end and "10:10" not in text
                    for text in (n.get("text", "") for n in nodes)), "Confirmarea arată alt interval sau alt moment.")

    c.step("M223 · anulare cu păstrarea formularului")
    reopen()
    form()
    c.fill(LOCATION, day.PLACE)
    c.fill(DESCRIPTION, NOTE)
    c.click(CRITICAL)
    c.click("Elimină ora de sfârșit")
    c.controls("Sfârșit, opțional")
    submit(False)
    c.capture("M223-edit-confirm", HEIGHT)
    c.dialog_button("Anulează")
    require(c.controls(CRITICAL).get("checked") == "true"
            and c.controls(DESCRIPTION, editor=True).get("text") == NOTE
            and c.controls(LOCATION, editor=True).get("text") == day.PLACE
            and read() == [original, untouched], "Anularea a scris în program sau a pierdut datele.")
    c.capture("M223-edit", HEIGHT)
    submit(False)
    c.dialog_button("Actualizează")
    checks.schedule()
    saved = verify(original, NOTE, None, True)

    c.step("M223 · recitire și conflict de versiune înainte de confirmare")
    nodes = reopen()
    c.inspect_controls((day.PLACE, NOTE, CRITICAL), nodes)
    form()
    require(c.controls(CRITICAL).get("checked") == "true", "Marcajul critic nu a persistat.")
    c.click(CRITICAL)
    c.click("Sfârșit, opțional")
    c.dialog_button("OK")
    c.dialog_button("OK")
    submit(True)
    write("/event-day/run-of-show/items/" + str(UUID(saved["id"])), {"description": OTHER_NOTE}, saved["version"])
    parallel = verify(saved, OTHER_NOTE, None, True)
    c.dialog_button("Actualizează")
    c.screen(CONFLICT)
    c.capture("M223-edit-conflict", HEIGHT)
    c.dialog_button("Am înțeles")
    require(c.controls(DESCRIPTION, editor=True).get("text") == NOTE and read() == [parallel, untouched],
            "Editarea concurentă a fost suprascrisă sau formularul s-a pierdut.")

    c.step("M223 · actualizare după reîncărcare și verificarea intervalului local")
    reopen()
    form()
    require(c.controls(DESCRIPTION, editor=True).get("text") == OTHER_NOTE
            and c.controls(CRITICAL).get("checked") == "true", "Formularul nu a recitit modificarea concurentă.")
    c.click(CRITICAL)
    c.click("Sfârșit, opțional")
    c.dialog_button("OK")
    c.dialog_button("OK")
    submit(True)
    c.dialog_button("Actualizează")
    checks.schedule()
    final = verify(parallel, OTHER_NOTE, 30, False)
    nodes = reopen()
    c.inspect_controls((OTHER_NOTE, day.PLACE, EDIT), nodes)
    require(any("10:00" in n.get("text", "") and "10:30" in n.get("text", "") and zone in n.get("text", "")
                for n in nodes) and not any(n.get("text") == CRITICAL for n in nodes)
            and read() == [final, untouched], "Intervalul actualizat nu persistă după repornire.")
    c.capture("M223-edit-restored", HEIGHT)
    latest = get(route)
    require(latest["status"] == "DRAFT" and latest["version"] == plan["version"]
            and all(not latest[key] for key in ("announcements", "incidents", "contacts", "checklists")),
            "Publicare sau efect secundar neașteptat.")
    w.assert_empty(owner, base)
    w.restore()
    c.click("Schimbă evenimentul")
    w.wait_page("Evenimentele mele", c.TITLE)
    c.click("Deconectare")
    runner.login.welcome()
    runner.login.qa.no_saved_session()


if __name__ == "__main__":
    if len(sys.argv) != 2:
        sys.exit("android-day-edit.py DIR")
    c.target = Path(sys.argv[1])
    c.target.mkdir(parents=True, exist_ok=False)
    signal.signal(signal.SIGTERM, lambda *_: sys.exit(143))
    try:
        runner.run(exercise, HEIGHT)
        print("PASS M223 · editare individuală, anulare, conflict și repornire.")
    except (Exception, SystemExit) as exc:
        frames = [f.lineno for f in traceback.extract_tb(exc.__traceback__)]
        c.note("failure", error=type(exc).__name__, lines=frames)
        print("FAIL editare moment", c.stage, type(exc).__name__, frames)
        sys.exit(1)
    finally:
        (c.target / "audit.json").write_text(json.dumps(c.diagnostics, ensure_ascii=False, indent=2))
