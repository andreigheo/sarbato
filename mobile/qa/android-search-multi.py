#!/usr/bin/env python3
"""M055 · one private conference query, three authorized resource types, no external contacts."""
from datetime import datetime, timezone
from importlib.util import module_from_spec, spec_from_file_location
import json
from pathlib import Path
import re
import signal
import sys
import traceback
from urllib.request import Request
from uuid import UUID, uuid4
from zoneinfo import ZoneInfo

sys.dont_write_bytecode = True
from android_search_relay import search_paths
from android_profiles import _layout as ui
from android_resume_inflight import _relay, _turn

spec = spec_from_file_location("draft", Path(__file__).with_name("android-calendar-draft.py"))
draft = module_from_spec(spec)
spec.loader.exec_module(draft)
runner = draft.runner
c, w, qa, require = runner.c, runner.w, runner.qa, runner.require
HEIGHT = 1055
TERM, ABSENT = "RitmQA", "LipsaRitmQA"
TASK, EVENT, GUEST = "Compară ofertele " + TERM, "Atelier " + TERM, "Daria " + TERM
GROUP, PLACE, NOTE = "Echipa Verde", "Sala Albastră", "Verifică lista tehnică"
FIELD, CLEAR = "Caută în eveniment", "Șterge căutarea"
EMPTY = "Nu am găsit rezultate. Încearcă alt termen."
GROUPS = {"SARCINI": TASK, "PLAN ȘI CALENDAR": EVENT, "PARTICIPANȚI": GUEST}


def search(owner, base, query):
    return qa.api._request(owner, base + "/search?q=" + query)["items"]


def fixture(owner):
    # Keep the existing four-value interface for the other M055 scenarios.
    return fixture_with_grants(owner)[:4]


def fixture_with_grants(owner):
    base, grants = w.prepare(owner, dated=True)
    boot = qa.api._request(owner, base + "/bootstrap")
    workspace, member = boot["workspace"], boot["membership"]
    permissions = {"planning.read", "task.read", "task.write", "calendar.read", "calendar.write",
                   "guest.read", "guest.write"}
    require(base == "/workspaces/" + workspace["id"] and workspace["title"] == c.TITLE
            and workspace["eventType"] == "conference" and workspace["status"] == "active"
            and member["roleTemplate"] == "couple_owner" and permissions <= grants.intersection(member["capabilities"]),
            "Conferință sau acces incorect.")
    require(not search(owner, base, TERM) and not search(owner, base, ABSENT), "Termen existent în altă sursă.")

    def create(path, data):
        headers = {"Content-Type": "application/json", "X-CSRF-Token": qa.workspace.csrf(owner),
                   "Idempotency-Key": str(uuid4())}
        request = Request(qa.api._BASE + base + path, method="POST", headers=headers, data=json.dumps(data).encode())
        with owner.open(request, timeout=16) as response:
            require(response.status in (200, 201), "Crearea resursei nu a fost confirmată.")
            return str(UUID(json.load(response)["data"]["id"]))

    task = create("/tasks", dict(title=TASK, description=NOTE))
    zone = ZoneInfo(workspace["timezone"])
    start = datetime.fromisoformat(workspace["eventDate"]).replace(hour=10, minute=15, tzinfo=zone)
    event = create("/calendar-events", dict(title=EVENT, location=PLACE, allDay=False, timezone=zone.key,
                   startAt=start.astimezone(timezone.utc).strftime("%Y-%m-%dT%H:%M:%S.000Z")))
    group = create("/households", dict(name=GROUP, side="COMMON", preferredLanguage="ro"))
    guest = create("/guests", dict(firstName="Daria", lastName=TERM, householdId=group,
                                  email=None, phone=None, preferredLanguage="ro", side="COMMON"))
    expected = {"task": (task, TASK, "/plan?task=" + task),
                "calendar_event": (event, EVENT, "/calendar?event=" + event),
                "guest": (guest, GUEST, "/guests?guest=" + guest)}
    routes = ("/tasks/" + task, "/calendar-events/" + event, "/guests/" + guest, "/households/" + group)
    return base, expected, routes, zone, frozenset(member["capabilities"])


def audit(owner, base, expected, routes):
    result = search(owner, base, TERM)
    require(len(result) == len(expected) and {r["type"]: (r["id"], r["title"], r["href"]) for r in result} == expected
            and not search(owner, base, ABSENT), "Identitate, destinație sau număr de rezultate incorect.")
    snapshot = [qa.api._request(owner, base + path) for path in routes]
    task, event, guest, group = snapshot
    require(task["status"] == "not_started" and task["description"] == NOTE
            and event["location"] == PLACE and event["sourceType"] == "native_event"
            and guest["workspaceId"] == base.split("/")[-1] and guest["householdId"] == group["id"]
            and group["name"] == GROUP and guest["communication"] == [], "Date de control diferite.")
    w.assert_empty(owner, base)
    return snapshot


