#!/usr/bin/env python3
"""M162. Defer, cancel and apply only the program from a dated private conference."""
from copy import deepcopy
from datetime import date
from importlib.util import module_from_spec, spec_from_file_location
from pathlib import Path
from uuid import UUID, uuid4
import json
import re
import signal
import sys
import traceback

sys.dont_write_bytecode = True
spec = spec_from_file_location("model", Path(__file__).with_name("android-model-flow.py"))
model = module_from_spec(spec)
spec.loader.exec_module(model)
runner, c, w, qa, require = model.runner, model.c, model.w, model.qa, model.require
HEIGHT = 1056
SITE = "/invitation-site"
SYNC = "Sincronizează datele evenimentului"
APPLY = "Actualizează invitația"
LATER = "Mai târziu"
OLD_TIME = "11:30"
OLD_PLACE = "Pitești"
MONTHS = "ianuarie februarie martie aprilie mai iunie iulie august septembrie octombrie noiembrie decembrie".split()


def seed(owner, base, event):
    # Onboarding stores the wall clock in the UTC columns. Match the connected
    # calendar date so that exactly two fields are different in the first draft.
    start = event["startAt"]
    day = date.fromisoformat(start[:10])
    label = f"{day.day} {MONTHS[day.month - 1]} {day.year}"
    require(start[11:16] == "12:00" and event["title"] == w.SESSION, "Momentul inițial nu corespunde.")
    old_item = dict(id=str(UUID(event["id"])), time=OLD_TIME, title=event["title"], detail="",
                    startAt=start[:11] + OLD_TIME + start[16:], endAt=None, timezone="Europe/Bucharest", dressCode=None)
    sections = [
        dict(id="hero", type="hero", title="Copertă", visible=True,
             content=dict(names=c.TITLE, date=label, venue=OLD_PLACE, subtitle="Eveniment privat")),
        dict(id="agenda", type="schedule", title="Program", visible=True,
             content=dict(title="Programul zilei", items=[old_item])),
    ]
    data = dict(slug="qa-sync-" + uuid4().hex, accessPolicy="TOKEN_ONLY", defaultLanguage="ro",
                availableLanguages=["ro"], settings=dict(template="nocturne", spacing="airy"),
                document=dict(sections=sections))
    written = qa.api._request(owner, base + SITE + "/draft", method="PUT",
                              body=data, csrf=qa.workspace.csrf(owner))
    site = model.draft(owner, base, 1)
    require(written == site and site["draft"]["document"] == data["document"], "Schița de test nu corespunde.")
    return site


def editor():
    w.wait_page("Invitația mea", "Schiță salvată")


def option(label, checked):
    node = c.controls(label)
    require(node.get("class") == "android.widget.CheckBox" and node.get("checked") == str(checked).lower(),
            "Selecția nu corespunde.")


def open_sync():
    c.click(SYNC)
    w.wait_page("Sincronizare", "Loc", "În invitație", OLD_PLACE, "În eveniment", "Brasov")
    option("Loc", False)


def footer(enabled):
    c.controls(LATER)
    action, = [n for n in c.rotation.snapshot() if n.get("text") == APPLY]
    require(action.get("enabled") == str(enabled).lower(), "Starea butonului nu reflectă selecția.")


