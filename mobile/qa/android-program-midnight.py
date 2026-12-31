#!/usr/bin/env python3
"""M054 · timed and inclusive all-day boundaries across midnight, local preview only."""
from datetime import datetime, timedelta, timezone
from importlib.util import module_from_spec, spec_from_file_location
import json
from pathlib import Path
import signal
import sys
import traceback
from urllib.parse import urlencode
from urllib.request import Request
from uuid import UUID, uuid4
from zoneinfo import ZoneInfo

sys.dont_write_bytecode = True
spec = spec_from_file_location("agenda", Path(__file__).with_name("android-agenda-flow.py"))
agenda = module_from_spec(spec)
spec.loader.exec_module(agenda)
runner, c, w, qa, require = agenda.runner, agenda.c, agenda.w, agenda.qa, agenda.require
HEIGHT = 1055
ALL, ACTIVE, ENDED = "Expoziție", "Atelier de noapte", "Recepție tehnică"
PLACES = {ALL: "Galerie", ACTIVE: "Sala Verde", ENDED: "Sala Roșie"}
SLOTS = {ALL: "Toată ziua", ACTIVE: "În curs – 01:00"}
SHARE = "Distribuie programul"
MONTHS = "ianuarie februarie martie aprilie mai iunie iulie august septembrie octombrie noiembrie decembrie".split()


def utc(value):
    return value.astimezone(timezone.utc).isoformat(timespec="milliseconds").replace("+00:00", "Z")


def seed(owner, base, day):
    previous = day - timedelta(days=1)
    # endAt is the last included local date for all-day rows. A timed end is exclusive.
    intervals = ((ALL, previous, day), (ENDED, previous.replace(hour=21), day),
                 (ACTIVE, previous.replace(hour=23), day.replace(hour=1)))
    rows = {}
    for title, start, end in intervals:
        data = dict(title=title, location=PLACES[title], startAt=utc(start), endAt=utc(end),
                    allDay=title == ALL, timezone=day.tzinfo.key)
        headers = {"Content-Type": "application/json", "X-CSRF-Token": qa.workspace.csrf(owner),
                   "Idempotency-Key": str(uuid4())}
        request = Request(qa.api._BASE + base + "/calendar-events", method="POST",
                          headers=headers, data=json.dumps(data).encode())
        with owner.open(request, timeout=16) as response:
            require(response.status in (200, 201), "Crearea activității nu a fost confirmată.")
            row = json.load(response)["data"]
        require(row["id"] == str(UUID(row["sourceId"])) and row["editable"] and row["sourceType"] == "native_event"
                and all(row[name] == value for name, value in data.items()), "Intervalul salvat nu corespunde.")
        rows[row["id"]] = row
    require(len(rows) == 3, "Activități duplicate.")
    return rows


def audit(owner, base, day, rows):
    endpoint = base + "/calendar-events"

    def projection(start):
        end = day + timedelta(days=1) - timedelta(milliseconds=1)
        query = urlencode({"from": utc(start), "to": utc(end)})
        return qa.api._request(owner, endpoint + "?" + query)["items"]

    extended = projection(day - timedelta(days=1))
    native = [row for row in extended if row["sourceType"] == "native_event"]
    require(len(native) == 3 and {row["id"]: row for row in native} == rows, "Surse diferite în calendar.")
    # Nest currently selects by startAt alone. The Android day view must include overlapping rows itself.
    strict = projection(day)
    require(not any(row["sourceType"] == "native_event" for row in strict)
            and any(row["sourceType"] == "wedding_event" and row["title"] == w.SESSION for row in strict),
            "Intervalul strict al zilei nu corespunde contractului curent.")
    for key, row in rows.items():
        require(qa.api._request(owner, endpoint + "/" + key) == row, "Versiune sau sursă modificată.")
    c.note("sources", native=len(native), startOnSelectedDay=0, expectedOverlaps=2)


def program(day):
    nodes = w.wait_page("Programul zilei", c.TITLE + " · " + day.tzinfo.key, ACTIVE, ALL, w.SESSION, SHARE)
    date_label = f"Alege o dată · {day.day} {MONTHS[day.month - 1]} {day.year}"
    require(any(n.get("content-desc") == date_label for n in nodes), "Altă zi selectată în program.")
    texts = [" ".join(n.get("text", "").split()) for n in nodes]
    require(ENDED not in texts and PLACES[ENDED] not in texts and texts.count(w.SESSION) == 1,
            "Activitate expirată sau sesiune duplicată în program.")
    for title, slot in SLOTS.items():
        require(texts.count(title) == 1, "Activitate suprapusă absentă sau duplicată.")
        for row in reversed(nodes):
            if row.get("clickable") != "true":
                continue
            labels = {" ".join(n.get("text", "").split()) for n in row.iter("node")}
            if title in labels:
                require(slot in labels and PLACES[title] in labels, "Alt interval sau alt loc pe rândul activității.")
                break
        else:
            raise AssertionError("Rândul activității nu poate fi deschis.")
    return nodes


