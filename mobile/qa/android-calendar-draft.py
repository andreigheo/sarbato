#!/usr/bin/env python3
"""M054 · retain a private appointment in memory, then refuse a stale editor on resume."""
from datetime import datetime
from importlib.util import module_from_spec, spec_from_file_location
import json
from pathlib import Path
import re
import signal
import sys
from time import monotonic, sleep
import traceback
from urllib.request import Request
from zoneinfo import ZoneInfo

sys.dont_write_bytecode = True
spec = spec_from_file_location("agenda", Path(__file__).with_name("android-agenda-flow.py"))
agenda = module_from_spec(spec)
spec.loader.exec_module(agenda)
runner, c, w, qa, require = agenda.runner, agenda.c, agenda.w, agenda.qa, agenda.require
HEIGHT = 1055
LOCAL, REMOTE = "AtelierLocal", "AtelierRevizuit"
REMINDER = "Memento în minute înainte de început, opțional"
MINUTES = 25
SAVE = "Salvează activitatea"
RELOAD = "Vezi activitatea salvată"
MONTHS = "ianuarie februarie martie aprilie mai iunie iulie august septembrie octombrie noiembrie decembrie".split()


def background():
    identity = c.rotation.activity()
    c.local.shell("input", "keyevent", "KEYCODE_HOME")
    deadline = monotonic() + 10
    while monotonic() < deadline:
        dump = c.local.shell("dumpsys", "activity", runner.login.roles.ENTRY)
        if (b"Local Activity " + identity[1] + b" State:" in dump
                and b"mStopped=true" in dump and b"mResumed=false" in dump):
            c.note("stopped")
            return identity
        sleep(.2)
    raise AssertionError("Activitatea nu a ajuns în fundal.")


def resume(identity):
    require(b"Status: ok" in c.local.shell("am", "start", "-W", *runner.login.roles.LAUNCH),
            "Revenirea din fundal nu a reușit.")
    require(c.rotation.activity() == identity, "Instanța sau procesul s-a schimbat după HOME.")


def form(start):
    nodes = w.wait_page("Activitate nouă", c.TITLE, "Fus orar · " + start.tzinfo.key)
    for name, value in (("Titlu", agenda.SESSION), ("Loc", agenda.PLACE)):
        field = c.visible_control(nodes, name, editor=True)
        require(field is not None and field.get("text") == value, "Titlu sau loc pierdut în fundal.")
    labels = [node.get("text", "") for node in nodes if node.get("class") == "android.widget.Button"]
    stamps = []
    for name, hour in (("Început", 10), ("Sfârșit", 11)):
        label, = (value for value in labels if value.startswith(name + " · "))
        stamp = re.fullmatch(rf"{name} · {start.day} ([^ ]+?)\.? {start.year} · {hour}:00", label)
        require(stamp and len(stamp[1]) >= 3 and MONTHS[start.month - 1].startswith(stamp[1].lower()),
                "Data sau ora formularului diferă.")
        stamps.append(label)
    box = c.visible_control(nodes, "Toată ziua")
    if box is None:
        box = c.controls("Toată ziua")
    require(box.get("checked") == "false", "Activitatea a devenit una de o zi întreagă.")
    for name, value in (("Notițe", agenda.NOTE), (REMINDER, str(MINUTES))):
        require(c.controls(name, editor=True).get("text") == value, "Notițele sau mementoul s-au schimbat.")
    return stamps


def read(owner, base, expected):
    row, = agenda.native_rows(owner, base)
    require(row == expected and qa.api._request(owner, base + "/calendar-events/" + row["sourceId"]) == expected,
            "Altă versiune, alte detalii sau activitate duplicată.")


def concurrent_edit(owner, base, saved):
    path = base + "/calendar-events/" + saved["sourceId"]
    headers = {"Content-Type": "application/json", "If-Match": str(saved["version"]),
               "X-CSRF-Token": qa.workspace.csrf(owner)}
    request = Request(qa.api._BASE + path, method="PATCH", headers=headers,
                      data=json.dumps(dict(title=REMOTE)).encode())
    with owner.open(request, timeout=16) as response:
        require(response.status == 200, "Actualizarea concurentă nu a reușit.")
        changed = json.load(response)["data"]
    require(changed == dict(saved, title=REMOTE, version=saved["version"] + 1),
            "Actualizarea concurentă a modificat alte câmpuri.")
    read(owner, base, changed)
    return changed


