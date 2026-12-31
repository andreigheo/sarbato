#!/usr/bin/env python3
"""Compare all generated deadlines against Nest, cancel, then apply once from Android."""
from datetime import datetime, timedelta, timezone
from importlib.util import module_from_spec, spec_from_file_location
import json
from pathlib import Path
import re
import signal
import sys
from time import sleep
import traceback
from urllib.request import Request
from uuid import uuid4
from zoneinfo import ZoneInfo

sys.dont_write_bytecode = True
spec = spec_from_file_location("phases", Path(__file__).with_name("android-plan-phases.py"))
phases = module_from_spec(spec)
spec.loader.exec_module(phases)
runner, c, w, qa, require = phases.runner, phases.c, phases.w, phases.qa, phases.require
REVIEW = "Verifică termenele relative"
APPLY = "Aplică termenele"
RETURN = "Înapoi la plan"
CONFIRM = "Recalculezi toate termenele relative?"
MONTHS = "ianuarie februarie martie aprilie mai iunie iulie august septembrie octombrie noiembrie decembrie".split()
ZONE = ZoneInfo("Europe/Bucharest")


def snapshot(owner, base):
    boot = qa.api._request(owner, base + "/bootstrap")
    workspace = boot["workspace"]
    require(base == "/workspaces/" + workspace["id"] and workspace["title"] == c.TITLE
            and workspace["status"] == "active" and workspace["eventDate"] and workspace["timezone"] == ZONE.key
            and {"timeline.read", "timeline.recalculate", "task.read"} <= set(boot["membership"]["capabilities"]),
            "Spațiu, dată, fus orar sau drepturi incorecte.")
    tasks = phases.tasks(owner, base)
    timeline = qa.api._request(owner, base + "/timeline")
    milestones = [m for phase in timeline["phases"] for m in phase["milestones"]] + timeline["unphasedMilestones"]
    periods = {p["id"]: {k: v for k, v in p.items() if k not in ("milestones", "delayedItems")}
               for p in timeline["phases"]}
    return workspace, tasks, {m["id"]: m for m in milestones}, periods


def preview(owner, base):
    headers = {"Content-Type": "application/json", "X-CSRF-Token": qa.workspace.csrf(owner),
               "Idempotency-Key": str(uuid4())}
    req = Request(qa.api._BASE + base + "/timeline-recalculations", method="POST",
                  headers=headers, data=json.dumps(dict(applyRelativeDates=False)).encode())
    with owner.open(req, timeout=16) as response:
        require(response.status in (200, 201), "Previzualizare nereușită.")
        data = json.load(response)["data"]
    require(data["preview"] is True and all(row["applied"] is False for row in data["proposedChanges"]),
            "Previzualizarea a aplicat modificări.")
    return data


def changes(before, previewed):
    workspace, tasks, milestones, _ = before
    day = datetime.fromisoformat(workspace["eventDate"]).replace(tzinfo=timezone.utc)
    expected = {}
    for kind, rows, offset, target in (("task", tasks, "relativeDueOffsetDays", "dueAt"),
                                        ("milestone", milestones, "relativeOffsetDays", "targetAt")):
        for key, row in rows.items():
            require(row[offset] is not None, "Lipsește termenul relativ generat.")
            proposed = day + timedelta(days=row[offset])
            current = proposed + timedelta(hours=12)
            require(datetime.fromisoformat(row[target].replace("Z", "+00:00")) == current,
                    "Generatorul nu a stabilit termenul la prânz UTC.")
            expected[kind, key] = dict(resourceType=kind, resourceId=key, applied=False, currentAt=row[target],
                                       proposedAt=proposed.strftime("%Y-%m-%dT%H:%M:%S.000Z"))
    actual = previewed["proposedChanges"]
    require(tasks and milestones and len(actual) == len(expected)
            and {(v["resourceType"], v["resourceId"]): v for v in actual} == expected,
            "Previzualizarea nu conține exact termenele relative ale evenimentului.")
    return expected


def verified(before, after, expected):
    require(before[0] == after[0] and before[3] == after[3], "Evenimentul sau intervalele etapelor s-au schimbat.")
    for kind, index, field in (("task", 1, "dueAt"), ("milestone", 2, "targetAt")):
        require(before[index].keys() == after[index].keys(), "Resurse create sau pierdute la recalculare.")
        for key, old in before[index].items():
            new = after[index][key]
            wanted = dict(old, version=old["version"] + 1)
            wanted[field] = expected[kind, key]["proposedAt"]
            if kind == "task":
                wanted["updatedAt"] = new["updatedAt"]
            elif old["status"] == "upcoming" and new["status"] == "missed":
                # Nest derives missed from the deadline and wall clock at read time.
                require(datetime.fromisoformat(wanted[field].replace("Z", "+00:00")) < datetime.now(timezone.utc),
                        "Reper viitor marcat drept întârziat.")
                wanted["status"] = "missed"
            require(wanted == new, "Scadență, versiune sau date asociate incorecte.")
    c.note("deadlines", tasks=len(after[1]), milestones=len(after[2]), phases=len(after[3]))


