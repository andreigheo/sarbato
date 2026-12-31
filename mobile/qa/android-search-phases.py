#!/usr/bin/env python3
"""M055 · open the selected phase and milestone, cancel editing and return to the same search."""
from importlib.util import module_from_spec, spec_from_file_location
import json
from pathlib import Path
import re
import signal
import sys
import traceback
from uuid import UUID

sys.dont_write_bytecode = True
spec = spec_from_file_location("phases", Path(__file__).with_name("android-plan-phases.py"))
phases = module_from_spec(spec)
spec.loader.exec_module(phases)
runner, c, w, qa, require = phases.runner, phases.c, phases.w, phases.qa, phases.require
HEIGHT = phases.HEIGHT
FIELD, QUERY, GROUP = "Caută în eveniment", "Detalii", "PLAN ȘI CALENDAR"
PHASE = "Detalii și confirmări"
MILESTONE = "Detaliile invitaților sunt pregătite"


def snapshot(owner, base):
    def get(path):
        return qa.api._request(owner, base + path)

    boot = get("/bootstrap")
    require(base == "/workspaces/" + boot["workspace"]["id"] and boot["workspace"]["title"] == c.TITLE
            and boot["workspace"]["status"] == "active" and boot["membership"]["roleTemplate"] == "couple_owner"
            and {"planning.read", "timeline.read", "timeline.write", "task.read"} <= set(boot["membership"]["capabilities"]),
            "Eveniment sau acces incorect.")
    timeline = get("/timeline")
    phase, = [p for p in timeline["phases"] if p["title"] == PHASE]
    milestone, = [m for m in phase["milestones"] if m["title"] == MILESTONE]
    require(milestone["phaseId"] == phase["id"] and milestone["description"] and milestone["targetAt"]
            and milestone["status"] == "upcoming" and phase["taskTotal"] > 0,
            "Legătura dintre etapă, reper și sarcini este incorectă.")
    expected = {}
    for kind, row in (("phase", phase), ("milestone", milestone)):
        key = str(UUID(row["id"]))
        expected[kind] = (key, row["title"], f"/timeline?{kind}={key}")
    found = get("/search?q=" + QUERY)["items"]
    require(len(found) == 2 and {r["type"]: (r["id"], r["title"], r["href"]) for r in found} == expected,
            "Rezultatele căutării diferă de etapă și de reper.")
    return phase, milestone, timeline


def action(nodes, title):
    row, = [n for n in nodes if n.get("clickable") == "true"
            and any(child.get("text") == title for child in n.iter("node"))]
    x, y, right, bottom = map(int, re.findall(r"-?\d+", row.get("bounds")))
    require(row.get("enabled") == row.get("focusable") == "true" and min(right - x, bottom - y) >= 60
            and 0 <= x < right <= 500 and 0 <= y < bottom <= HEIGHT,
            "Acțiune inaccesibilă sau în afara ecranului.")
    return row


def results():
    nodes = w.wait_page("Căutare", GROUP, PHASE, MILESTONE)
    field, = c.rotation.fields(nodes)
    texts = [n.get("text") for n in nodes]
    require(field.get("text") == QUERY and texts.count(GROUP) == 1
            and all(texts.count(title) == 1 and texts.index(title) > texts.index(GROUP)
                    for title in (PHASE, MILESTONE)), "Termen, grup sau rezultate pierdute.")
    rows = {}
    for title, labels in ((PHASE, {"Fază", "Etapă"}), (MILESTONE, {"Reper"})):
        row = action(nodes, title)
        values = [child.get("text") for child in row.iter("node") if child.get("text")]
        require(len(values) == 2 and values[0] == title and values[1] in labels,
                "Tipul rezultatului nu corespunde resursei.")
        rows[title] = row
    return rows


