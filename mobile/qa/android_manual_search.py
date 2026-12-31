"""M049 și M055 · termen și căutare în evenimentul existent, de la Acasă la Acasă."""
from datetime import datetime
import re
from uuid import UUID
from zoneinfo import ZoneInfo

import android_event_task as task
from android_event_setup import MONTHS


FIELD = "Caută în eveniment"
CLEAR = "Șterge căutarea"
SESSION = "AtelierAudio"


def _deadline(c, w, read, boot, completed):
    c.step("M049 · termenul sarcinii încheiate, separat de sarcinile rămase")
    key = str(UUID(completed["id"]))
    marker = "Termen: " + c.TASK
    zone = ZoneInfo(boot["workspace"]["timezone"])
    due = datetime.fromisoformat(completed["dueAt"].replace("Z", "+00:00")).astimezone(zone)
    date = f"{due.day} {MONTHS[due.month - 1]} {due.year}"
    clock = due.strftime("%H:%M")
    dashboard = read("/dashboard")
    plan = dashboard["planning"]
    c.require(plan["totalTasks"] == plan["completedTasks"] == 1 and plan["progressPercent"] == 100
              and plan["dueThisWeek"] == plan["overdueTasks"] == 0
              and not dashboard["urgentTasks"] and (dashboard.get("nextBestAction") or {}).get("taskId") != key,
              "M049 — sarcina finalizată mai apare între sarcinile de făcut.")

    def deadlines(items):
        return [row for row in items if row["sourceType"] == "task_due" and row["sourceId"] == key]

    projection, = deadlines(read("/calendar-events")["items"])
    upcoming = deadlines(dashboard["upcomingDates"])
    c.require(projection["title"] == marker and projection["version"] == completed["version"]
              and projection["startAt"] == completed["dueAt"] and projection["timezone"] == zone.key
              and projection["editable"] is False and clock == "10:00"
              and (upcoming == [projection] or (not upcoming and due <= datetime.now(zone))),
              "M049 — termenul, ora sau versiunea din calendar nu corespund.")
    home = w.wait_page(c.TITLE, "PLANUL TĂU")
    counters = [n.get("text") for n in home if n.get("text", "").startswith("Următoarele 7 zile · ")]
    c.require(not counters or (len(counters) == 1 and counters[0].startswith("Următoarele 7 zile · 0 ")),
              "M049 — contorul afișat contrazice sumarul evenimentului.")
    cards = [n for n in home if n.get("clickable") == "true"
             and any(child.get("text") == marker for child in n.iter("node"))]
    c.require(len(cards) <= 1 and (cards or not upcoming), "M049 — termen absent sau duplicat pe Acasă.")
    if cards:
        card, = cards
        task._target(c, card)
        c.require(card.get("enabled") == "true" and any(n.get("text") == f"{date} · {clock}"
                  for n in card.iter("node")), "M049 — data sau ora de pe card este incorectă.")
        c.rotation.tap(card)
    else:
        # A past deadline is absent from upcomingDates but remains in the calendar.
        c.click("Calendar")
        nodes = w.wait_page("Calendar", "Azi")
        if not any(n.get("content-desc") == "Alege o dată · " + date for n in nodes):
            # A run crossing local midnight may also have crossed a Monday.
            if not any(n.get("content-desc", "").endswith(", " + date) for n in nodes):
                arrow, = [n for n in nodes if n.get("content-desc") == "Săptămâna anterioară"]
                task._target(c, arrow)
                c.rotation.tap(arrow)
                nodes = w.wait_page("Calendar", "Azi", marker)
            day, = [n for n in nodes if n.get("content-desc", "").endswith(", " + date)]
            task._target(c, day)
            c.rotation.tap(day)

    nodes = w.wait_page("Calendar", "Azi", marker)
    c.require(any(n.get("selected") == "true" and n.get("content-desc", "").endswith(", " + date)
                  for n in nodes), "M052 — termen deschis în altă zi.")
    # The activity and the task can start at the very same time.
    row, = [n for n in nodes if n.get("clickable") == n.get("enabled") == "true"
            and {marker, clock} <= {child.get("text") for child in n.iter("node")}]
    task._target(c, row)
    c.require(not any(re.search(r"@|://|token=", n.get(k, ""), re.I) for n in nodes
                      for k in ("text", "content-desc", "hint")), "M052 — captură oprită.")
    c.capture("M052-completed")
    c.rotation.tap(row)
    task._detail(c, w, completed=True)
    c.back()
    w.wait_page("Calendar", "Azi", marker)
    c.back()
    if not cards and "timeline.read" in boot["membership"]["capabilities"]:
        w.wait_page("Plan", c.TITLE)
        c.back()
    w.home()
    c.note("home-completed-deadline", dueThisWeek=plan["dueThisWeek"], counterVisible=bool(counters),
           viaCard=bool(cards), calendarVersion=projection["version"], completed=True, home=True)


