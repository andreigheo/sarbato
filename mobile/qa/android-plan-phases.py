#!/usr/bin/env python3
"""M050/M051/M053 · one deterministic private wedding plan and one UI transition."""
from importlib.util import module_from_spec, spec_from_file_location
import json
import re
from pathlib import Path
import signal
import sys
from time import monotonic, sleep
import traceback
from urllib.parse import quote
from urllib.request import Request
from uuid import UUID, uuid4

sys.dont_write_bytecode = True
spec = spec_from_file_location("generation", Path(__file__).with_name("android-generation-flow.py"))
generation = module_from_spec(spec)
spec.loader.exec_module(generation)
runner, c, w, qa, require = generation.runner, generation.c, generation.w, generation.qa, generation.require
HEIGHT = 1055
FIRST = "Fundația evenimentului"
BUDGET = "Definește bugetul orientativ"
FINISH = "Marchează ca finalizată"
REOPEN = "Redeschide sarcina"
MILESTONE = sys.argv[2:] == ["milestone"]
INVITATION = sys.argv[2:] == ["invitation"]


def generate(owner, base, *, role="couple_owner"):
    event, = qa.api._request(owner, "/workspaces")
    require(base == "/workspaces/" + str(UUID(event["id"])) and event["title"] == c.TITLE
            and event["eventType"] == "wedding" and event["role"] == role
            and event["status"] == "active" and {"planning.read", "planning.generate", "planning.apply",
                "task.read", "task.write", "timeline.read", "calendar.read"} <= set(event["capabilities"]),
            "Eveniment sau acces incorect.")
    draft = qa.api._request(owner, base + "/onboarding")
    require(draft["status"] == "ready" and draft["workspaceId"] == event["id"]
            and not qa.api._request(owner, base + "/plan-proposals")["items"]
            and not qa.api._request(owner, base + "/timeline")["phases"], "Plan sau propunere preexistentă.")

    def post(path, body, version):
        headers = {"Content-Type": "application/json", "X-CSRF-Token": qa.workspace.csrf(owner),
                   "If-Match": str(version), "Idempotency-Key": str(uuid4())}
        request = Request(qa.api._BASE + base + path, method="POST",
                          headers=headers, data=json.dumps(body).encode())
        with owner.open(request, timeout=16) as response:
            require(response.status in (200, 201), "Operațiune neconfirmată.")
            return json.load(response)["data"]

    run = post("/plan-generations", {"mode": "deterministic"}, draft["version"])
    job_id = str(UUID(run["job"]["id"]))
    deadline = monotonic() + 85
    while monotonic() < deadline:
        job = qa.api._request(owner, "/jobs/" + job_id)
        require(job["workspaceId"] == event["id"] and job["id"] == job_id, "Altă generare.")
        if job["status"] == "completed":
            result = job["result"]
            proposal_id = str(UUID((result.get("planGeneration") or {}).get("proposalId") or result["proposalId"]))
            break
        require(job["status"] in ("queued", "running", "retrying"), "Generare eșuată.")
        sleep(.8)
    else:
        raise TimeoutError("Generarea deterministă a depășit timpul alocat.")
    path = "/plan-proposals/" + proposal_id
    proposal = qa.api._request(owner, base + path)
    phases = [p for p in proposal["items"] if p["type"] == "phase" and p["included"]]
    require(proposal["id"] == proposal_id and proposal["status"] == "ready_for_review"
            and proposal["workspaceId"] == event["id"] and proposal["generationRunId"] == run["generationRunId"]
            and proposal["onboardingDraftId"] == draft["id"] and proposal["onboardingVersion"] == draft["version"]
            and proposal["generatorType"] == proposal["provider"] == "deterministic" and not proposal["fallbackUsed"]
            and len(phases) == 5 and phases[0]["title"] == FIRST, "Propunere deterministă neconfirmată.")
    expected = [(p["title"], sorted(t["title"] for t in p["items"] if t["type"] == "task" and t["included"]))
                for p in phases]
    require(BUDGET in expected[0][1] and len(expected[0][1]) > 1, "Prima etapă nu conține sarcina inițială.")
    applied = post(path + "/apply", {"confirmWarnings": bool(proposal["warnings"])}, proposal["version"])
    require(applied["proposalId"] == proposal_id and applied["phaseCount"] == len(expected)
            and applied["taskCount"] == sum(len(rows) for _, rows in expected), "Aplicare incompletă.")
    c.note("applied", generator="deterministic", phases=len(phases), tasks=applied["taskCount"])
    return proposal_id, expected


