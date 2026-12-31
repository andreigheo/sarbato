#!/usr/bin/env python3
"""M199–M201. One synthetic owner, in-app reminder and real task/calendar reads."""
from datetime import datetime, timedelta, timezone
from importlib.util import module_from_spec, spec_from_file_location
from pathlib import Path
from time import sleep
from urllib.parse import urlencode
from uuid import UUID
from zoneinfo import ZoneInfo
import json
import signal
import sys
import traceback

sys.dont_write_bytecode = True
spec = spec_from_file_location("private_runner", Path(__file__).with_name("android-budget-flow.py"))
runner = module_from_spec(spec)
spec.loader.exec_module(runner)
c, w, qa, require = runner.c, runner.w, runner.qa, runner.require
TASK = "CoordonareSala"
DAY = "Cu o zi înainte"
CHANNEL = "Trimite mementoul prin email"
SHARE = "Alege cum anunți echipa după salvare"


def choose_date(day, advance=False):
    # Native CalendarView exposes each day as an accessibility node. No assumed
    # coordinates, first weekday, language or host date.
    if advance:
        next_month, = [n for n in c.rotation.snapshot() if n.get("resource-id") == "android:id/next"]
        c.rotation.tap(next_month)
        sleep(.6)
    days = [n for n in c.rotation.snapshot() if n.get("text") == str(day)
            and n.get("enabled") == "true" and n.get("content-desc")]
    require(len(days) == 1, "Ziua din selectorul Android nu este unică.")
    c.rotation.tap(days[0])
    c.dialog_button("OK")
    c.dialog_button("OK")


def check_preview(deadline, following):
    require(c.controls(CHANNEL).get("checked") == "false", "Canal extern selectat.")
    previous = deadline - timedelta(days=1)
    def preview():
        return [n.get("text", "") for n in c.rotation.snapshot()
                if n.get("text", "").startswith("Pentru tine · în aplicație")]

    lines = preview()
    if not lines:
        c.controls(following)
        lines = preview()
    require(len(lines) == 1 and f"\n{previous.day} " in lines[0]
            and f"{previous.year} · 09:00 " in lines[0] and lines[0].endswith(str(deadline.tzinfo)),
            "Ora mementoului nu a fost recalculată în fusul evenimentului.")


