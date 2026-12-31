#!/usr/bin/env python3
"""M054 · native agenda, task due date, calendar and plan on one private conference."""
from datetime import datetime
from importlib.util import module_from_spec, spec_from_file_location
from pathlib import Path
from uuid import UUID
from zoneinfo import ZoneInfo
import json
import signal
import sys
import traceback

sys.dont_write_bytecode = True
spec = spec_from_file_location("agenda_runner", Path(__file__).with_name("android-budget-flow.py"))
runner = module_from_spec(spec)
spec.loader.exec_module(runner)
c, w, qa, require = runner.c, runner.w, runner.qa, runner.require
SESSION, PLACE, NOTE = "AtelierAudio", "SalaNord", "ProbaMicrofon"
SLOT = "10:00 – 11:00"
TASK = "PregatireAtelier"
DUE = "Termen: " + TASK


def date_and_time(label):
    c.click(label + " · Fără dată")
    c.dialog_button("OK")
    c.dialog_button("OK")


def native_rows(owner, base):
    return [row for row in qa.api._request(owner, base + "/calendar-events")["items"]
            if row["sourceType"] == "native_event"]


def program_entry(edited=False):
    # The first build combined title and time. The timeline has two labels.
    nodes = w.wait_page("Programul zilei", prefix=PLACE)
    title = next((node for node in nodes if node.get("text") in (SESSION, SLOT + " · " + SESSION)), None)
    require(title is not None, "Titlul activității lipsește.")
    if title.get("text") == SESSION:
        require(any(" ".join(n.get("text", "").split()) == SLOT for n in nodes), "Intervalul lipsește.")
    if not edited:
        require(any(n.get("text") == PLACE for n in nodes), "Locul activității lipsește.")
    return title, nodes


def edited_agenda():
    _, nodes = program_entry(True)
    require(any(node.get("text", "").split() == [PLACE, NOTE] for node in nodes),
            "Detaliile activității nu apar în program.")


def read_activity(owner, base, start, edited):
    row, = native_rows(owner, base)
    key = str(UUID(row["sourceId"]))
    activity = qa.api._request(owner, base + "/calendar-events/" + key)
    require(activity == row and row["id"] == key and row["title"] == SESSION and row["location"] == PLACE
            and (row["description"] or "") == (NOTE if edited else "") and row["editable"] is True
            and row["allDay"] is False and row["timezone"] == start.tzinfo.key
            and datetime.fromisoformat(row["startAt"].replace("Z", "+00:00")) == start
            and datetime.fromisoformat(row["endAt"].replace("Z", "+00:00")) == start.replace(hour=11),
            "Activitatea, locul sau intervalul nu corespund.")
    c.note("activity", edited=edited, version=row["version"], startHour=10, endHour=11)
    return key, row["version"]


def read_task(owner, base, start, completed):
    task, = (row for row in qa.api._request(owner, base + "/tasks")["items"] if row["title"] == TASK)
    key = str(UUID(task["id"]))
    saved = qa.api._request(owner, base + "/tasks/" + key)
    due, = (row for row in qa.api._request(owner, base + "/calendar-events")["items"]
            if row["sourceType"] == "task_due" and row["sourceId"] == key)
    require(saved["title"] == TASK and saved["dueAt"] == task["dueAt"] == due["startAt"]
            and datetime.fromisoformat(saved["dueAt"].replace("Z", "+00:00")) == start
            and saved["version"] == task["version"] == due["version"]
            and saved["status"] == task["status"] and (task["status"] == "completed") == completed
            and (saved["completedAt"] is not None) == completed and due["editable"] is False
            and due["title"] == DUE and due["timezone"] == start.tzinfo.key,
            "Calendarul și planul nu mai indică aceeași sarcină.")
    c.note("task", completed=completed, version=task["version"])
    return key, task["version"]