def tasks(owner, base):
    result, seen = {}, set()
    path = base + "/tasks"
    while True:
        page = qa.api._request(owner, path)
        for task in page["items"]:
            require(task["id"] not in result, "Sarcină duplicată.")
            result[task["id"]] = task
        cursor = page.get("nextCursor")
        if not cursor:
            return result
        require(cursor not in seen, "Paginare circulară.")
        seen.add(cursor)
        path = base + "/tasks?cursor=" + quote(cursor, safe="")


def audit(owner, base, plan, before=None):
    proposal_id, expected = plan
    proposal, = qa.api._request(owner, base + "/plan-proposals")["items"]
    phases = qa.api._request(owner, base + "/timeline")["phases"]
    rows = tasks(owner, base)
    dashboard = qa.api._request(owner, base + "/dashboard")["planning"]
    done = int(before is not None)
    require(proposal["id"] == proposal_id and proposal["status"] == "applied"
            and len(phases) == len(expected) and dashboard["completedTasks"] == done
            and dashboard["totalTasks"] == len(rows) == sum(len(items) for _, items in expected),
            "Număr incorect de sarcini, etape sau finalizări.")
    for i, (phase, (title, titles)) in enumerate(zip(phases, expected)):
        actual = [t for t in rows.values() if t["phaseId"] == phase["id"]]
        count = done if i == 0 else 0
        total = len(titles)
        require(phase["title"] == title and sorted(t["title"] for t in actual) == titles
                and phase["taskTotal"] == total and phase["taskCompleted"] == count
                and phase["progressPercent"] == ((200 * count + total) // (2 * total) if total else 0),
                "Etapă, repartizare sau progres incorect.")
    first = phases[0]
    target, = [t for t in rows.values() if t["phaseId"] == first["id"] and t["title"] == BUDGET]
    require(target["category"] == "budget" and target["parentTaskId"] is None
            and target["dependencyCount"] == target["subtaskTotal"] == 0, "Sarcină nepotrivită.")
    if before is None:
        require(target["status"] == "not_started", "Sarcina inițială a fost deja modificată.")
    else:
        old_phase, old_rows = before
        key = target["id"]
        require(first["id"] == old_phase["id"] and key in old_rows and target["status"] == "completed"
                and target["completedAt"] and target["version"] == old_rows[key]["version"] + 1
                and {k: v for k, v in rows.items() if k != key} == {k: v for k, v in old_rows.items() if k != key},
                "Modificarea nu este izolată la sarcina de buget.")
    w.assert_empty(owner, base)
    c.note("progress", completed=done, phaseTotal=first["taskTotal"], percent=first["progressPercent"])
    return first, rows


def phase_progress(phase, label, finished=0):
    nodes = w.wait_page("Plan", c.TITLE, "Etape", "Sarcini", "Calendar", FIRST, "Continuă etapa",
                        f"{finished} din 5 etape finalizate")
    completed, total = phase["taskCompleted"], phase["taskTotal"]
    progress = f"{completed} din {total} sarcini finalizate · Repere · 0 din 1"
    marker = "Etapă finalizată" if finished else "Etapa curentă"
    for row in reversed(nodes):
        labels = {n.get("text", "") for n in row.iter("node")}
        if FIRST in labels and row.get("clickable") == "true":
            require(any(n.get("content-desc") == marker for n in row.iter("node"))
                    and (finished or any(text.startswith(progress) for text in labels)), "Progres vizibil incorect.")
            break
    else:
        raise AssertionError("Prima etapă nu are un rând accesibil.")
    c.capture(label, HEIGHT)


def phase_list(phase, label):
    phase_progress(phase, label)
    c.click("Continuă etapa")
    action = f"Sarcini · {phase['taskCompleted']} din {phase['taskTotal']} finalizate"
    w.wait_page(FIRST, c.TITLE, action)
    c.click(action)
    return w.wait_page("Sarcini", FIRST, "De făcut", "Finalizate", "Arhivate")


def milestone(owner, base, plan, before):
    c.step("M050 · finalizarea sarcinilor primei etape cu reper încă deschis")
    first, original = before
    item, = first["milestones"]
    require(item["phaseId"] == first["id"] and item["status"] != "completed"
            and item["title"] == "Deciziile de bază sunt confirmate"
            and "timeline.write" in qa.api._request(owner, "/workspaces")[0]["capabilities"],
            "Reper inițial diferit sau acces incomplet.")
    selected = {k: t for k, t in original.items() if t["phaseId"] == first["id"]}
    require(len(selected) == first["taskTotal"] and all(
        t["status"] == "not_started" and t["dependencyCount"] == t["subtaskTotal"] == 0
        for t in selected.values()), "Sarcinile inițiale nu se pot finaliza independent.")
    for key, task in selected.items():
        version = task["version"]
        headers = {"Content-Type": "application/json", "X-CSRF-Token": qa.workspace.csrf(owner),
                   "If-Match": str(version)}
        req = Request(qa.api._BASE + base + "/tasks/" + str(UUID(key)) + "/transitions", method="POST",
                      headers=headers, data=json.dumps(dict(transition="COMPLETE", version=version)).encode())
        with owner.open(req, timeout=16) as response:
            row = json.load(response)["data"]
            require(row["id"] == key and row["version"] == version + 1 and row["status"] == "completed",
                    "Tranziție incorectă la închiderea etapei.")
    done = tasks(owner, base)
    require(done.keys() == original.keys() and all(
        t["status"] == "completed" and t["version"] == selected[k]["version"] + 1
        if k in selected else t == original[k] for k, t in done.items()), "Sarcini modificate în altă etapă.")
    phases = qa.api._request(owner, base + "/timeline")["phases"]
    current = phases[0]
    require(current["id"] == first["id"] and current["taskCompleted"] == current["taskTotal"] == len(selected)
            and current["progressPercent"] == 100 and current["milestones"] == [item],
            "Reper modificat înainte de bifare.")
    w.restore()
    c.click("Etapele planului")
    phase_progress(current, "M050-open")
    c.click("Continuă etapa")
    w.wait_page(FIRST, c.TITLE, "Repere", item["title"])
    c.click(item["title"])
    w.wait_page("Editează reperul", c.TITLE)
    check = c.controls("Finalizat")
    require(check.get("class") == "android.widget.CheckBox" and check.get("checked") == "false",
            "Reper bifat înainte de confirmare.")
    c.rotation.tap(check)
    require(c.controls("Finalizat").get("checked") == "true", "Bifa nu s-a activat.")
    c.capture("milestone", HEIGHT)
    c.click("Salvează reperul")
    w.wait_page(FIRST, c.TITLE, item["title"], prefix="Finalizat · ")
    c.back()
    phase_progress(current, "M050-done", 1)
    c.step("M050 · următoarea etapă și progres după repornire")
    w.restore()
    c.click("Etapele planului")
    phase_progress(current, "M050-restored", 1)
    c.click("Continuă etapa")
    w.wait_page(phases[1]["title"], c.TITLE)
    c.back()
    w.wait_page("Plan", c.TITLE, "1 din 5 etape finalizate")
    fresh = qa.api._request(owner, base + "/timeline")["phases"]
    proposal, = qa.api._request(owner, base + "/plan-proposals")["items"]
    require(proposal["id"] == plan[0] and proposal["status"] == "applied" and tasks(owner, base) == done
            and fresh[1:] == phases[1:] and fresh[0]["id"] == first["id"]
            and fresh[0]["taskCompleted"] == len(selected)
            and fresh[0]["milestones"] == [dict(item, status="completed", version=item["version"] + 1)],
            "Reperul nu a persistat sau s-au modificat alte date.")
    w.assert_empty(owner, base)
    c.note("milestone", completedTasks=len(selected), completedPhases=1, totalPhases=len(fresh))


def task_commands(nodes, owner, base, before):
    pairs = (("Adaugă subpas", "Dependențe · 0"), ("Începe sarcina", "Blochează sarcina"),
             ("Editează sarcina", "Arhivează"))
    secondary = {name for pair in pairs for name in pair} | {"Șterge sarcina"}

    def expand():
        c.click("Alte acțiuni")
        return w.wait_page("Sarcină", BUDGET, "Ascunde acțiunile", "Adaugă subpas")

    def collapsed(rows):
        require(not secondary.intersection(n.get("text") for n in rows)
                and c.visible_control(rows, "Alte acțiuni") is not None
                and c.visible_control(rows, FINISH) is not None, "Acțiuni neașteptate în detaliul restrâns.")

    collapsed(nodes)
    nodes = expand()
    c.capture("M053-actions", HEIGHT)
    bounds = []
    for pair in pairs:
        rects = []
        for label in pair:
            button, = [n for n in nodes if n.get("class") == "android.widget.Button"
                       and n.get("text") == label and n.get("clickable") == n.get("enabled") == "true"]
            l, t, r, b = map(int, re.findall(r"-?\d+", button.get("bounds")))
            require(min(r-l, b-t) >= 60 and 0 <= l < r <= 500 and 0 <= t < b <= HEIGHT - 30,
                    "Comandă secundară decupată sau prea mică.")
            rects.append((l, t, r, b))
        left, right = rects
        require(left[2] < right[0] and left[1::2] == right[1::2] and
                (not bounds or bounds[-1][3] < left[1]), "Comenzi nealiniate sau suprapuse.")
        bounds.extend(rects)
    c.note("task-pairs", bounds=bounds)
    for label, page, marker in (("Adaugă subpas", "Subpas nou", "Titlu"),
                                 ("Dependențe · 0", "Dependențe", BUDGET),
                                 ("Blochează sarcina", "Blochează sarcina", "Motiv"),
                                 ("Editează sarcina", "Editează sarcina", "Titlu")):
        c.click(label)
        w.wait_page(page, marker)
        c.back()
        collapsed(w.wait_page("Sarcină", BUDGET, FINISH))
        expand()
    for label, prompt in (("Arhivează", "Arhivezi sarcina?"), ("Șterge sarcina", "Ștergi sarcina?")):
        c.click(label)
        c.screen(prompt)
        c.dialog_button("Anulează")
        c.screen("Sarcină")
    c.click("Ascunde acțiunile")
    collapsed(w.wait_page("Sarcină", BUDGET, FINISH, "Alte acțiuni"))
    require(tasks(owner, base) == before[1], "Sarcini modificate fără confirmare.")
    c.note("task-cancelled", unchanged=True)


def task_flow(owner, base, plan, before):
    w.restore()
    c.click("Etapele planului")
    nodes = phase_list(before[0], "M050")
    c.step("M051 · sarcinile primei etape")
    require(c.visible_control(nodes, BUDGET) is not None, "Sarcina de buget lipsește din lista inițială.")
    c.capture("M051", HEIGHT)
    c.click(BUDGET)
    c.step("M053 · detaliu și finalizare")
    nodes = w.wait_page("Sarcină", BUDGET, "Termen", "Responsabil", "De făcut · Prioritate urgentă")
    c.capture("M053", HEIGHT)
    finish = c.visible_control(nodes, FINISH)
    require(finish is not None, "Butonul de finalizare lipsește din prima vedere.")
    left, top, right, bottom = map(int, re.findall(r"-?\d+", finish.get("bounds")))
    # M053 at 200 dpi uses a 48 dp target. Check the real viewport as well as the
    # target bounds so a control cut off by fixed navigation cannot pass.
    scroll, = [n for n in nodes if n.get("class") == "android.widget.ScrollView" and finish in n.iter()]
    x0, y0, x1, y1 = map(int, re.findall(r"-?\d+", scroll.get("bounds")))
    require(min(right - left, bottom - top) >= round(48 * 200 / 160)
            and 0 <= x0 <= left < right <= x1 <= 500 and 0 <= y0 < top < bottom < y1 <= HEIGHT - 30
            and top >= 900,
            "Butonul de finalizare este decupat.")
    c.note("finish-visible", bounds=[left, top, right, bottom])
    c.inspect_controls((FINISH,), nodes)
    task_commands(nodes, owner, base, before)
    c.click(FINISH)
    nodes = w.wait_page("Sarcină", BUDGET, "Finalizată · Prioritate urgentă")
    c.inspect_controls((REOPEN,), nodes)
    c.capture("M053-completed", HEIGHT)
    after = audit(owner, base, plan, before)
    c.back()
    w.wait_page("Sarcini", FIRST, "De făcut", "Finalizate", "Arhivate")
    c.back()
    w.wait_page(FIRST, c.TITLE, f"Sarcini · 1 din {after[0]['taskTotal']} finalizate")
    c.back()
    w.wait_page("Plan", c.TITLE, FIRST, "Continuă etapa")
    c.step("M050 · progres recitit după repornire")
    w.restore()
    c.click("Etapele planului")
    phase_list(after[0], "M050-restored")
    c.click("Finalizate")
    w.wait_page("Sarcini", FIRST, "Sarcini finalizate", BUDGET)
    c.capture("M051-restored", HEIGHT)
    require(audit(owner, base, plan, before) == after, "Progres modificat după repornire.")
    c.back()
    w.wait_page(FIRST, c.TITLE)
    c.back()
    w.wait_page("Plan", c.TITLE, FIRST)


def exercise(owner):
    c.step("M050 · generare deterministă și aplicare în același eveniment privat")
    c.sign_in()
    base = generation.prepare(owner)
    plan = generate(owner, base)
    before = audit(owner, base, plan)
    if INVITATION:
        import android_plan_invitation
        android_plan_invitation.exercise(sys.modules[__name__], owner, base, plan, before)
    else:
        (milestone if MILESTONE else task_flow)(owner, base, plan, before)
    c.back()
    w.home()
    w.enter_more()
    c.click("Setări și cont")
    c.click("Deconectare")
    runner.login.welcome()
    runner.login.qa.no_saved_session()


if __name__ == "__main__":
    if len(sys.argv) != 2 and not (MILESTONE or INVITATION):
        raise SystemExit("android-plan-phases.py OUTPUT [milestone|invitation]")
    c.target = Path(sys.argv[1])
    c.target.mkdir(parents=True, exist_ok=False)
    signal.signal(signal.SIGTERM, lambda *_: sys.exit(143))
    try:
        runner.run(exercise, HEIGHT)
        print("PASS M050 · 2 din 5 etape, schiță privată, editor și revenire" if INVITATION else
              "PASS M050 · reper și progres după repornire" if MILESTONE else
              "PASS M050–M051, M053 · plan determinist, finalizare și progres recitit")
    except (Exception, SystemExit) as exc:
        frames = [f.lineno for f in traceback.extract_tb(exc.__traceback__)]
        c.note("failure", error=type(exc).__name__, lines=frames)
        print("FAIL plan-phases", c.stage, type(exc).__name__, frames)
        sys.exit(1)
    finally:
        (c.target / "audit.json").write_text(json.dumps(c.diagnostics, ensure_ascii=False, indent=2))
