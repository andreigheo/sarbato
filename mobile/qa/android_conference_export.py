"""M108 on the active private conference. Called by the localQa journey only."""
from datetime import datetime, timedelta, timezone
from importlib.util import module_from_spec, spec_from_file_location
from pathlib import Path
from types import SimpleNamespace
from urllib.request import Request
from uuid import UUID, uuid4
import json
import re
from android_conference_closing import open_row


def verify_sources(c, get, initial):
    """Compare every stored field. The run-of-show endpoint also returns the read time."""
    for path, before in initial.items():
        after = get(path)
        if path.endswith("/run-of-show"):
            before, after = dict(before), dict(after)
            clocks = [datetime.strptime(r.pop("serverTime"), "%Y-%m-%dT%H:%M:%S.%fZ")
                      for r in (before, after)]
            c.require(clocks[1] >= clocks[0], "Ora citirii programului a mers înapoi.")
            label = "moments"
        elif path.endswith("/attendance"):
            label = "attendance"
        else:
            label = "plan" if path.startswith("/event-day/plans/") else "session"
        c.note("report-source", source=label, unchanged=before == after)
        c.require(before == after, "Date modificate după export · " + label)


def _reports(c, w, owner, base):
    # Bind the existing report checks to this runner, including its private
    # API, verified AVD, screen height, output directory and redacted journal.
    spec = spec_from_file_location("conference_reports", Path(__file__).with_name("android-day-reports.py"))
    reports = module_from_spec(spec)
    spec.loader.exec_module(reports)
    reports.c = reports.docs.c = c
    reports.qa = c.qa
    # Only use the two-item programme fixture. Its attendance fixture would
    # create two more guests. The main session was named by Android setup.
    reports.MODES = ("program",)
    reports.w = SimpleNamespace(SESSION=c.TITLE)
    expected, _, initial = reports.seed(owner, base)
    reports.w = w
    return reports, expected, initial


def _attendance(c, owner, base, reports, plan, guest_id, get):
    def post(path, version=None, **data):
        headers = {"Content-Type": "application/json", "X-CSRF-Token": c.qa.workspace.csrf(owner)}
        if version is None:
            headers["Idempotency-Key"] = str(uuid4())
        else:
            headers["If-Match"] = str(version)
        req = Request(c.qa.api._BASE + base + path, method="POST", headers=headers, data=json.dumps(data).encode())
        with owner.open(req, timeout=16) as response:
            c.require(response.status in (200, 201), "Prezența locală nu a fost confirmată.")
            return json.load(response)["data"]

    now = datetime.now(timezone.utc)
    session = post(reports.SESSIONS, weddingEventId=plan["weddingEventId"], planId=plan["id"],
                   name=reports.SESSION, allowManualLookup=True, allowOffline=False,
                   opensAt=(now - timedelta(minutes=5)).strftime("%Y-%m-%dT%H:%M:%SZ"),
                   closesAt=(now + timedelta(minutes=30)).strftime("%Y-%m-%dT%H:%M:%SZ"))
    path = reports.SESSIONS + "/" + str(UUID(session["id"]))
    c.require(session["workspaceId"] == plan["workspaceId"] and session["planId"] == plan["id"]
              and session["weddingEventId"] == plan["weddingEventId"], "Altă sesiune de prezență.")
    for transition in ("MARK_READY", "OPEN"):
        session = post(path + "/transitions", session["version"], transition=transition)
    # The sole participant has no RSVP. Use the owner's authorized manual
    # admission instead of creating an invitation, response or QR credential.
    start = datetime.now(timezone.utc) - timedelta(seconds=5)
    arrival = post(path + "/check-ins", commandId=str(uuid4()), guestIds=[guest_id],
                   override=True, overrideReason=reports.SECRET)
    end = datetime.now(timezone.utc) + timedelta(seconds=5)
    result, = arrival["results"]
    c.require(result["guestId"] == guest_id and result["outcome"] == "ACCEPTED"
              and result["status"] == "CHECKED_IN", "Sosirea nu corespunde participantei.")
    closed = post(path + "/transitions", get(path)["version"], transition="CLOSE")
    attendance = get(path + "/attendance")
    c.require(closed["status"] == "CLOSED" and attendance["expectedGuests"] == 0
              and attendance["checkedInGuests"] == 1 and attendance["checkedOutGuests"] == 0
              and attendance["deniedGuests"] == 0, "Totaluri incorecte la închiderea sesiunii.")
    return (start, end), {path: get(path), path + "/attendance": attendance}


