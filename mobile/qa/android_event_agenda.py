"""M054 · o activitate în calendarul evenimentului curent, fără memento sau distribuire."""
from datetime import datetime
from zoneinfo import ZoneInfo

from android_event_setup import LABELS, MONTHS


def add(c, w, kind, owner, base, day):
    """Start and finish at Home. Return the complete persisted calendar event."""
    c.step("M054 · activitate manuală · " + kind)
    w.home()
    agenda = c.qa.recheck.load("android-agenda-flow")
    # Bind the agenda helpers to this tour's account, app and private API.
    agenda.c, agenda.w, agenda.qa = c, w, c.qa
    boot = c.qa.api._request(owner, base + "/bootstrap")
    event, member = boot["workspace"], boot["membership"]
    c.require(kind in LABELS and event["eventType"] == kind and event["title"] == c.TITLE
              and base == "/workspaces/" + event["id"] and event["status"] == "active"
              and event["eventDate"] == day and member["roleTemplate"] == "couple_owner"
              and {"calendar.read", "calendar.write"} <= set(member["capabilities"]),
              "M054 — eveniment, dată sau acces incorect.")
    c.require(not agenda.native_rows(owner, base), "M054 — activitate manuală preexistentă.")
    zone = ZoneInfo(event["timezone"])
    start = datetime.fromisoformat(day).replace(hour=10, tzinfo=zone)
    date_label = f"Alege o dată · {start.day} {MONTHS[start.month - 1]} {start.year}"
    header = c.TITLE + " · " + zone.key

    def open_program():
        c.click("Programul zilei")
        nodes = w.wait_page("Programul zilei", header)
        c.require(any(n.get("content-desc") == date_label for n in nodes), "M054 — altă zi selectată.")
        return nodes

    def verify_row():
        _, nodes = agenda.program_entry()
        row, = [n for n in nodes if n.get("clickable") == n.get("enabled") == "true"
                and any(v.get("text") == agenda.SESSION for v in n.iter("node"))]
        labels = {" ".join(v.get("text", "").split()) for v in row.iter("node")}
        c.require({agenda.SLOT, agenda.PLACE} <= labels and any(n.get("text") == header for n in nodes),
                  "M054 — intervalul sau locul aparțin altei activități.")
        return row

    # The main moment from onboarding can already occupy the day. The header
    # action is available whether the timeline is empty or populated.
    nodes = open_program()
    create, = [n for n in nodes if n.get("content-desc") == "Adaugă în program"]
    c.require(create.get("clickable") == create.get("enabled") == "true", "M054 — adăugare indisponibilă.")
    c.rotation.tap(create)
    w.wait_page("Activitate nouă", c.TITLE, "Fus orar · " + zone.key)
    c.fill("Titlu", agenda.SESSION)
    c.fill("Loc", agenda.PLACE)
    agenda.date_and_time("Început")
    agenda.date_and_time("Sfârșit")
    reminder = c.controls("Memento în minute înainte de început, opțional", editor=True)
    c.require(not reminder.get("text"), "M054 — memento precompletat.")
    c.click("Salvează activitatea")
    verify_row()
    c.capture("M054")
    key, version = agenda.read_activity(owner, base, start, False)
    route = base + "/calendar-events/" + key
    saved = c.qa.api._request(owner, route)
    c.require(saved["version"] == version and saved["reminderMinutes"] is None
              and saved["ownerMembershipId"] is None and not saved["meetingUrl"],
              "M054 — versiune, memento, responsabil sau adresă neașteptată.")

    c.step("M054 · recitire după repornire · " + kind)
    w.restore()
    open_program()
    row = verify_row()
    c.capture("M054-restored")
    c.rotation.tap(row)
    detail = w.wait_page("Activitate", c.TITLE, agenda.SESSION, agenda.PLACE, "Editează activitatea")
    texts = [n.get("text", "") for n in detail]
    c.require(any(t.endswith(" · 10:00 · " + zone.key) for t in texts)
              and any(t.startswith("Sfârșit · ") and t.endswith(" · 11:00") for t in texts)
              and not any(t.startswith("Memento · ") for t in texts), "M054 — orar sau memento diferit la revenire.")
    c.capture("M054-detail")
    c.back()
    verify_row()
    c.back()
    if "timeline.read" in member["capabilities"]:
        w.wait_page("Plan", c.TITLE)
        c.back()
    w.home()
    current = c.qa.api._request(owner, route)
    c.require(current == saved and agenda.native_rows(owner, base) == [saved],
              "M054 — activitate schimbată sau duplicată după repornire.")
    c.note("event-agenda", kind=kind, version=version, native=1, restored=True, reminder=False, shared=False)
    return current
