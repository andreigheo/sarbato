#!/usr/bin/env python3
"""M055 · two synthetic attendance drafts, exact Android reads and return to search."""
from datetime import datetime, timedelta, timezone
from importlib.util import module_from_spec, spec_from_file_location
import json
from pathlib import Path
import re
import signal
import sys
import traceback
from urllib.request import Request
from uuid import UUID, uuid4

sys.dont_write_bytecode = True
from android_search_relay import search_paths
from android_resume_inflight import _relay

spec = spec_from_file_location("budget", Path(__file__).with_name("android-budget-flow.py"))
runner = module_from_spec(spec)
spec.loader.exec_module(runner)
c, w, qa, require = runner.c, runner.w, runner.qa, runner.require
HEIGHT = 1055
FIELD, TERM = "Caută în eveniment", "PoartaQA"
NAMES = (TERM + " Nord", TERM + " Sud")
SESSIONS, SEARCH = "/check-in/sessions", "/search?q=" + TERM


def fixture(owner):
    base, _ = w.prepare(owner, dated=True)
    grants = runner.test_plan(owner, base, "PRO")
    require({"planning.read", "wedding_day.read", "check_in.read", "check_in.manage_sessions"} <= grants,
            "Lipsesc drepturile de căutare sau de prezență.")

    def get(path):
        return qa.api._request(owner, base + path)

    w.assert_empty(owner, base)
    event, = [e for e in get("/event-day/command-center")["availableEvents"] if e["title"] == w.SESSION]
    event_id = str(UUID(event["id"]))
    require(not get(SESSIONS)["items"] and not get(SEARCH)["items"], "Date de control preexistente.")
    now = datetime.now(timezone.utc)

    def stamp(minutes):
        return (now + timedelta(minutes=minutes)).strftime("%Y-%m-%dT%H:%M:%SZ")

    # As in android-attendance-flow, but no guests, invitations, access codes or session transitions.
    ids = {}
    for i, name in enumerate(NAMES):
        data = dict(weddingEventId=event_id, name=name, opensAt=stamp(60 * i), closesAt=stamp(60 * i + 30),
                    allowHouseholdCheckIn=False, allowManualLookup=False, allowOffline=False)
        request = Request(qa.api._BASE + base + SESSIONS, method="POST", data=json.dumps(data).encode(),
                          headers={"Content-Type": "application/json", "Idempotency-Key": str(uuid4()),
                                   "X-CSRF-Token": qa.workspace.csrf(owner)})
        with owner.open(request, timeout=16) as response:
            require(response.status in (200, 201), "Crearea sesiunii nu a fost confirmată.")
            row = json.load(response)["data"]
        require(row["status"] == "DRAFT" and row["name"] == name and row["weddingEventId"] == event_id
                and base == "/workspaces/" + row["workspaceId"], "Sesiune în alt eveniment sau altă stare.")
        ids[name] = str(UUID(row["id"]))
    require(len(set(ids.values())) == 2, "Sesiunile nu sunt distincte.")

    def audit():
        results = get(SEARCH)["items"]
        require(len(results) == 2 and {r["title"]: r["id"] for r in results} == ids
                and all(r["type"] == "check_in_session" and r["href"] == "/event-day?checkInSession=" + r["id"]
                        for r in results), "Rezultate sau destinații diferite de sesiunile create.")
        rows = get(SESSIONS)["items"]
        require(len(rows) == 2 and {r["name"]: r["id"] for r in rows} == ids, "Lista sesiunilor s-a schimbat.")
        versions = {}
        for name, key in ids.items():
            path = SESSIONS + "/" + key
            row, totals = get(path), get(path + "/attendance")
            summary, = totals["byEvent"]
            require(row["name"] == name and row["id"] == key and row["status"] == "DRAFT"
                    and row["weddingEventId"] == summary["eventId"] == event_id
                    and summary["expected"] == summary["checkedIn"] == 0
                    and all(totals[k] == 0 for k in ("expectedGuests", "checkedInGuests", "checkedOutGuests",
                                                    "notArrivedGuests", "deniedGuests", "householdsArrived")),
                    "Sesiunea sau prezența s-a schimbat.")
            versions[name] = row["version"]
        return versions

    return base, ids, audit, grants