def localized(stamp, text):
    local = datetime.fromisoformat(stamp.replace("Z", "+00:00")).astimezone(ZONE)
    month = MONTHS[local.month - 1]
    # Android ICU versions differ in the trailing dot and length of abbreviated months.
    match = re.fullmatch(r"(\d+) ([^ ]+?)\.? (\d{4}) · (\d\d:\d\d) ([+-]\d\d:\d\d)", text)
    offset = local.strftime("%z")
    valid = (match and int(match[1]) == local.day and len(match[2]) >= 3
             and (month.startswith(match[2].lower()) or (local.month == 11 and match[2].lower() == "nov"))
             and int(match[3]) == local.year and match[4] == local.strftime("%H:%M")
             and match[5] == offset[:3] + ":" + offset[3:])
    if not valid:
        c.note("date-mismatch", expected=local.isoformat(), shown=text[:60])
    require(valid, "Termen sau fus orar afișat incorect.")


def review_ui(before, previewed, expected, applied):
    end = RETURN if applied else APPLY
    label = "Termene actualizate" if applied else "Termene propuse"
    day = datetime.fromisoformat(before[0]["eventDate"])
    heading = f"Data evenimentului · {day.day} {MONTHS[day.month-1]} {day.year}\nFus orar · {ZONE.key}"
    nodes = w.wait_page(label, c.TITLE, heading, f"Sarcini întârziate · {len(previewed['overdueTaskIds'])}",
                        f"Sarcini blocate · {len(previewed['blockedTaskIds'])}")
    if applied:
        require(any(n.get("text") == "Situația înainte de recalculare" for n in nodes), "Rezumat neidentificat.")
    c.capture("applied" if applied else "preview", phases.HEIGHT)
    titles = {(before[1] if kind == "task" else before[2])[key]["title"]: change
              for (kind, key), change in expected.items()}
    require(len(titles) == len(expected), "Titluri ambigue în planul determinist.")
    seen = set()
    for _ in range(len(expected) + 6):
        texts = [n.get("text", "").strip() for n in nodes if n.get("text", "").strip()]
        for title, detail in zip(texts, texts[1:]):
            if title not in titles or " → " not in detail:
                continue
            line, _, note = detail.partition("\n")
            left, right = line.split(" → ")
            localized(titles[title]["currentAt"], left)
            localized(titles[title]["proposedAt"], right)
            require(note == "Se schimbă doar ora.", "Lipsește explicația schimbării orei.")
            seen.add(title)
        if c.visible_control(nodes, end) is not None:
            break
        c.local.shell("input", "swipe", "482", "828", "482", "332", "730")
        sleep(.45)
        nodes = [n for n in c.local.snapshot() if n.get("package") == c.local.PKG]
    require(seen == titles.keys() and c.visible_control(nodes, end) is not None,
            "Lista de termene nu este completă sau lipsește acțiunea finală.")
    c.note("rendered", applied=applied, count=len(seen))


def confirm(count, positive):
    c.click(APPLY)
    nodes = c.screen(CONFIRM)
    require(any(n.get("text", "").startswith(f"Modificări · {count}\nFinalizate sau arhivate · 0\n")
                for n in nodes), "Confirmarea nu corespunde numărului de schimbări.")
    if not positive:
        c.capture("confirm", phases.HEIGHT)
    c.dialog_button("Aplică" if positive else "Anulează")


def exercise(owner):
    c.step("Plan · pregătire deterministă a termenelor în evenimentul privat")
    c.sign_in()
    base = phases.generation.prepare(owner)
    plan = phases.generate(owner, base)
    phases.audit(owner, base, plan)
    before = snapshot(owner, base)
    previewed = preview(owner, base)
    expected = changes(before, previewed)
    w.restore()
    c.click("Etapele planului")
    w.wait_page("Plan", c.TITLE, "Etape")
    c.step("Plan · verificarea fiecărui termen și anulare")
    c.click(REVIEW)
    review_ui(before, previewed, expected, False)
    confirm(len(expected), False)
    c.controls(APPLY)
    require(snapshot(owner, base) == before, "Previzualizarea sau anularea a modificat datele.")
    c.step("Plan · aplicare unică și recitire")
    confirm(len(expected), True)
    review_ui(before, previewed, expected, True)
    after = snapshot(owner, base)
    verified(before, after, expected)
    c.click(RETURN)
    w.wait_page("Plan", c.TITLE, "Etape")
    c.step("Plan · fără alte schimbări după repornire")
    w.restore()
    c.click("Etapele planului")
    w.wait_page("Plan", c.TITLE, "Etape")
    c.click(REVIEW)
    nodes = w.wait_page("Termene propuse", c.TITLE, "Niciun termen relativ de modificat.", RETURN)
    require(not any(n.get("text") == APPLY for n in nodes) and not preview(owner, base)["proposedChanges"]
            and snapshot(owner, base) == after, "Termene instabile după aplicare.")
    c.capture("restored", phases.HEIGHT)
    w.assert_empty(owner, base)
    c.click(RETURN)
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
        raise SystemExit("android-plan-recalculation.py OUTPUT")
    c.target = Path(sys.argv[1])
    c.target.mkdir(parents=True, exist_ok=False)
    signal.signal(signal.SIGTERM, lambda *_: sys.exit(143))
    try:
        runner.run(exercise, phases.HEIGHT)
        print("PASS recalculare · previzualizare, anulare, termene și repere după repornire")
    except (Exception, SystemExit) as exc:
        frames = [f.lineno for f in traceback.extract_tb(exc.__traceback__)]
        c.note("failure", error=type(exc).__name__, lines=frames)
        print("FAIL recalculare", c.stage, type(exc).__name__, frames)
        sys.exit(1)
    finally:
        (c.target / "audit.json").write_text(json.dumps(c.diagnostics, ensure_ascii=False, indent=2))