def enabled(node, width=500, height=HEIGHT):
    x, y, right, bottom = map(int, re.findall(r"-?\d+", node.get("bounds")))
    require(node.get("enabled") == node.get("clickable") == "true" and min(right-x, bottom-y) >= 60
            and 0 <= x < right <= width and 0 <= y < bottom <= height, "Acțiune sub 48 dp sau inaccesibilă.")
    return node


def results():
    nodes = w.wait_page("Căutare", *GROUPS, *GROUPS.values())
    field, = c.rotation.fields(nodes)
    require(field.get("text") == TERM, "Termenul s-a pierdut la revenire.")
    texts = [n.get("text", "") for n in nodes]
    require("Întâlnire" in texts and "Participant" in texts and "meeting" not in texts and "Invitat" not in texts,
            "Tipul activității sau rolul din conferință nu este localizat.")
    for heading, title in GROUPS.items():
        require(texts.count(heading) == texts.count(title) == 1
                and next(value for value in reversed(texts[:texts.index(title)]) if value in GROUPS) == heading,
                "Grupare incorectă a rezultatelor.")
    rows = {}
    for node in nodes:
        if node.get("clickable") == "true":
            names = {child.get("text") for child in node.iter("node")}.intersection(GROUPS.values())
            if names:
                name, = names
                rows[name] = enabled(node)
    require(set(rows) == set(GROUPS.values()), "Lipsește acțiunea unei resurse.")
    return nodes, rows


def clear(nodes):
    button, = [n for n in nodes if n.get("content-desc") == CLEAR]
    c.rotation.tap(enabled(button))
    fresh = w.wait_page("Căutare", "Caută")
    field, = c.rotation.fields(fresh)
    require(not field.get("text") and not any(n.get("content-desc") == CLEAR or n.get("text") in
            (EMPTY, *GROUPS, *GROUPS.values()) for n in fresh), "Ștergerea a păstrat căutarea sau rezultatele.")


def unsubmitted(value, width=500, height=HEIGHT):
    nodes = w.wait_page("Căutare", "Caută")
    field, = c.rotation.fields(nodes)
    clear_button, = [n for n in nodes if n.get("content-desc") == CLEAR]
    submit = qa.actions.button(nodes, "Caută")
    allowed = {"", "Înapoi", "Căutare", FIELD, CLEAR, "×", value, "Caută"}
    require(field.get("text") == value and field.get("enabled") == "true"
            and all(n.get(k, "").strip() in allowed for n in nodes for k in ("text", "content-desc", "hint")),
            "M055 — termen schimbat sau rezultate afișate înainte de trimitere.")
    enabled(clear_button, width, height)
    require(submit.get("focusable") == "true", "M055 — butonul Caută nu poate fi focalizat.")
    return enabled(submit, width, height)


def rotate_edited(base, nodes, grants):
    c.step("M055 · refacerea termenului și rotire fără trimitere")
    original = ("500x1055", "200", "1.0", "no", False)
    require(ui.display() == original, "M055 — profil inițial diferit.")
    field, = c.rotation.fields(nodes)
    root = base.lstrip("/")
    try:
        with _relay(c, qa) as listener:
            c.rotation.tap(field)
            c.local.shell("input", "keyevent", "KEYCODE_MOVE_END", "KEYCODE_1")
            unsubmitted(TERM + "1")
            c.local.shell("input", "keyevent", "KEYCODE_DEL")
            unsubmitted(TERM)
            qa.actions.quiet(listener)
            activity = c.rotation.activity()
            for width, height in ((HEIGHT, 500), (500, HEIGHT)):
                activity = _turn(c, activity, f"{width}x{height}")
                # Only access revalidation is expected. Never forward an automatic search.
                for path in ("workspaces", "me", root + "/bootstrap"):
                    qa.actions.exchange(listener, "GET", path, 200)
                qa.actions.quiet(listener)
                submit = unsubmitted(TERM, width, height)
                require(c.rotation.activity() == activity, "M055 — altă instanță după rotire.")
                orientation = "landscape" if width > height else "portrait"
                ui.capture(c.target / f"M055-edited-{orientation}.png", width, height)
                qa.actions.quiet(listener)
                c.note("search-edited", orientation=orientation, results=0, automaticSearch=False,
                       submitBounds=submit.get("bounds"))
            c.step("M055 · retrimitere explicită după revenirea în portret")
            c.rotation.tap(submit)
            paths = search_paths(base, TERM, grants)
            for path in paths:
                qa.actions.exchange(listener, "GET", path, 200)
            _, rows = results()
            qa.actions.quiet(listener)
            c.capture("M055-resubmitted", HEIGHT)
            c.note("search-resubmitted", requests=len(paths), searches=1, results=len(rows))
            return rows
    finally:
        if ui.display()[0] != original[0]:
            ui.shell("wm", "size", original[0])
            c.sleep(2)
        require(ui.display() == original, "M055 — profilul inițial nu a revenit.")