def _matches(read, query, expected):
    # Published vendor profiles can be returned even for a brand-new workspace.
    # Never log, return or persist the provider's raw results.
    items = read("/search?q=" + query)["items"]
    return len(items) == len(expected) and {
        (row["type"], row["id"], row["title"], row["subtitle"], row["href"]) for row in items
    } == expected


def _results(c, w, query, include_event):
    groups = [("SARCINI", c.TASK, "Finalizată")]
    if include_event:
        groups.append(("PLAN ȘI CALENDAR", SESSION, "Întâlnire"))
    labels = [label for group in groups for label in group]
    nodes = w.wait_page("Căutare", *labels)
    field, = c.rotation.fields(nodes)
    clear, = [node for node in nodes if node.get("content-desc") == CLEAR]
    c.require(field.get("text") == query and clear.get("enabled") == clear.get("clickable") == "true",
              "M055 — căutarea activă nu corespunde.")
    task._target(c, clear)
    # Only the two synthetic resource rows and the known search controls can appear.
    allowed = {"", "Înapoi", "Căutare", FIELD, CLEAR, "×", query, *labels}
    c.require(all(node.get(key, "").strip() in allowed for node in nodes
                  for key in ("text", "content-desc", "hint")), "M055 — conținut neprevăzut. Captură oprită.")
    visible = [node.get("text") for node in nodes if node.get("class") == "android.widget.TextView"
               and node.get("text") in labels]
    c.require(visible == labels, "M055 — ordine, grupare sau număr de rezultate incorect.")
    rows = {}
    for _, title, subtitle in groups:
        row, = [node for node in nodes if node.get("clickable") == node.get("enabled") == "true"
                and [child.get("text") for child in node.iter("node") if child.get("text")] == [title, subtitle]]
        task._target(c, row)
        rows[title] = row
    return rows, clear


def _empty(c, w):
    nodes = w.wait_page("Căutare", FIELD, "Caută")
    field, = c.rotation.fields(nodes)
    c.require(not field.get("text") and field.get("enabled") == field.get("focusable") == "true",
              "M055 — câmpul nu a revenit gol și disponibil.")
    task._button(c, nodes, "Caută")
    allowed = {"", "Înapoi", "Căutare", FIELD, "Caută"}
    c.require(all(n.get(k, "").strip() in allowed for n in nodes for k in ("text", "content-desc", "hint")),
              "M055 — termen, rezultate sau comenzi rămase în lista goală.")