def exercise(owner):
    c.sign_in()
    base, grants = w.prepare(owner)
    bootstrap = qa.api._request(owner, base + "/bootstrap")
    workspace, member = bootstrap["workspace"], bootstrap["membership"]
    required = {"workspace.read", "calendar.read", "calendar.write", "task.read", "task.write", "timeline.read"}
    require(base == "/workspaces/" + workspace["id"] and workspace["eventDate"] is None
            and workspace["status"] == "active" and member["roleTemplate"] == "couple_owner"
            and required <= grants.intersection(member["capabilities"]), "Acces sau eveniment incorect.")
    zone = ZoneInfo(workspace["timezone"])
    w.restore()
    c.step("M054 · program gol și validare fără oră")
    start = datetime.now(zone).replace(hour=10, minute=0, second=0, microsecond=0)
    c.click("Programul zilei")
    w.wait_page("Programul zilei", "Nu ai activități programate pentru această zi.")
    c.click("Adaugă în program")
    c.screen("Activitate nouă")
    c.fill("Titlu", SESSION)
    c.fill("Loc", PLACE)
    c.click("Salvează activitatea")
    c.screen("Alege data și ora de început.")
    c.dialog_button("Am înțeles")
    require(not native_rows(owner, base), "O activitate fără început a fost creată.")
    date_and_time("Început")
    date_and_time("Sfârșit")
    c.click("Salvează activitatea")
    program_entry()
    initial = read_activity(owner, base, start, False)
    c.step("M054 · modificare și anularea ștergerii")
    c.rotation.tap(program_entry(True)[0])
    w.wait_page("Activitate", SESSION, PLACE)
    c.click("Editează activitatea")
    c.controls("Fus orar · " + zone.key)
    c.fill("Notițe", NOTE)
    c.click("Salvează activitatea")
    edited_agenda()
    c.capture("M054")
    edited = read_activity(owner, base, start, True)
    require(edited[0] == initial[0] and edited[1] > initial[1], "Editarea a duplicat activitatea.")
    c.rotation.tap(program_entry(True)[0])
    w.wait_page("Activitate", SESSION, PLACE, NOTE)
    c.click("Șterge activitatea")
    c.screen("Ștergi activitatea?")
    c.dialog_button("Anulează")
    require(read_activity(owner, base, start, True) == edited, "Anularea a schimbat activitatea.")
    c.step("M054 · sarcină cu termen și finalizare din calendar")
    w.restore()
    c.click("Adaugă o sarcină")
    c.screen("Sarcină nouă")
    c.fill("Titlu", TASK)
    date_and_time("Termen")
    c.click("Creează sarcina")
    c.screen("Sarcină")
    c.screen(TASK)
    pending = read_task(owner, base, start, False)
    c.back()
    w.home()
    c.click("Calendar")
    w.wait_page("Calendar", "Azi")
    c.controls(SESSION)
    c.controls(DUE)
    c.capture("M054-calendar")
    c.click(DUE)
    c.screen("Sarcină")
    c.screen(TASK)
    c.click("Marchează ca finalizată")
    c.controls("Redeschide sarcina")
    done = read_task(owner, base, start, True)
    require(done[0] == pending[0] and done[1] > pending[1], "Finalizarea nu a actualizat sarcina.")
    c.back()
    w.wait_page("Calendar", "Azi")
    c.controls(DUE)
    c.back()
    w.wait_page("Plan", c.TITLE)
    c.click("Sarcini")
    c.screen("Finalizate", "Button")
    c.click("Finalizate")
    c.controls(TASK)
    c.capture("M054-plan")
    c.step("M054 · persistă după repornire și ștergere confirmată")
    w.restore()
    c.click("Programul zilei")
    edited_agenda()
    c.rotation.tap(program_entry(True)[0])
    w.wait_page("Activitate", SESSION, PLACE, NOTE)
    c.capture("M054-restored")
    require(read_activity(owner, base, start, True) == edited and read_task(owner, base, start, True) == done,
            "Date schimbate la repornire.")
    c.click("Șterge activitatea")
    c.dialog_button("Șterge")
    w.wait_page("Programul zilei", "Nu ai activități programate pentru această zi.")
    require(not native_rows(owner, base) and read_task(owner, base, start, True) == done,
            "Ștergerea a afectat și sarcina din plan.")
    w.assert_empty(owner, base)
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
        runner.run(exercise)
        print("PASS M054 · program, validare, editare, calendar, finalizare, plan și persistență.")
    except (Exception, SystemExit) as exc:
        frames = [f.lineno for f in traceback.extract_tb(exc.__traceback__)]
        c.note("failure", error=type(exc).__name__, lines=frames)
        print("FAIL program", c.stage, type(exc).__name__, frames)
        sys.exit(1)
    finally:
        (c.target / "audit.json").write_text(json.dumps(c.diagnostics, ensure_ascii=False, indent=2))