def milestone_card(milestone):
    nodes = w.wait_page("Reper", MILESTONE)
    require(not c.rotation.fields(nodes), "Editorul a rămas deschis.")
    card = action(nodes, MILESTONE)
    detail, = [n.get("text") for n in card.iter("node") if n.get("text") and n.get("text") != MILESTONE]
    require(detail.startswith("Urmează · ") and detail.endswith(milestone["description"]),
            "Starea sau descrierea reperului este incorectă.")
    return card


def exercise(owner):
    c.step("M055 · aplicarea unui plan sintetic cu etape și repere")
    c.sign_in()
    base = phases.generation.prepare(owner)
    plan = phases.generate(owner, base)
    before = phases.audit(owner, base, plan)
    phase, milestone, timeline = snapshot(owner, base)
    w.restore()
    w.enter_more()
    c.click(FIELD)
    w.wait_page("Căutare", "Caută")
    c.fill(FIELD, QUERY)
    c.click("Caută")
    rows = results()
    c.capture("M055", HEIGHT)

    c.step("M055 · etapa selectată și revenirea la rezultate")
    c.rotation.tap(rows[PHASE])
    tasks = f"Sarcini · {phase['taskCompleted']} din {phase['taskTotal']} finalizate"
    nodes = w.wait_page(PHASE, c.TITLE, tasks, "Repere", MILESTONE)
    action(nodes, tasks)
    c.capture("phase", HEIGHT)
    c.back()
    rows = results()
    c.note("phase-return", taskCount=phase["taskTotal"], queryPreserved=True)

    c.step("M055 · reperul selectat și deschiderea editorului")
    c.rotation.tap(rows[MILESTONE])
    card = milestone_card(milestone)
    c.capture("milestone", HEIGHT)
    c.rotation.tap(card)
    nodes = w.wait_page("Editează reperul", c.TITLE, "Titlu", "Notițe")
    title, notes = c.rotation.fields(nodes)
    require(title.get("text") == MILESTONE and notes.get("text") == milestone["description"],
            "Editorul a încărcat un alt reper.")
    check = c.controls("Finalizat")
    require(check.get("class") == "android.widget.CheckBox" and check.get("checked") == "false",
            "Reper deja bifat la intrarea în editor.")
    c.rotation.tap(check)
    require(c.controls("Finalizat").get("checked") == "true", "Bifa locală nu s-a activat.")
    c.capture("milestone-editor", HEIGHT)

    c.step("M055 · abandon fără salvare, revenire la reper și apoi la căutare")
    c.back()
    milestone_card(milestone)
    c.capture("milestone-restored", HEIGHT)
    c.back()
    results()
    c.capture("M055-restored", HEIGHT)
    c.back()
    w.more()
    require(snapshot(owner, base) == (phase, milestone, timeline) and phases.audit(owner, base, plan) == before,
            "Abandonul a modificat etapele, reperele sau sarcinile.")
    c.note("milestone-return", cancelled=True, detailRestored=True, queryPreserved=True,
           unchanged=True, version=milestone["version"])
    c.click("Setări și cont")
    c.click("Deconectare")
    runner.login.welcome()
    runner.login.qa.no_saved_session()


if __name__ == "__main__":
    if len(sys.argv) != 2:
        raise SystemExit("android-search-phases.py OUTPUT")
    c.target = Path(sys.argv[1])
    c.target.mkdir(parents=True, exist_ok=False)
    signal.signal(signal.SIGTERM, lambda *_: sys.exit(143))
    try:
        runner.run(exercise, HEIGHT)
        print("PASS M055 · etapă, reper, abandonul editării și revenirea la căutare")
    except (Exception, SystemExit) as exc:
        frames = [f.lineno for f in traceback.extract_tb(exc.__traceback__)]
        c.note("failure", error=type(exc).__name__, lines=frames)
        print("FAIL search-phases", c.stage, type(exc).__name__, frames)
        sys.exit(1)
    finally:
        (c.target / "audit.json").write_text(json.dumps(c.diagnostics, ensure_ascii=False, indent=2))