def detail(title):
    nodes = w.wait_page("Activitate", title, agenda.PLACE, agenda.NOTE)
    c.inspect_controls((f"Memento · {MINUTES} min înainte", "Editează activitatea"), nodes)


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
            and not agenda.native_rows(owner, base), "Spațiu diferit sau activități preexistente.")
    start = datetime.fromisoformat(workspace["eventDate"]).replace(hour=10, tzinfo=ZoneInfo(workspace["timezone"]))
    w.restore()
    c.click("Programul zilei")
    nodes = w.wait_page("Programul zilei", c.TITLE + " · " + start.tzinfo.key)
    add, = [n for n in nodes if n.get("content-desc") == "Adaugă în program"]
    require(add.get("clickable") == add.get("enabled") == "true", "Adăugarea în program nu este disponibilă.")
    c.rotation.tap(add)
    c.screen("Activitate nouă")
    c.fill("Titlu", agenda.SESSION)
    c.fill("Loc", agenda.PLACE)
    agenda.date_and_time("Început")
    agenda.date_and_time("Sfârșit")
    c.fill("Notițe", agenda.NOTE)
    c.fill(REMINDER, str(MINUTES))
    # Scroll the form itself, since MOVE_HOME would only move the cursor in the focused field.
    c.local.shell("input", "swipe", "482", "310", "482", "930", "460")
    expected = form(start)
    c.step("M054 · formular nesalvat în fundal și revenire")
    identity = background()
    require(not agenda.native_rows(owner, base), "Activitatea a fost creată în fundal.")
    resume(identity)
    w.wait_page("Activitate nouă", c.TITLE)
    c.capture("restored-form")
    require(form(start) == expected and not agenda.native_rows(owner, base),
            "Interval diferit sau activitate creată înaintea confirmării.")
    c.capture("restored-notes")
    c.click(SAVE)
    agenda.edited_agenda()
    key, version = agenda.read_activity(owner, base, start, True)
    saved, = agenda.native_rows(owner, base)
    require(saved["sourceId"] == key and saved["version"] == version and saved["reminderMinutes"] == MINUTES,
            "Identitate sau memento diferit la salvare.")
    c.step("M054 · modificare concurentă în timpul editării")
    c.rotation.tap(agenda.program_entry(True)[0])
    detail(agenda.SESSION)
    c.click("Editează activitatea")
    w.wait_page("Editează activitatea", c.TITLE)
    field = c.controls("Titlu", editor=True)
    require(field.get("text") == agenda.SESSION, "Editorul aparține altei activități.")
    c.rotation.tap(field)
    c.local.shell("input", "keyevent", "KEYCODE_MOVE_END", *(["KEYCODE_DEL"] * len(agenda.SESSION)))
    c.fill("Titlu", LOCAL)
    identity = background()
    read(owner, base, saved)
    changed = concurrent_edit(owner, base, saved)
    resume(identity)
    nodes = w.wait_page("Activitatea s-a schimbat", "Titlul tău · " + LOCAL, "Titlul salvat · " + REMOTE, RELOAD)
    require(not any(n.get("text") == SAVE for n in nodes), "Formularul vechi poate fi trimis direct.")
    c.capture("conflict")
    read(owner, base, changed)
    c.click(RELOAD)
    detail(REMOTE)
    c.capture("saved")
    read(owner, base, changed)
    c.step("M054 · după repornire rămâne doar versiunea nouă")
    w.restore()
    c.click("Programul zilei")
    nodes = w.wait_page("Programul zilei", REMOTE)
    require(not any(n.get("text") in (agenda.SESSION, LOCAL) for n in nodes), "Titlu vechi în program.")
    c.click(REMOTE)
    detail(REMOTE)
    read(owner, base, changed)
    w.assert_empty(owner, base)
    c.note("verified", version=changed["version"], reminder=MINUTES, startHour=10, endHour=11, events=1)
    w.restore()
    c.click("Schimbă evenimentul")
    w.wait_page("Evenimentele mele", c.TITLE)
    c.click("Deconectare")
    runner.login.welcome()
    runner.login.qa.no_saved_session()


if __name__ == "__main__":
    if len(sys.argv) != 2:
        raise SystemExit("android-calendar-draft.py OUTPUT")
    c.target = Path(sys.argv[1])
    c.target.mkdir(parents=True, exist_ok=False)
    signal.signal(signal.SIGTERM, lambda *_: sys.exit(143))
    try:
        runner.run(exercise, HEIGHT)
        print("PASS M054 · formular recuperat, activitate unică și conflict fără suprascriere")
    except (Exception, SystemExit) as exc:
        frames = [f.lineno for f in traceback.extract_tb(exc.__traceback__)]
        c.note("failure", error=type(exc).__name__, lines=frames)
        print("FAIL calendar-draft", c.stage, type(exc).__name__, frames)
        sys.exit(1)
    finally:
        (c.target / "audit.json").write_text(json.dumps(c.diagnostics, ensure_ascii=False, indent=2))
