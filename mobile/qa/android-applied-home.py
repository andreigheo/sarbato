"""M017 · read-only Android views of the first recommended location task."""
from importlib.util import module_from_spec, spec_from_file_location
from pathlib import Path
import json
import signal
import sys
import traceback
from android_profiles import _layout as ui, profile
from android_event_identity_profiles import BASE
from android_home_layout import walk

spec = spec_from_file_location("phases", Path(__file__).with_name("android-plan-phases.py"))
phases = module_from_spec(spec)
spec.loader.exec_module(phases)
generation, runner, c, w, qa, require = phases.generation, phases.runner, phases.c, phases.w, phases.qa, phases.require
LINK = "Vezi locații"


def prepare_partner(owner, partner, invite):
    c.step("M017 · planul coorganizatorului")
    c.sign_in()
    base = generation.prepare(owner, invite)
    phases.generate(partner, base, role="couple_partner")
    tasks = generation.complete_initial_budget(owner, base, qa.api._request(owner, base + "/tasks")["items"])
    action = qa.api._request(partner, base + "/dashboard")["nextBestAction"]
    task, = [t for t in tasks if t["id"] == action["taskId"]]
    require(task["category"] == "venue" and task["title"] == action["title"], "Recomandare diferită.")
    w.restore()
    c.inspect_controls((LINK, task["title"], f"1 din {len(tasks)} sarcini finalizate"))
    return base, task["title"]


def exercise(owner):
    c.step("M017 · eveniment cu buget finalizat")
    c.sign_in()
    require(not generation.SUMMARY, "Această probă cere o configurare încheiată.")
    base = generation.prepare(owner)
    phases.generate(owner, base)
    tasks = generation.complete_initial_budget(owner, base, qa.api._request(owner, base + "/tasks")["items"])
    action = qa.api._request(owner, base + "/dashboard")["nextBestAction"]
    task, = [t for t in tasks if t["id"] == action["taskId"]]
    require(task["category"] == "venue" and task["title"] == action["title"], "Recomandare diferită.")
    w.restore()
    c.controls(LINK)
    name = sys.argv[2].removeprefix("applied-home-")
    c.step("M017 · " + name)
    require(ui.display() == BASE, "Profil inițial diferit.")
    if name in ("offline", "expiry"):
        c.capture("M017")
        if name == "offline":
            from android_proposal_offline import resume_offline
            resume_offline(c, runner.rotation, "M017")
        else:
            from android_proposal_expiry import reauthenticate
            reauthenticate(c, qa, owner, task["title"])
        w.home()
        c.inspect_controls((LINK, task["title"], f"1 din {len(tasks)} sarcini finalizate"))
        c.capture("M017-restored")
        require(qa.api._request(owner, base + "/dashboard")["nextBestAction"]["taskId"] == task["id"],
                "Sarcină diferită după revenire.")
    elif name == "reader":
        import android_home_reader
        android_home_reader.check(c)
    elif name == "links":
        c.capture("M017")
        generation.venue_shortcut(owner, base, tasks, task)
        c.step("M017 · sarcina după revenire din catalog")
        c.click(task["title"])
        c.screen("Sarcină")
        c.controls(task["title"])
        c.capture("M017-task")
        c.back()
        w.home()
        c.capture("M017-return")
        dashboard = qa.api._request(owner, base + "/dashboard")
        plan = dashboard["planning"]
        require(dashboard["nextBestAction"]["taskId"] == task["id"] and plan["completedTasks"] == 1
                and plan["totalTasks"] == len(tasks), "Recomandare sau progres schimbat.")
        late, due = plan["overdueTasks"], plan["dueThisWeek"]
        c.inspect_controls((LINK, task["title"], f"1 din {len(tasks)} sarcini finalizate",
                            "Următoarele 7 zile · o sarcină" if due == 1 else f"Următoarele 7 zile · {due} sarcini"))
        if late:
            c.controls("O sarcină cu termen depășit" if late == 1 else f"{late} sarcini cu termen depășit")
        c.note("return", completed=1, late=late, due=due, total=len(tasks))
    else:
        with profile(name):
            c.screen(c.TITLE)
            walk(c, name, "M017", (task["title"], LINK), "Plan aplicat")
    require(ui.display() == BASE, "Profil nerestaurat.")
    require(qa.api._request(owner, base + "/tasks")["items"] == tasks, "Sarcini schimbate.")
    c.failure_logout()
    c.login.qa.no_saved_session()
    c.note("verified", unchanged=True, logout=True)


if __name__ == "__main__":
    c.target = Path(sys.argv[1])
    c.target.mkdir(parents=True, exist_ok=False)
    signal.signal(signal.SIGTERM, lambda *_: sys.exit(143))
    try:
        if sys.argv[2] == "applied-home-access":
            import android_proposal_access
            android_proposal_access.run(runner, prepare_partner, applied=True)
        else:
            runner.run(exercise)
        print("PASS M017", sys.argv[2], "fără schimbarea sarcinilor.")
    except (Exception, SystemExit) as exc:
        frames = [(Path(f.filename).name, f.lineno) for f in traceback.extract_tb(exc.__traceback__)]
        c.note("failure", error=type(exc).__name__, lines=frames)
        print("FAIL M017", c.stage, type(exc).__name__, frames)
        sys.exit(1)
    finally:
        (c.target / "audit.json").write_text(json.dumps(c.diagnostics, ensure_ascii=False, indent=2))
