#!/usr/bin/env python3
"""Check an actual generated dependency without removing the link or sending invitations."""
from importlib.util import module_from_spec, spec_from_file_location
import json
from pathlib import Path
import signal
import sys
import traceback
from uuid import UUID

sys.dont_write_bytecode = True
spec = spec_from_file_location("phases", Path(__file__).with_name("android-plan-phases.py"))
phases = module_from_spec(spec)
spec.loader.exec_module(phases)
runner, c, w, qa, require = phases.runner, phases.c, phases.w, phases.qa, phases.require
PHASE = "Detalii și confirmări"
PREREQUISITE = "Pregătește invitațiile"
DEPENDENT = "Stabilește calendarul RSVP"


def task_list(phase, completed):
    w.restore()
    c.click("Etapele planului")
    c.inspect_controls((PHASE,), w.wait_page("Plan", c.TITLE, "Etape", "Sarcini"))
    c.click(PHASE)
    action = f"Sarcini · {completed} din {phase['taskTotal']} finalizate"
    w.wait_page(PHASE, c.TITLE, action)
    c.click(action)
    nodes = w.wait_page("Sarcini", PHASE, "De făcut", "Finalizate", "Arhivate")
    if completed:
        c.click("Finalizate")
        nodes = w.wait_page("Sarcini", PHASE, "Sarcini finalizate", PREREQUISITE, DEPENDENT)
    c.inspect_controls((PREREQUISITE, DEPENDENT), nodes)


def detail(title, completed=False):
    state = "Finalizată" if completed else "De făcut"
    return w.wait_page("Sarcină", title, state + " · Prioritate mare")


def blocked():
    c.click(phases.FINISH)
    nodes = w.wait_page("Finalizare blocată", DEPENDENT, "Rezolvă mai întâi dependențele de mai jos.",
                        PREREQUISITE, "De făcut", "Editează dependențele")
    require(not any(n.get("text") in (phases.FINISH, phases.REOPEN) for n in nodes),
            "Ecranul blocat permite totuși finalizarea.")


def exercise(owner):
    c.step("M053 · dependență între două sarcini din același plan privat")
    c.sign_in()
    base = phases.generation.prepare(owner)
    plan = phases.generate(owner, base)
    _, original = phases.audit(owner, base, plan)
    phase, = [p for p in qa.api._request(owner, base + "/timeline")["phases"] if p["title"] == PHASE]

    def task_id(category, title, count):
        task, = [t for t in original.values() if t["category"] == category and t["phaseId"] == phase["id"]]
        require(task["title"] == title and task["priority"] == "high" and task["status"] == "not_started"
                and task["dependencyCount"] == count and task["subtaskTotal"] == 0,
                "Sarcina generată nu corespunde relației testate.")
        return str(UUID(task["id"]))

    first = task_id("invitations", PREREQUISITE, 0)
    second = task_id("rsvp", DEPENDENT, 1)
    original_links = {first: [], second: [first]}

    def audit(completed):
        saved = phases.tasks(owner, base)
        require(saved.keys() == original.keys(), "Sarcini create sau eliminate în timpul verificării.")
        for key, row in saved.items():
            previous = original[key]
            if key in completed:
                require(row["status"] == "completed" and row["completedAt"]
                        and row["version"] == previous["version"] + 1
                        and row == dict(previous, **{k: row[k] for k in ("status", "completedAt", "updatedAt", "version")}),
                        "Finalizarea nu a modificat exclusiv starea sarcinii alese.")
            else:
                require(previous == row, "Altă sarcină a fost modificată.")
        for key, links in original_links.items():
            item = qa.api._request(owner, base + "/tasks/" + key)
            require(item["id"] == key and item["phaseId"] == phase["id"] and item["dependencies"] == links
                    and item["status"] == saved[key]["status"] and item["version"] == saved[key]["version"],
                    "Dependență pierdută sau stare diferită în detaliu.")
        timeline = qa.api._request(owner, base + "/timeline")["phases"]
        current, = [p for p in timeline if p["id"] == phase["id"]]
        require(current["taskCompleted"] == len(completed) == sum(p["taskCompleted"] for p in timeline)
                and current["taskTotal"] == phase["taskTotal"] and current["milestones"] == phase["milestones"],
                "Progresul etapei nu corespunde sarcinilor închise.")
        c.note("dependency-check", completed=len(completed), links=1)
        return saved

    audit(set())
    task_list(phase, 0)
    c.click(DEPENDENT)
    detail(DEPENDENT)
    c.step("M053 · refuzul finalizării și revenire fără modificări")
    blocked()
    c.capture("M053-blocked", phases.HEIGHT)
    c.back()
    detail(DEPENDENT)
    audit(set())
    blocked()
    c.step("M053 · rezolvare din cardul dependenței")
    c.click(PREREQUISITE)
    detail(PREREQUISITE)
    c.click(phases.FINISH)
    detail(PREREQUISITE, True)
    audit({first})
    # Returning from the prerequisite reloads the dependent, without retrying its completion.
    c.back()
    detail(DEPENDENT)
    c.capture("M053-unblocked", phases.HEIGHT)
    audit({first})
    c.click(phases.FINISH)
    detail(DEPENDENT, True)
    c.capture("M053-completed", phases.HEIGHT)
    saved = audit({first, second})
    c.step("M051 · ambele finalizări și legătura după repornire")
    task_list(phase, 2)
    c.capture("M051-restored", phases.HEIGHT)
    c.click(DEPENDENT)
    detail(DEPENDENT, True)
    c.click("Dependențe · 1")
    w.wait_page("Dependențe", DEPENDENT, PREREQUISITE + " · Finalizată")
    c.capture("M053-dependency", phases.HEIGHT)
    require(audit({first, second}) == saved, "Sarcini modificate la recitire.")
    w.assert_empty(owner, base)
    c.back()
    detail(DEPENDENT, True)
    c.back()
    w.wait_page("Sarcini", PHASE, "Sarcini finalizate", DEPENDENT)
    c.back()
    w.wait_page(PHASE, c.TITLE)
    c.back()
    w.wait_page("Plan", c.TITLE, "Etape")
    c.back()
    w.home()
    w.enter_more()
    c.click("Setări și cont")
    c.click("Deconectare")
    runner.login.welcome()
    runner.login.qa.no_saved_session()


if __name__ == "__main__":
    if len(sys.argv) != 2:
        raise SystemExit("android-plan-blockers.py OUTPUT")
    c.target = Path(sys.argv[1])
    c.target.mkdir(parents=True, exist_ok=False)
    signal.signal(signal.SIGTERM, lambda *_: sys.exit(143))
    try:
        runner.run(exercise, phases.HEIGHT)
        print("PASS M051, M053 · blocare, finalizări în ordine și dependență păstrată")
    except (Exception, SystemExit) as exc:
        frames = [f.lineno for f in traceback.extract_tb(exc.__traceback__)]
        c.note("failure", error=type(exc).__name__, lines=frames)
        print("FAIL plan-blockers", c.stage, type(exc).__name__, frames)
        sys.exit(1)
    finally:
        (c.target / "audit.json").write_text(json.dumps(c.diagnostics, ensure_ascii=False, indent=2))