def exercise(owner):
    c.sign_in()
    base, grants = w.prepare(owner, dated=True)
    require({"invitation.read", "invitation.write", "rsvp.read", "invitation.manage_recipients"} <= grants,
            "Drepturi incomplete pentru Studio.")
    w.assert_empty(owner, base)

    def get(path):
        return qa.api._request(owner, base + path)

    def private():
        require(not get("/campaigns")["items"] and not get("/invitation-recipients")["items"]
                and get("/rsvp-form") is None, "Au fost create campanii, destinatari sau formulare.")

    def preview(site):
        value = get(SITE + "/sync-preview")
        require(value["draftVersionId"] == site["draft"]["id"] and re.fullmatch("[a-f0-9]{64}", value["sourceRevision"])
                and site["publishedAt"] is None and site["draft"]["publishedAt"] is None,
                "Schiță, revizie sau stare de publicare incorectă.")
        return value

    c.step("M162 compararea orei din program și a locului")
    event, = get("/rsvp-dashboard?limit=1")["events"]
    initial = seed(owner, base, event)
    before = preview(initial)
    rows = {r["path"]: r for r in before["differences"]}
    require(len(before["differences"]) == 2 and set(rows) == {"hero.venue", "schedule.items"},
            "Diferențe inițiale neașteptate.")
    place, program = rows["hero.venue"], rows["schedule.items"]
    require(place["sectionId"] == "hero" and place["currentValue"] == OLD_PLACE and place["sourceValue"] == "Brasov"
            and program["sectionId"] == "agenda" and program["source"] == "wedding_events"
            and program["currentValue"] == initial["draft"]["document"]["sections"][1]["content"]["items"],
            "Diferențe asociate altor secțiuni.")
    new_item, = program["sourceValue"]
    require(new_item["id"] == event["id"] and new_item["title"] == event["title"]
            and new_item["startAt"] == event["startAt"] and new_item["time"] == event["startAt"][11:16]
            and new_item["time"] != OLD_TIME, "Ora propusă nu corespunde evenimentului.")

    def unchanged():
        require(model.draft(owner, base, 1) == initial and preview(initial) == before,
                "Schimbare înaintea confirmării.")
        private()

    model.enter_studio()
    editor()
    open_sync()
    option("Program", False)
    c.controls(OLD_TIME + " · " + w.SESSION)
    c.controls(new_item["time"] + " · " + w.SESSION)
    footer(False)
    c.step("M162 amânare fără aplicare")
    c.click("Program")
    option("Program", True)
    footer(True)
    c.click(LATER)
    editor()
    unchanged()

    c.step("M162 selecție exclusivă și anularea confirmării")
    open_sync()
    option("Program", False)
    c.click("Program")
    option("Program", True)
    model.capture("M162-options")
    footer(True)
    model.capture("M162")
    c.click(APPLY)
    dialog = c.screen("Actualizezi schița?")
    require(any(" ".join(n.get("text", "").split()).startswith("Program Se creează o versiune nouă")
                for n in dialog), "Alte câmpuri incluse la confirmare.")
    model.capture("M162-confirm")
    c.dialog_button("Anulează")
    unchanged()

    c.step("M162 sincronizarea exclusivă a programului")
    option("Program", True)
    c.click(APPLY)
    c.screen("Actualizezi schița?")
    c.dialog_button("Actualizează")
    editor()
    saved = model.draft(owner, base, 2)
    expected = deepcopy(initial["draft"]["document"])
    expected["sections"][1]["content"]["items"] = program["sourceValue"]
    require(saved["version"] == initial["version"] + 1 and saved["id"] == initial["id"]
            and saved["draft"]["id"] != initial["draft"]["id"] and saved["draft"]["document"] == expected
            and saved["draft"]["settings"] == initial["draft"]["settings"]
            and saved["draft"]["language"] == initial["draft"]["language"],
            "S-a modificat altceva în afara programului.")
    latest, original = get(SITE + "/versions")["items"]
    for row, site, current in ((latest, saved, True), (original, initial, False)):
        require(row["isCurrentDraft"] is current and row["isPublished"] is False
                and all(row[k] == site["draft"][k] for k in ("id", "document", "settings", "contentHash")),
                "Istoricul nu corespunde celor două schițe.")
    after = preview(saved)
    require(after["sourceRevision"] == before["sourceRevision"] and after["differences"] == [place]
            and get("/rsvp-dashboard?limit=1")["events"] == [event], "Eveniment modificat sau loc suprascris.")
    private()
    c.note("verified", versions=2, changed="schedule.items", deferred="hero.venue", published=False)

    c.step("M162 recitire după repornire")
    model.enter_studio()
    editor()
    open_sync()
    footer(False)
    require(not any(n.get("text") == "Program" for n in c.rotation.snapshot()), "Programul încă apare la sincronizare.")
    model.capture("M162-restored")
    c.click(LATER)
    editor()
    require(model.draft(owner, base, 2) == saved and preview(saved) == after, "Schița diferă după repornire.")
    private()
    c.back()
    c.controls("PLANUL TĂU")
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
        runner.run(exercise, HEIGHT)
        print("PASS sincronizare parțială, amânare, anulare și recitire fără publicare.")
    except (Exception, SystemExit) as exc:
        frames = [f.lineno for f in traceback.extract_tb(exc.__traceback__)]
        c.note("failure", error=type(exc).__name__, lines=frames)
        print("FAIL sincronizare", c.stage, type(exc).__name__, frames)
        sys.exit(1)
    finally:
        (c.target / "audit.json").write_text(json.dumps(c.diagnostics, ensure_ascii=False, indent=2))