def results():
    nodes = w.wait_page("Căutare", "PARTICIPANȚI", *NAMES)
    field, = c.rotation.fields(nodes)
    texts = [node.get("text") for node in nodes]
    require(field.get("text") == TERM and texts.count("PARTICIPANȚI") == 1
            and all(texts.count(name) == 1 and texts.index(name) > texts.index("PARTICIPANȚI") for name in NAMES),
            "Termenul, grupul sau sesiunile afișate sunt incorecte.")
    rows = {}
    for name in NAMES:
        row, = [n for n in nodes if n.get("clickable") == "true"
                and any(child.get("text") == name for child in n.iter("node"))]
        labels = [child.get("text") for child in row.iter("node") if child.get("text")]
        require(labels == [name, "Prezență · Ciornă"], "Denumirea sau starea sesiunii este incorectă.")
        x, y, right, bottom = map(int, re.findall(r"-?\d+", row.get("bounds")))
        require(row.get("enabled") == "true" and min(right - x, bottom - y) >= 60
                and 0 <= x < right <= 500 and 0 <= y < bottom <= HEIGHT, "Rezultat inaccesibil.")
        rows[name] = row
    require(rows[NAMES[0]] is not rows[NAMES[1]], "Sesiunile au aceeași zonă de apăsare.")
    return rows


def exercise(owner):
    c.step("M055 · două sesiuni de prezență în ciornă")
    c.sign_in()
    base, ids, audit, grants = fixture(owner)
    initial = audit()
    w.restore()
    w.enter_more()
    c.click(FIELD)
    w.wait_page("Căutare", "Caută")
    c.fill(FIELD, TERM)
    c.click("Caută")
    rows = results()
    # The Android client must request the selected ID for both detail and attendance.
    # Forward only these reads to the real local service. Keep paths and responses out of the audit.
    root = base.lstrip("/")
    with _relay(c, qa) as listener:
        for index, name in enumerate(reversed(NAMES), 1):
            c.step(f"M055 · alegere și revenire {index}/2")
            path = SESSIONS + "/" + ids[name]
            c.rotation.tap(rows[name])
            for suffix in ("/bootstrap", path, path + "/attendance"):
                qa.actions.exchange(listener, "GET", root + suffix, 200)
            nodes = w.wait_page(name, "Ciornă", "0 din 0", "Pregătește sesiunea")
            require(not any(n.get("text") in (set(NAMES) - {name}) for n in nodes),
                    "Pe pagină apare altă sesiune.")
            qa.actions.quiet(listener)
            c.back()
            for route in search_paths(base, TERM, grants):
                qa.actions.exchange(listener, "GET", route, 200)
            rows = results()
            qa.actions.quiet(listener)
            c.note("session-return", selection=index, detailId=True, attendanceId=True, queryPreserved=True)

    c.back()
    w.more()
    require(audit() == initial, "Versiuni modificate la navigare.")
    w.assert_empty(owner, base)
    c.click("Schimbă evenimentul")
    w.wait_page("Evenimentele mele", c.TITLE)
    c.click("Deconectare")
    runner.login.welcome()
    runner.login.qa.no_saved_session()
    c.note("verified", sessions=2, unchanged=True, signedOut=True)


if __name__ == "__main__":
    if len(sys.argv) != 2:
        raise SystemExit("android-search-session.py OUTPUT")
    c.target = Path(sys.argv[1])
    c.target.mkdir(parents=True, exist_ok=False)
    signal.signal(signal.SIGTERM, lambda *_: sys.exit(143))
    try:
        runner.run(exercise, HEIGHT)
        print("PASS M055 · ambele sesiuni, prezența și revenirea la căutare")
    except (Exception, SystemExit) as exc:
        frames = [f.lineno for f in traceback.extract_tb(exc.__traceback__)]
        c.note("failure", error=type(exc).__name__, lines=frames)
        print("FAIL search-session", c.stage, type(exc).__name__, frames)
        sys.exit(1)
    finally:
        (c.target / "audit.json").write_text(json.dumps(c.diagnostics, ensure_ascii=False, indent=2))