def check(c, w, read, completed, appointment, kind):
    """Call after M049-restored. No new accounts, services or writes."""
    host, port = c.rotation.API
    c.require(c is w.tour and c.qa is w.qa and c.local.PKG == "ro.sarbato.mobile.localqa"
              and c.local.SERIAL == "emulator-5580" and c.rotation._verified_height == 1055
              and host == "127.0.0.1" and port != 4000 and c.qa.api._BASE == f"http://{host}:{port}/api/v1"
              and re.fullmatch(r"Eveniment[0-9a-f]{8}", c.TITLE)
              and completed["title"] == c.TASK == "VerificaLocul" and completed["status"] == "completed"
              and appointment["sourceType"] == "native_event" and appointment["title"] == SESSION
              and appointment["location"] == "SalaNord", "M055 — profil sau date sintetice incorecte.")
    boot = read("/bootstrap")
    member = boot["membership"]
    c.require(kind in {"private_party", "other"} and boot["workspace"]["eventType"] == kind
              and boot["workspace"]["title"] == c.TITLE
              and boot["workspace"]["status"] == "active" and member["roleTemplate"] == "couple_owner"
              and {"planning.read", "task.read", "calendar.read"} <= set(member["capabilities"]),
              "M055 — eveniment sau acces incorect.")
    task_id = str(UUID(completed["id"]))
    event_id = str(UUID(appointment["id"]))
    expected = {("task", task_id, c.TASK, "completed", "/plan?task=" + task_id),
                ("calendar_event", event_id, SESSION, "meeting", "/calendar?event=" + event_id)}

    def unchanged():
        current = read("/tasks/" + task_id)
        c.require(all(current[k] == completed[k] for k in ("id", "status", "completedAt", "dueAt", "version"))
                  and read("/tasks")["items"] == [completed] and read("/calendar-events/" + event_id) == appointment,
                  "M049/M055 — sarcina sau activitatea s-a schimbat.")
        return current["version"]

    unchanged()
    _deadline(c, w, read, boot, completed)
    c.note("home-deadline-readback", version=unchanged())
    c.step("M055 · căutare după repornire · " + kind)
    query = "er"  # Common to VerificaLocul and AtelierAudio.
    if not _matches(read, query, expected):
        query = c.TASK
        expected = {row for row in expected if row[0] == "task"}
    include_event = len(expected) == 2

    def safe_query():
        c.require(_matches(read, query, expected), "M055 — rezultate neautorizate pentru probă.")

    w.enter_more(c.TITLE, FIELD)
    c.click(FIELD)
    _empty(c, w)
    c.fill(FIELD, query)
    safe_query()
    c.click("Caută")
    rows, _ = _results(c, w, query, include_event)
    c.capture("M055")
    c.note("manual-search", sources=len(expected), calendar=include_event, syntheticOnly=True)
    # The fallback query equals the task's title. Tap only the checked result row.
    c.rotation.tap(rows[c.TASK])
    task._detail(c, w, completed=True)
    safe_query()
    c.back()
    rows, clear = _results(c, w, query, include_event)
    if include_event:
        c.rotation.tap(rows[SESSION])
        detail = w.wait_page("Activitate", c.TITLE, SESSION, "SalaNord", "Editează activitatea")
        c.require(any(n.get("text", "").endswith(" · 10:00 · " + appointment["timezone"]) for n in detail)
                  and any(n.get("text", "").startswith("Sfârșit · ") and n.get("text", "").endswith(" · 11:00")
                          for n in detail), "M055 — oră sau fus orar diferit.")
        safe_query()
        c.back()
        _, clear = _results(c, w, query, include_event)
    c.step("M055 · editarea și refacerea termenului nu readuc rezultatele vechi")
    field, = c.rotation.fields(c.rotation.snapshot())
    c.rotation.tap(field)
    c.local.shell("input", "keyevent", "KEYCODE_MOVE_END", "KEYCODE_1", "KEYCODE_DEL")
    nodes = w.wait_page("Căutare", "Caută")
    field, = c.rotation.fields(nodes)
    c.require(field.get("text") == query and not any(n.get("text") in
              ("SARCINI", "PLAN ȘI CALENDAR", SESSION, "Finalizată", "Întâlnire") for n in nodes),
              "M055 — rezultate vechi după editare.")
    c.note("manual-search-edit", resubmitted=False, results=0)
    safe_query()
    c.click("Caută")
    _, clear = _results(c, w, query, include_event)
    c.step("M055 · ștergere după detaliu și redeschidere din Mai mult")
    c.rotation.tap(clear)
    _empty(c, w)
    c.back()
    w.more(c.TITLE, FIELD)
    c.click(FIELD)
    _empty(c, w)
    c.capture("M055-reopened-empty")
    c.note("manual-search-cleared", reopened=True, results=0)
    c.back()
    w.more(c.TITLE, FIELD)
    c.back()
    w.home()
    c.note("manual-search-return", task=True, calendar=include_event, home=True, unchanged=True, version=unchanged())
