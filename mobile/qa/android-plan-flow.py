#!/usr/bin/env python3
"""Android task with explicit local due time, calendar and search on the same QA event."""
from importlib.util import module_from_spec, spec_from_file_location
from pathlib import Path
from datetime import datetime
from zoneinfo import ZoneInfo
from time import sleep
import json
import signal
import sys
import traceback

sys.dont_write_bytecode = True
spec = spec_from_file_location("private_runner", Path(__file__).with_name("android-budget-flow.py"))
runner = module_from_spec(spec)
spec.loader.exec_module(runner)
c, w, qa, require = runner.c, runner.w, runner.qa, runner.require
TASK = "PregatireSala"


def exercise(owner):
    c.sign_in()
    base, grants = w.prepare(owner)
    require({"task.write", "task.read", "calendar.read", "planning.read"} <= grants, "Rol greșit.")
    zone = ZoneInfo(qa.api._request(owner, base + "/bootstrap")["workspace"]["timezone"])
    w.restore()
    c.step("sarcină cu termen în fusul evenimentului")
    c.click("Adaugă o sarcină")
    c.screen("Sarcină nouă")
    c.fill("Titlu", TASK)
    today = datetime.now(zone).date()
    c.click("Termen · Fără dată")
    c.dialog_button("OK")
    c.dialog_button("OK")
    c.step("revenire din fundal cu titlu și termen, fără trimitere")
    c.local.shell("input", "keyevent", "KEYCODE_HOME")
    sleep(2)
    require(not any(t["title"] == TASK for t in qa.api._request(owner, base + "/tasks")["items"]),
            "Sarcina a fost salvată înainte de confirmare.")
    c.local.shell("am", "start", "-W", "-a", "android.intent.action.MAIN",
                  "-c", "android.intent.category.LAUNCHER", "-f", "0x10200000",
                  "-n", c.local.PKG + "/ro.sarbato.mobile.LaunchActivity")
    c.screen("Sarcină nouă")
    require(c.controls("Titlu", editor=True).get("text") == TASK, "Titlul nu a fost reluat.")
    c.capture("restored-form")
    c.click("Creează sarcina")
    c.screen("Sarcină")
    c.screen(TASK)
    c.capture("dated")
    tasks = qa.api._request(owner, base + "/tasks")["items"]
    item, = (row for row in tasks if row["title"] == TASK)
    due = datetime.fromisoformat(item["dueAt"].replace("Z", "+00:00")).astimezone(zone)
    require(due.date() == today and (due.hour, due.minute) == (10,0), "Data sau ora diferă.")
    c.step("M052 · deschidere din calendar")
    c.back()
    w.home()
    c.click("Calendar")
    w.wait_page("Calendar", "Azi")
    c.controls("Termen: " + TASK)
    c.capture("M052")
    c.click("Termen: " + TASK)
    c.screen("Sarcină")
    c.screen(TASK)
    c.click("Marchează ca finalizată")
    c.controls("Redeschide sarcina")
    c.capture("M053")
    c.back()
    w.wait_page("Calendar", "Azi")
    c.back()
    w.wait_page("Plan", c.TITLE)
    c.capture("M050")
    c.click("Sarcini")
    c.screen("Finalizate", "Button")
    c.click("Finalizate")
    c.screen(TASK)
    c.capture("M051")
    c.step("M055 · recitire din căutare după repornire")
    w.restore()
    w.enter_more()
    c.click("Caută în eveniment")
    w.wait_page("Căutare", "Caută")
    c.fill("Caută în eveniment", TASK)
    c.click("Caută")
    c.screen("SARCINI")
    c.controls(TASK)
    c.capture("M055")
    # The query editor and the result both contain TASK. Only tap the result.
    result, = [node for node in c.local.snapshot() if node.get("package") == c.local.PKG
               and node.get("class") == "android.widget.TextView" and node.get("text") == TASK]
    c.rotation.tap(result)
    c.screen("Sarcină")
    c.controls("Redeschide sarcina")
    c.back()
    c.screen("SARCINI")
    c.back()
    w.more()
    saved = qa.api._request(owner, base + "/tasks/" + item["id"])
    require(saved["status"] == "completed" and saved["dueAt"] == item["dueAt"]
            and saved["version"] > item["version"], "Stare finală diferită.")
    w.assert_empty(owner, base)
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
        print("PASS sarcină cu termen, calendar, finalizare, căutare și recitire.")
    except (Exception, SystemExit) as exc:
        frames = [f.lineno for f in traceback.extract_tb(exc.__traceback__)]
        c.note("failure", error=type(exc).__name__, lines=frames)
        print("FAIL plan", c.stage, type(exc).__name__, frames)
        sys.exit(1)
    finally:
        (c.target / "audit.json").write_text(json.dumps(c.diagnostics, ensure_ascii=False, indent=2))
