#!/usr/bin/env python3
"""M054 · an inclusive single day, normalized at midnight in the event timezone."""
from datetime import datetime, timezone
from importlib.util import module_from_spec, spec_from_file_location
import json
from pathlib import Path
import re
import signal
import sys
import traceback
from uuid import UUID
from zoneinfo import ZoneInfo

sys.dont_write_bytecode = True
spec = spec_from_file_location("draft", Path(__file__).with_name("android-calendar-draft.py"))
draft = module_from_spec(spec)
spec.loader.exec_module(draft)
runner, c, w, qa, require = draft.runner, draft.c, draft.w, draft.qa, draft.require
TITLE, PLACE = "AtelierGrafic", "SalaVest"
ALL = "Toată ziua"
SINGLE = "Ultima zi inclusă · O singură zi"
CLEAR = "Elimină ultima zi"
EDIT = "Editează activitatea"


def label(day):
    return f"{day.day} {draft.MONTHS[day.month - 1]} {day.year}"


def checkbox(checked):
    node = c.controls(ALL)
    require(node.get("class") == "android.widget.CheckBox" and node.get("checked") == str(checked).lower()
            and node.get("enabled") == node.get("clickable") == "true", "Opțiunea de zi întreagă nu corespunde.")
    return node


def dates(day, last=SINGLE):
    checkbox(True)
    nodes = c.rotation.snapshot()
    c.inspect_controls(("Fus orar · " + day.tzinfo.key, "Prima zi · " + label(day), last, CLEAR), nodes)
    require(not any(n.get("text", "").startswith(("Început · ", "Sfârșit · ")) for n in nodes),
            "Ore afișate în modul de zi întreagă.")


def timed(day, selected_end):
    checkbox(False)
    nodes = c.rotation.snapshot()
    labels = [n.get("text", "") for n in nodes if n.get("class") == "android.widget.Button"]
    for field, hour in (("Început", "00:00"), ("Sfârșit", "01:00" if selected_end else None)):
        if hour is None:
            require("Sfârșit · Fără dată" in labels, "Sfârșit adăugat automat.")
        else:
            text, = (value for value in labels if value.startswith(field + " · "))
            match = re.fullmatch(rf"{field} · {day.day} ([^ ]+?)\.? {day.year} · {hour}", text)
            require(match and len(match[1]) >= 3 and draft.MONTHS[day.month-1].startswith(match[1].lower()),
                    "Data sau ora nu corespunde în modul cu interval.")
    require("Elimină ora de sfârșit" in labels and CLEAR not in labels, "Control de ștergere greșit.")


def program(day):
    nodes = w.wait_page("Programul zilei", c.TITLE + " · " + day.tzinfo.key, TITLE, PLACE, ALL)
    require(any(n.get("content-desc") == "Alege o dată · " + label(day) for n in nodes)
            and sum(n.get("text") == TITLE for n in nodes) == 1, "Altă zi sau activitate duplicată.")
    for row in reversed(nodes):
        if row.get("clickable") == "true":
            texts = {n.get("text") for n in row.iter("node")}
            if TITLE in texts:
                require({ALL, PLACE} <= texts, "Eticheta de zi întreagă lipsește din rândul activității.")
                return
    raise AssertionError("Activitatea din program nu poate fi deschisă.")


