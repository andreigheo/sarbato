#!/usr/bin/env python3
"""M053 · pornire și așteptare din Alte acțiuni, cu recitire după fiecare repornire."""
from importlib.util import module_from_spec, spec_from_file_location
import json
from pathlib import Path
import re
import signal
import sys
import traceback

sys.dont_write_bytecode = True
spec = spec_from_file_location("phases", Path(__file__).with_name("android-plan-phases.py"))
phases = module_from_spec(spec)
spec.loader.exec_module(phases)
runner, c, w, qa, require = phases.runner, phases.c, phases.w, phases.qa, phases.require
TASK = phases.BUDGET
START = "Începe sarcina"
WAIT = "Pune în așteptare"
LABELS = {"not_started": "De făcut", "in_progress": "În lucru", "waiting": "În așteptare"}


def button(nodes, label):
    target, = [n for n in nodes if n.get("class") == "android.widget.Button" and n.get("text") == label]
    x, y, r, b = map(int, re.findall(r"-?\d+", target.get("bounds")))
    require(target.get("enabled") == target.get("clickable") == target.get("focusable") == "true"
            and min(r-x, b-y) >= 60 and 0 <= x < r <= 500 and 0 <= y < b <= phases.HEIGHT - 30,
            "M053 — comandă inaccesibilă, decupată sau sub 48 dp.")
    return target


def detail(status, image):
    nodes = w.wait_page("Sarcină", TASK, c.TITLE, LABELS[status] + " · Prioritate urgentă",
                        phases.FINISH, "Alte acțiuni")
    require(not {START, WAIT, phases.REOPEN, "Ascunde acțiunile"}.intersection(n.get("text") for n in nodes),
            "M053 — starea acțiunilor nu corespunde detaliului restrâns.")
    button(nodes, phases.FINISH)
    more = button(nodes, "Alte acțiuni")
    c.capture(image, phases.HEIGHT)
    return more


def expanded(more, status, image):
    c.rotation.tap(more)
    action, absent = (WAIT, START) if status == "in_progress" else (START, WAIT)
    nodes = w.wait_page("Sarcină", TASK, LABELS[status] + " · Prioritate urgentă",
                        "Ascunde acțiunile", action, "Blochează sarcina")
    require(all(n.get("text") not in (absent, "Alte acțiuni") for n in nodes),
            "M053 — comenzi contradictorii după extindere.")
    target = button(nodes, action)
    close = button(nodes, "Ascunde acțiunile")
    c.capture(image, phases.HEIGHT)
    c.note("task-action", status=status, action=action, bounds=target.get("bounds"))
    return target, close


def restore(phase, status):
    w.restore()
    c.click("Etapele planului")
    nodes = phases.phase_list(phase, "M050-" + status)
    require(sum(n.get("text") == TASK for n in nodes) == 1, "M051 — sarcină absentă sau duplicată.")
    # Check the status in the task's own row. The filter also reads “De făcut”.
    row, = [n for n in nodes if n.get("clickable") == "true"
            and any(v.get("text") == TASK for v in n.iter("node"))
            and any(v.get("text", "").endswith(" · " + LABELS[status]) for v in n.iter("node"))]
    require(row.get("enabled") == "true", "M051 — rândul sarcinii nu poate fi deschis.")
    c.capture("M051-" + status, phases.HEIGHT)
    c.rotation.tap(row)
    return detail(status, "M053" if status == "not_started" else "M053-restored-" + status)


def exercise(owner):
    c.step("M053 · pregătirea planului pe evenimentul privat")
    c.sign_in()
    base = phases.generation.prepare(owner)
    plan = phases.generate(owner, base)
    phase, original = phases.audit(owner, base, plan)
    initial, = [t for t in original.values() if t["phaseId"] == phase["id"] and t["title"] == TASK]
    key = initial["id"]
    require(initial["priority"] == "urgent" and initial["dueAt"] and initial["completedAt"] is None,
            "M053 — sarcina inițială nu este cea așteptată.")
    timeline = qa.api._request(owner, base + "/timeline")["phases"]
    proposals = qa.api._request(owner, base + "/plan-proposals")["items"]

    def audit(status, changes, previous=None):
        rows = phases.tasks(owner, base)
        task = rows[key]
        expected = dict(initial, status=status, version=initial["version"] + changes,
                        updatedAt=task["updatedAt"])
        require(rows == {**original, key: expected} and (previous is None or rows == previous),
                "M053 — versiune, termen, stare sau altă sarcină schimbată neașteptat.")
        stored = qa.api._request(owner, base + "/tasks/" + key)
        require(all(stored[k] == v for k, v in task.items()) and not stored["dependencies"]
                and not stored["subtasks"], "M053 — detaliul diferă de lista sarcinilor.")
        require(qa.api._request(owner, base + "/timeline")["phases"] == timeline
                and qa.api._request(owner, base + "/plan-proposals")["items"] == proposals,
                "M053 — progres, repere sau propunere modificate.")
        c.note("task-readback", status=status, version=task["version"], tasks=len(rows),
               completed=False, restored=previous is not None)
        return rows

    more = restore(phase, "not_started")
    status = "not_started"
    for changes, next_status in enumerate(("in_progress", "waiting"), 1):
        c.step("M053 · " + LABELS[status] + " → " + LABELS[next_status])
        target, _ = expanded(more, status, "M053-actions-" + status)
        c.rotation.tap(target)
        detail(next_status, "M053-" + next_status)
        saved = audit(next_status, changes)
        c.step("M051 și M053 · " + LABELS[next_status] + " după repornire")
        more = restore(phase, next_status)
        audit(next_status, changes, saved)
        status = next_status

    # Waiting tasks offer START again. Close the section without issuing a third transition.
    _, close = expanded(more, status, "M053-actions-waiting")
    c.rotation.tap(close)
    detail(status, "M053-collapsed")
    c.back()
    w.wait_page("Sarcini", phases.FIRST, TASK, "De făcut")
    c.back()
    w.wait_page(phases.FIRST, c.TITLE, f"Sarcini · 0 din {phase['taskTotal']} finalizate")
    c.back()
    w.wait_page("Plan", c.TITLE, "0 din 5 etape finalizate")
    c.back()
    w.home()
    audit("waiting", 2, saved)
    w.assert_empty(owner, base)
    w.enter_more()
    c.click("Setări și cont")
    c.click("Deconectare")
    runner.login.welcome()
    runner.login.qa.no_saved_session()
    c.note("verified", transitions=["START", "WAIT"], restarted=2, final="waiting", logout=True)


if __name__ == "__main__":
    if len(sys.argv) != 2:
        raise SystemExit("android-plan-start.py OUTPUT")
    c.target = Path(sys.argv[1])
    c.target.mkdir(parents=True, exist_ok=False)
    signal.signal(signal.SIGTERM, lambda *_: sys.exit(143))
    try:
        runner.run(exercise, phases.HEIGHT)
        print("PASS M053 · pornire, așteptare și recitire din listă și detaliu după repornire")
    except (Exception, SystemExit) as exc:
        frames = [(Path(f.filename).name, f.lineno) for f in traceback.extract_tb(exc.__traceback__)]
        c.note("failure", error=type(exc).__name__, lines=frames)
        print("FAIL plan-start", c.stage, type(exc).__name__, frames, flush=True)
        sys.exit(1)
    finally:
        (c.target / "audit.json").write_text(json.dumps(c.diagnostics, ensure_ascii=False, indent=2))