def exercise(owner):
    c.sign_in()
    base, grants = w.prepare(owner, dated=True)
    require({"task.write", "task.read", "task.assign", "team.read", "calendar.read"} <= grants,
            "Drepturi insuficiente.")

    def read(path):
        return qa.api._request(owner, base + path)

    bootstrap = read("/bootstrap")
    zone = ZoneInfo(bootstrap["workspace"]["timezone"])
    member = str(UUID(bootstrap["membership"]["id"]))
    person, = [m for m in read("/members")["members"] if m["status"] == "active"]
    require(person["id"] == member and person["name"] and not read("/tasks")["items"],
            "Spațiul de test nu este gol sau proprietarul nu este singurul membru.")
    w.restore()
    c.step("M199 · sarcină atribuită proprietarului sintetic")
    c.click("Adaugă o sarcină")
    c.screen("Sarcină nouă")
    c.fill("Titlu", TASK)
    c.click("Responsabil · Neatribuită")
    option, = [n for n in c.rotation.snapshot() if n.get("text") == person["name"]]
    c.rotation.tap(option)
    now = datetime.now(zone)
    first = (now.replace(day=1) + timedelta(days=32)).replace(day=12, hour=10, minute=0, second=0, microsecond=0)
    last = first + timedelta(days=2)
    c.click("Termen · Fără dată")
    choose_date(first.day, advance=True)
    c.controls("Memento · Fără memento")
    c.capture("M199", 1056)
    c.click("Creează sarcina")
    c.screen("Sarcină")
    c.screen(TASK)
    initial, = read("/tasks")["items"]
    task_id = str(UUID(initial["id"]))

    def verify(expected, version):
        def instant(raw):
            return datetime.fromisoformat(raw.replace("Z", "+00:00")).astimezone(zone)

        def utc(value):
            return value.astimezone(timezone.utc).isoformat().replace("+00:00", "Z")

        listed, = read("/tasks")["items"]
        task = read("/tasks/" + task_id)
        for item in (listed, task):
            require(item["id"] == task_id and item["title"] == TASK and item["status"] == "not_started"
                    and item["assigneeMembershipId"] == member and item["version"] == version
                    and instant(item["dueAt"]) == expected, "Sarcina, responsabilul sau versiunea diferă.")
        query = urlencode({"from": utc(first - timedelta(days=1)), "to": utc(last + timedelta(days=1))})
        projection, = [item for item in read("/calendar-events?" + query)["items"]
                       if item["sourceType"] == "task_due" and item["sourceId"] == task_id]
        require(instant(projection["startAt"]) == expected and projection["version"] == version,
                "Proiecție de calendar incorectă.")
        c.note("verified", version=version, assigned=True, day=expected.day, hour=expected.hour)

    version = initial["version"]
    verify(first, version)
    c.step("M200 · memento în aplicație cu o zi înainte")
    c.click("Configurează un memento")
    c.screen("Amintește-mi")
    c.click(DAY)
    require(c.controls(DAY).get("checked") == "true", "Opțiunea nu este bifată.")
    c.controls("Ora · 09:00")
    check_preview(first, "Gata")
    c.capture("M200", 1056)
    c.click("Gata")
    c.screen("Sarcină")
    # GET /tasks omits reminders. Version confirms PATCH, not eventual delivery.
    verify(first, version + 1)

    def move():
        c.click("Termen")
        c.screen("Reprogramare")
        c.click("Schimbă data și ora")
        choose_date(last.day)
        c.controls("Ora · 10:00")
        c.controls("Termen schimbat. Alege un memento nou sau „Fără memento”.")
        require(any("Termenul depășește data evenimentului." in n.get("text", "")
                    for n in c.rotation.snapshot()), "Avertizarea privind data evenimentului lipsește.")
        c.click("Memento · Păstrează setarea")
        c.click(DAY)
        c.controls("Memento · " + DAY)
        check_preview(last, SHARE)

    c.step("M201 · anularea reprogramării nu modifică versiunea")
    move()
    c.capture("M201-cancel", 1056)
    c.back()
    c.screen("Sarcină")
    verify(first, version + 1)
    c.step("M201 · mutare confirmată fără distribuire")
    move()
    require(c.controls(SHARE).get("checked") == "false", "Distribuirea nu trebuie activată implicit.")
    c.capture("M201", 1056)
    c.click("Mută sarcina")
    c.screen("Sarcină")
    verify(last, version + 2)

    c.step("repornire și recitire din căutare, sarcini și calendar")
    w.restore()
    w.enter_more()
    c.click("Caută în eveniment")
    w.wait_page("Căutare", "Caută")
    c.fill("Caută în eveniment", TASK)
    c.click("Caută")
    c.screen("SARCINI")
    result, = [n for n in c.rotation.snapshot()
               if n.get("class") == "android.widget.TextView" and n.get("text") == TASK]
    c.rotation.tap(result)
    nodes = c.screen("Sarcină")
    require(any(n.get("text", "").startswith(f"{last.day} ") and n.get("text", "").endswith(" · 10:00")
                for n in nodes) and any(n.get("text") == person["name"] for n in nodes),
            "Termenul sau responsabilul afișat după repornire diferă.")
    c.capture("reopened", 1056)
    verify(last, version + 2)
    w.assert_empty(owner, base)
    c.back()
    c.screen("SARCINI")
    c.back()
    w.more()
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
        runner.run(exercise, 1056)
        print("PASS M199–M201 atribuire, memento, anulare, mutare și repornire.")
    except (Exception, SystemExit) as exc:
        frames = [f.lineno for f in traceback.extract_tb(exc.__traceback__)]
        c.note("failure", error=type(exc).__name__, lines=frames)
        print("FAIL reprogramare", c.stage, type(exc).__name__, frames)
        sys.exit(1)
    finally:
        (c.target / "audit.json").write_text(json.dumps(c.diagnostics, ensure_ascii=False, indent=2))