def show_source(day, title):
    c.click(title)
    nodes = w.wait_page("Activitate", title, PLACES[title], "Editează activitatea")
    previous = day - timedelta(days=1)
    labels = [n.get("text", "") for n in nodes]
    if title == ALL:
        require(f"Toată ziua · {previous.day} {MONTHS[previous.month-1]} {previous.year} · {day.tzinfo.key}" in labels
                and f"Ultima zi inclusă · {day.day} {MONTHS[day.month-1]} {day.year}" in labels,
                "Perioada inclusivă diferă în detaliu.")
    else:
        require(any(s.startswith(f"{previous.day} ") and s.endswith(f"{previous.year} · 23:00 · {day.tzinfo.key}")
                    for s in labels)
                and any(s.startswith(f"Sfârșit · {day.day} ") and s.endswith(f"{day.year} · 01:00") for s in labels),
                "Detaliul nu păstrează intervalul inițial din ajun.")
    c.capture("all-day" if title == ALL else "night", HEIGHT)
    c.back()
    program(day)


def cancel_preview(day):
    identity = c.rotation.activity()
    c.click(SHARE)
    cancel, nodes = c.intents.wait_for(c.local, "Button", "Anulează", timeout=22)
    require(cancel.get("resource-id") == "android:id/button2" and cancel.get("clickable") == "true"
            and c.rotation.activity() == identity, "Nu este dialogul local de anulare.")
    message, = [n.get("text", "") for n in nodes if n.get("resource-id") == "android:id/message"]
    require(c.TITLE in message and day.tzinfo.key in message and message.count(w.SESSION) == 1
            and ENDED not in message and PLACES[ENDED] not in message, "Element expirat sau eveniment greșit.")
    for title, slot in SLOTS.items():
        require(message.count(title) == 1 and f"{slot} · {title}" in message and PLACES[title] in message,
                "Interval incorect în previzualizarea de distribuire.")
    c.capture("preview", HEIGHT)
    c.rotation.tap(cancel)
    program(day)
    require(c.rotation.activity() == identity, "Activitate schimbată după anulare.")


def exercise(owner):
    c.step("M054 · trei activități începute în ajun, conferință privată")
    c.sign_in()
    base, grants = w.prepare(owner, dated=True)
    boot = qa.api._request(owner, base + "/bootstrap")
    workspace, member = boot["workspace"], boot["membership"]
    require(base == "/workspaces/" + workspace["id"] and workspace["title"] == c.TITLE
            and workspace["eventType"] == "conference" and workspace["status"] == "active"
            and member["roleTemplate"] == "couple_owner"
            and {"calendar.read", "calendar.write"} <= grants.intersection(member["capabilities"])
            and not agenda.native_rows(owner, base), "Alt spațiu sau activitate preexistentă.")
    day = datetime.fromisoformat(workspace["eventDate"]).replace(tzinfo=ZoneInfo(workspace["timezone"]))
    rows = seed(owner, base, day)
    audit(owner, base, day, rows)
    w.restore()
    c.click("Programul zilei")
    program(day)
    c.capture("M054-midnight", HEIGHT)
    c.step("M054 · sursele celor două intervale active")
    show_source(day, ACTIVE)
    show_source(day, ALL)
    c.step("M054 · verificare și anulare în dialogul aplicației")
    cancel_preview(day)
    audit(owner, base, day, rows)
    w.assert_empty(owner, base)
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
        raise SystemExit("android-program-midnight.py OUTPUT")
    c.target = Path(sys.argv[1])
    c.target.mkdir(parents=True, exist_ok=False)
    signal.signal(signal.SIGTERM, lambda *_: sys.exit(143))
    try:
        runner.run(exercise, HEIGHT)
        print("PASS M054 · suprapunere la miezul nopții, zi inclusivă și previzualizare anulată")
    except (Exception, SystemExit) as exc:
        frames = [f.lineno for f in traceback.extract_tb(exc.__traceback__)]
        c.note("failure", error=type(exc).__name__, lines=frames)
        print("FAIL program-midnight", c.stage, type(exc).__name__, frames)
        sys.exit(1)
    finally:
        (c.target / "audit.json").write_text(json.dumps(c.diagnostics, ensure_ascii=False, indent=2))
