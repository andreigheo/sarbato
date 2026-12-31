#!/usr/bin/env python3
"""A real title-only edit while Android is awaiting confirmation invalidates its date review."""
from importlib.util import module_from_spec, spec_from_file_location
import json
from pathlib import Path
import signal
import sys
import traceback
from urllib.request import Request
from uuid import UUID

sys.dont_write_bytecode = True
spec = spec_from_file_location("recalculation", Path(__file__).with_name("android-plan-recalculation.py"))
review = module_from_spec(spec)
spec.loader.exec_module(review)
phases, runner, c, w, qa, require = review.phases, review.runner, review.c, review.w, review.qa, review.require
RENAMED = "Verificare actualizată"
CONFLICT = "Datele s-au schimbat. Verifică noua propunere înainte de aplicare."
RELOAD = "Reîncarcă propunerea"


def rename(owner, base, before, key):
    old = before[1][key]
    path = base + "/tasks/" + str(UUID(key))
    detail = qa.api._request(owner, path)
    require(detail["id"] == old["id"] == key and detail["version"] == old["version"]
            and detail["title"] == old["title"] and old["status"] == "not_started"
            and not any(task["title"] == RENAMED for task in before[1].values()),
            "Sarcina a fost deja modificată.")
    headers = {"Content-Type": "application/json", "X-CSRF-Token": qa.workspace.csrf(owner),
               "If-Match": str(old["version"])}
    request = Request(qa.api._BASE + path, method="PATCH", headers=headers,
                      data=json.dumps({"title": RENAMED}).encode())
    with owner.open(request, timeout=16) as response:
        require(response.status == 200, "Modificarea titlului nu a fost confirmată.")
        updated = json.load(response)["data"]
    changed = dict(title=RENAMED, version=old["version"] + 1, updatedAt=updated["updatedAt"])
    require(updated == dict(detail, **changed), "S-au modificat și alte câmpuri ale sarcinii.")
    rows = before[1].copy()
    rows[key] = dict(old, **changed)
    expected = (before[0], rows, before[2], before[3])
    require(review.snapshot(owner, base) == expected, "Alte date au fost modificate odată cu titlul.")
    return expected


def exercise(owner):
    c.step("Plan · toate termenele unei nunți sintetice înainte de modificare")
    c.sign_in()
    base = phases.generation.prepare(owner)
    plan = phases.generate(owner, base)
    phases.audit(owner, base, plan)
    before = review.snapshot(owner, base)
    preview = review.preview(owner, base)
    changes = review.changes(before, preview)
    # PlanRecalculation.kt sorts by resource type and canonical UUID. Use the first task card.
    key = min(uid for kind, uid in changes if kind == "task")
    w.restore()
    c.click("Etapele planului")
    w.wait_page("Plan", c.TITLE, "Etape")
    c.click(review.REVIEW)
    review.review_ui(before, preview, changes, False)
    c.click(review.APPLY)
    dialog = c.screen(review.CONFIRM)
    require(any(n.get("text", "").startswith(f"Modificări · {len(changes)}\nFinalizate sau arhivate · 0\n")
                for n in dialog), "Confirmare diferită de propunere.")
    c.capture("pending", phases.HEIGHT)
    c.step("Plan · redenumirea unei singure sarcini în timpul confirmării")
    expected = rename(owner, base, before, key)
    c.dialog_button("Aplică")
    nodes = w.wait_page("Verifică termenele", c.TITLE, CONFLICT, RELOAD, review.RETURN)
    require(not any(n.get("text") in (review.APPLY, "Termene actualizate", "Verifică rezultatul")
                    for n in nodes), "Conflict confundat cu o aplicare deja trimisă.")
    c.capture("rejected", phases.HEIGHT)
    require(review.snapshot(owner, base) == expected, "Propunerea veche a modificat termenele.")
    c.step("Plan · reîncărcare și verificarea sarcinii redenumite")
    c.click(RELOAD)
    w.wait_page("Termene propuse", c.TITLE)
    c.controls(RENAMED)
    c.capture("reloaded", phases.HEIGHT)
    c.click(RENAMED)
    w.wait_page("Sarcină", RENAMED, "Termen", "Responsabil")
    c.capture("renamed", phases.HEIGHT)
    c.back()
    w.wait_page("Termene propuse", c.TITLE)
    c.back()
    w.wait_page("Plan", c.TITLE, "Etape")
    require(review.changes(expected, review.preview(owner, base)) == changes
            and review.snapshot(owner, base) == expected, "Propuneri, versiuni sau termene modificate.")
    w.assert_empty(owner, base)
    c.note("conflict", renamed=1, unchangedDeadlines=len(changes), applied=False)
    c.back()
    w.home()
    w.enter_more()
    c.click("Setări și cont")
    c.click("Deconectare")
    runner.login.welcome()
    runner.login.qa.no_saved_session()


if __name__ == "__main__":
    if len(sys.argv) != 2:
        raise SystemExit("android-plan-race.py OUTPUT")
    c.target = Path(sys.argv[1])
    c.target.mkdir(parents=True, exist_ok=False)
    signal.signal(signal.SIGTERM, lambda *_: sys.exit(143))
    try:
        runner.run(exercise, phases.HEIGHT)
        print("PASS recalculare · propunere veche refuzată, titlu recitit, termene intacte")
    except (Exception, SystemExit) as exc:
        frames = [f.lineno for f in traceback.extract_tb(exc.__traceback__)]
        c.note("failure", error=type(exc).__name__, lines=frames)
        print("FAIL plan-race", c.stage, type(exc).__name__, frames)
        sys.exit(1)
    finally:
        (c.target / "audit.json").write_text(json.dumps(c.diagnostics, ensure_ascii=False, indent=2))