def exercise(owner):
    c.step("M054 · conferință privată cu dată stabilită")
    c.sign_in()
    base, grants = w.prepare(owner, dated=True)
    boot = qa.api._request(owner, base + "/bootstrap")
    workspace, member = boot["workspace"], boot["membership"]
    require(base == "/workspaces/" + workspace["id"] and workspace["title"] == c.TITLE
            and workspace["eventType"] == "conference" and workspace["status"] == "active"
            and member["roleTemplate"] == "couple_owner"
            and {"calendar.read", "calendar.write"} <= grants.intersection(member["capabilities"])
            and not draft.agenda.native_rows(owner, base), "Alt spațiu sau activitate preexistentă.")
    day = datetime.fromisoformat(workspace["eventDate"]).replace(tzinfo=ZoneInfo(workspace["timezone"]))
    w.restore()
    c.click("Programul zilei")
    nodes = w.wait_page("Programul zilei", c.TITLE + " · " + day.tzinfo.key)
    add, = [n for n in nodes if n.get("content-desc") == "Adaugă în program"]
    require(add.get("clickable") == add.get("enabled") == "true", "Adăugarea nu este disponibilă.")
    c.rotation.tap(add)
    c.screen("Activitate nouă")
    c.fill("Titlu", TITLE)
    c.fill("Loc", PLACE)
    c.step("M054 · prima și ultima zi coincid")
    c.rotation.tap(checkbox(False))
    dates(day)
    c.click("Prima zi · " + label(day))
    c.dialog_button("OK")
    c.click(SINGLE)
    c.dialog_button("OK")
    dates(day, "Ultima zi inclusă · " + label(day))
    c.capture("inclusive", draft.HEIGHT)
    require(not draft.agenda.native_rows(owner, base), "Salvare înainte de confirmare.")
    c.click(draft.SAVE)
    program(day)
    saved, = draft.agenda.native_rows(owner, base)
    require(saved["sourceId"] == str(UUID(saved["id"])) and saved["title"] == TITLE and saved["location"] == PLACE
            and saved["editable"] and saved["allDay"] is True and saved["endAt"] is None
            and saved["startAt"] == day.astimezone(timezone.utc).isoformat(timespec="milliseconds").replace("+00:00", "Z")
            and saved["timezone"] == day.tzinfo.key, "Ziua unică nu este salvată la miezul nopții locale.")
    draft.read(owner, base, saved)
    c.step("M054 · o singură zi după repornire")
    w.restore()
    c.click("Programul zilei")
    program(day)
    c.capture("program", draft.HEIGHT)
    c.click(TITLE)
    nodes = w.wait_page("Activitate", TITLE, PLACE, f"{ALL} · {label(day)} · {day.tzinfo.key}", EDIT)
    require(not any(n.get("text", "").startswith(("Ultima zi inclusă ·", "Sfârșit ·")) for n in nodes),
            "Detaliul adaugă un sfârșit inexistent.")
    c.click(EDIT)
    w.wait_page(EDIT, c.TITLE, TITLE, PLACE)
    dates(day)
    c.capture("restored", draft.HEIGHT)
    draft.read(owner, base, saved)
    c.step("M054 · trecere la interval și revenire fără salvare")
    c.rotation.tap(checkbox(True))
    timed(day, False)
    draft.agenda.date_and_time("Sfârșit")
    timed(day, True)
    c.capture("hours", draft.HEIGHT)
    c.rotation.tap(checkbox(False))
    dates(day, "Ultima zi inclusă · " + label(day))
    c.click(CLEAR)
    dates(day)
    c.capture("single", draft.HEIGHT)
    # Keep one visible unsaved change so Back also tests discarding the editor.
    c.fill("Notițe", "NotaNesalvata")
    draft.read(owner, base, saved)
    c.back()
    program(day)
    draft.read(owner, base, saved)
    w.assert_empty(owner, base)
    c.note("verified", version=saved["version"], endAt=None, allDay=True, nativeEvents=1)
    c.back()
    w.wait_page("Plan", c.TITLE)
    c.back()
    w.home()
    w.enter_more()
    c.click("Setări și cont")
    c.click("Deconectare")
    runner.login.welcome()
    runner.login.qa.no_saved_session()


if __name__ == "__main__":
    if len(sys.argv) != 2:
        raise SystemExit("android-program-allday.py OUTPUT")
    c.target = Path(sys.argv[1])
    c.target.mkdir(parents=True, exist_ok=False)
    signal.signal(signal.SIGTERM, lambda *_: sys.exit(143))
    try:
        runner.run(exercise, draft.HEIGHT)
        print("PASS M054 · zi întreagă, normalizare, repornire și revenire fără scrieri")
    except (Exception, SystemExit) as exc:
        frames = [f.lineno for f in traceback.extract_tb(exc.__traceback__)]
        c.note("failure", error=type(exc).__name__, lines=frames)
        print("FAIL program-allday", c.stage, type(exc).__name__, frames)
        sys.exit(1)
    finally:
        (c.target / "audit.json").write_text(json.dumps(c.diagnostics, ensure_ascii=False, indent=2))