def _export(c, reports, kind, expected, window):
    label, ext = reports.TYPES[kind]
    source = reports.PLAN if kind == "program" else reports.SESSION
    c.step("M108 · " + label + " · generare și verificare " + ext.upper())
    # Restore re-reads the active workspace and its test-plan capabilities.
    w = reports.w
    w.restore()
    w.enter_more(c.TITLE, "După eveniment")
    c.click("După eveniment")
    nodes = w.wait_page("După eveniment", c.TITLE)
    open_row(c, nodes, "Arhivă")
    w.wait_page("Arhivă", c.TITLE)
    c.click("Exportă programul și rapoartele")
    nodes = w.wait_page("Rapoarte", "Format · Excel", source)
    if kind == "program":
        c.inspect_controls(("Program",), nodes)
        c.capture("M108-conference-reports")
        c.click("Format · Excel")
        c.click("CSV")
        c.screen("Format · CSV", "Button")
    c.click(label)
    dialog = c.screen("Generezi raportul?")
    prompt, = [n.get("text", "") for n in dialog if n.get("text", "").startswith(source)]
    c.require(f"{label} · {ext.upper()}" in prompt.splitlines() and reports.NOTICE[kind] in prompt
              and "Salvează fișierul într-un loc sigur." in prompt, "Confirmare de export incompletă.")
    c.dialog_button("Generează")
    reports.ready(kind, len(expected))
    c.capture("M108-conference-" + kind)
    # This helper reads only its uniquely named download and removes it
    # before parsing, including on errors. No DocumentsUI screenshots.
    reports.inspect(reports.download(label, ext), kind, expected, window)


def check(c, w, owner, base):
    """Start and finish at Home. Requires a dated private PRO conference."""
    host, port = c.rotation.API
    c.require(host == "127.0.0.1" and port != 4000 and c.qa.api._BASE == f"http://{host}:{port}/api/v1"
              and c.local.PKG == "ro.sarbato.mobile.localqa" and c.local.SERIAL == "emulator-5580"
              and c.rotation._verified_height == 1055 and re.fullmatch("Forum[0-9a-f]{8}", c.TITLE)
              and re.fullmatch(r"a[0-9a-f]{6}@qa\.test", c.local.EMAIL), "Mediu privat neconfirmat.")
    c.step("M108 · conferință privată, două momente și o sosire fără invitație")
    w.home()
    event, = c.qa.api._request(owner, "/workspaces")
    c.require(event["role"] == "couple_owner" and event["status"] == "active"
              and event["eventType"] == "conference" and event["title"] == c.TITLE
              and base == "/workspaces/" + str(UUID(event["id"])), "Conferință neidentificată.")

    def get(path):
        return c.qa.api._request(owner, base + path)

    bootstrap = get("/bootstrap")
    grants = set(bootstrap["membership"]["capabilities"])
    c.require(bootstrap["workspace"]["id"] == event["id"] and bootstrap["workspace"]["eventDate"]
              and bootstrap["subscription"]["plan"] == "PRO"
              and {"wedding_day.read", "wedding_day.write", "check_in.read", "check_in.manage_sessions",
                   "check_in.write", "check_in.override"} <= grants, "Dată sau permisiuni de test lipsă.")
    guests = get("/guests")
    guest, = guests["items"]
    guest_path = "/guests/" + str(UUID(guest["id"]))
    person = get(guest_path)
    tasks = get("/tasks")["items"]
    c.require(guests["summary"]["totalGuests"] == guests["summary"]["totalHouseholds"] == 1
              and guests["summary"]["rsvp"]["noResponse"] == 1
              and person["workspaceId"] == event["id"] and person["status"] == "active"
              and person["firstName"] + " " + person["lastName"] == c.PERSON == "Ioana Pop"
              and not person["email"] and not person["communication"]
              and any(t["title"] == c.TASK and t["status"] == "completed" for t in tasks),
              "Participantă sau sarcină diferită.")
    w.assert_empty(owner, base)
    reports, expected, initial = _reports(c, w, owner, base)
    plan, = initial.values()
    c.require(plan["workspaceId"] == event["id"] and plan["name"] == reports.PLAN
              and len(expected["program"]) == 2, "Program de test diferit.")
    moments = reports.PLANS + "/" + str(UUID(plan["id"])) + "/run-of-show"
    initial[moments] = get(moments)
    c.require(len(initial[moments]["items"]) == 2, "Momentele programului lipsesc.")
    window, attendance = _attendance(c, owner, base, reports, plan, person["id"], get)
    initial.update(attendance)
    expected["attendance"] = [dict(guest=c.PERSON, status="CHECKED_IN", source="MANUAL",
                                   checked_in_at=None, checked_out_at="", station_id="")]
    for kind in ("program", "attendance"):
        _export(c, reports, kind, expected[kind], window)
    c.step("M108 · recitirea surselor după ambele descărcări")
    verify_sources(c, get, initial)
    c.require(get("/guests") == guests and get(guest_path) == person and get("/tasks")["items"] == tasks,
              "Participanții sau sarcinile s-au schimbat.")
    w.assert_empty(owner, base)
    c.note("conference-reports", program=2, attendance=1, invited=0, sources_unchanged=True)
    w.restore()
    return initial