def exercise(owner):
    c.step("M055 · trei surse sintetice autorizate")
    c.sign_in()
    base, expected, routes, zone, grants = fixture_with_grants(owner)
    initial = audit(owner, base, expected, routes)
    w.restore()
    w.enter_more()
    c.click(FIELD)
    w.wait_page("Căutare", "Caută")
    c.fill(FIELD, TERM)
    c.click("Caută")
    results()
    c.capture("M055", HEIGHT)
    c.step("M055 · revenire din fundal în aceeași instanță cu interogarea păstrată")
    activity = draft.background()
    draft.resume(activity)
    nodes, _ = results()
    c.capture("resumed", HEIGHT)
    rows = rotate_edited(base, nodes, grants)

    c.step("M055 · sarcină și revenire cu termen păstrat")
    c.rotation.tap(rows[TASK])
    nodes = w.wait_page("Sarcină", TASK, "Termen", "Fără termen", NOTE)
    # The value and note are labels, not tap targets. Measure the actionable
    # parent for the due date and keep both texts inside the visible viewport.
    scroll, = [n for n in nodes if n.get("class") == "android.widget.ScrollView"]
    viewport = ui.bounds(scroll.attrib)
    for label in ("Fără termen", NOTE):
        value, = [n for n in nodes if n.get("text") == label]
        x, y, end, stop = ui.bounds(value.attrib)
        require(value.get("class") == "android.widget.TextView" and value.get("enabled") == "true"
                and viewport[0] <= x < end <= viewport[2] and viewport[1] <= y < stop <= viewport[3],
                "Textul sarcinii nu este vizibil integral.")
        c.note("task-label", field="due" if label == "Fără termen" else "note", bounds=[x, y, end, stop])
    due, = [n for n in nodes if n.get("clickable") == "true" and
            {"Termen", "Fără termen"} <= {child.get("text") for child in n.iter("node")}]
    enabled(due)
    c.capture("task", HEIGHT)
    c.back()
    _, rows = results()
    c.step("M055 · activitate nativă, loc și oră")
    c.rotation.tap(rows[EVENT])
    nodes = w.wait_page("Activitate", EVENT, PLACE, "Editează activitatea")
    require(any(n.get("text", "").endswith(" · 10:15 · " + zone.key) for n in nodes),
            "Altă oră sau alt fus orar.")
    c.capture("event", HEIGHT)
    c.back()
    nodes, _ = results()
    c.step("M055 · căutare fără rezultat și ștergere")
    clear(nodes)
    c.fill(FIELD, ABSENT)
    c.click("Caută")
    nodes = w.wait_page("Căutare", EMPTY)
    field, = c.rotation.fields(nodes)
    require(field.get("text") == ABSENT and not any(n.get("text") in (*GROUPS, *GROUPS.values()) for n in nodes),
            "Au rămas rezultate de la interogarea anterioară.")
    c.capture("empty", HEIGHT)
    clear(nodes)
    c.capture("cleared", HEIGHT)
    c.step("M055 · participantul și grupul corect")
    c.fill(FIELD, TERM)
    c.click("Caută")
    _, rows = results()
    c.rotation.tap(rows[GUEST])
    w.wait_page(GUEST, GROUP, "Adult", "Editează persoana")
    c.capture("guest", HEIGHT)
    c.back()
    results()
    c.back()
    w.more()
    require(audit(owner, base, expected, routes) == initial, "Căutarea a modificat datele.")
    c.note("verified", results=3, empty=0, cleared=True, unchanged=True)
    c.click("Schimbă evenimentul")
    w.wait_page("Evenimentele mele", c.TITLE)
    c.click("Deconectare")
    runner.login.welcome()
    runner.login.qa.no_saved_session()


if __name__ == "__main__":
    if len(sys.argv) != 2:
        raise SystemExit("android-search-multi.py OUTPUT")
    c.target = Path(sys.argv[1])
    c.target.mkdir(parents=True, exist_ok=False)
    signal.signal(signal.SIGTERM, lambda *_: sys.exit(143))
    try:
        runner.run(exercise, HEIGHT)
        print("PASS M055 · trei rezultate, destinații, căutare fără rezultat și ștergere")
    except (Exception, SystemExit) as exc:
        frames = [f.lineno for f in traceback.extract_tb(exc.__traceback__)]
        c.note("failure", error=type(exc).__name__, lines=frames)
        print("FAIL search-multi", c.stage, type(exc).__name__, frames)
        sys.exit(1)
    finally:
        (c.target / "audit.json").write_text(json.dumps(c.diagnostics, ensure_ascii=False, indent=2))
