#!/usr/bin/env python3
"""M103. Private check-in with a short-lived group code, manual lookup and API readback."""
from datetime import datetime, timedelta, timezone
from http.client import HTTPConnection
from importlib.util import module_from_spec, spec_from_file_location
from pathlib import Path
from urllib.request import Request
from uuid import UUID, uuid4
import json
import re
import signal
import subprocess
import sys
import traceback

sys.dont_write_bytecode = True


def load(name):
    spec = spec_from_file_location(name, Path(__file__).with_name(name + ".py"))
    module = module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


runner = load("android-budget-flow")
guest = load("android-guest-flow")
c, w, qa, require = runner.c, runner.w, runner.qa, runner.require
# Select the dated two-person guest fixture independently of the display height.
guest.c, guest.workspace, guest.qa, guest.rotation, guest.HEIGHT = c, w, qa, c.rotation, 1056
guest.GROUP = "Familia Pop"
guest.NAMES = ("Ioana Pop", "Mihai Pop")
HEIGHT = 1055
SESSIONS = "/check-in/sessions"
SESSION = "Intrare Forum"
ONLINE = "Verifică un cod de acces"
MANUAL = "Înregistrează sosirea"
FIRST, SECOND = guest.NAMES


def confirm_guests(link, household, members):
    data = guest.public_read(link, "invitation")
    event, = data["events"]
    bootstrap = guest.public_read(link, "rsvp/bootstrap")
    require(event["title"] == w.SESSION and event["rsvpEnabled"] and bootstrap["household"]["id"] == household
            and {x["id"] for x in bootstrap["household"]["members"]} == set(members)
            and not bootstrap["rsvp"]["submissionId"], "Grup sau eveniment neașteptat.")
    event_id = str(UUID(event["id"]))
    payload = dict(token=link.split("?token=", 1)[1], version=bootstrap["rsvp"]["version"],
                   idempotencyKey=str(uuid4()), members=[dict(guestId=member, events=[
                       dict(eventId=event_id, attendance="CONFIRMED")]) for member in members])
    # Isolated local connection, no organizer cookie or redirect.
    host, port = c.rotation.API
    require(host == "127.0.0.1" and port != 4000, "API privată neidentificată.")
    connection = HTTPConnection(host, port, timeout=16)
    try:
        connection.request("PUT", "/api/v1/guest/rsvp", json.dumps(payload).encode(),
                           {"Content-Type": "application/json"})
        response = connection.getresponse()
        require(response.status == 200 and json.load(response)["version"] == payload["version"] + 1,
                "Prezența participanților sintetici nu este confirmată.")
    finally:
        connection.close()
    return event_id


def enter():
    w.restore()
    w.enter_more()
    c.click("Instrumente și coordonare")
    w.wait_page("Organizare", c.TITLE)
    c.click("Prezență")
    w.wait_page("Prezență", SESSION)
    c.click(SESSION)


def validate_online(token, arrived):
    c.click(ONLINE)
    w.wait_page("Prezență", SESSION, f"{arrived} din 2", "Cod de acces", "Verifică accesul")
    field = c.controls("Cod de acces", editor=True)
    require(field.get("password") == "true" and re.fullmatch(r"wdc_[a-f0-9]{32}_[A-Za-z0-9_-]{43}", token),
            "Câmp neprotejat sau cod sintetic neașteptat.")
    c.rotation.tap(field)
    # Follow android-local.type_at with the restricted character set for the QA code.
    # No clipboard, screenshot, command-line argument on the host or logged response.
    subprocess.run(["adb", "-s", c.local.SERIAL, "shell", "-T", "sh"], check=True, timeout=15,
                   input=f"input text {token}\n".encode(), stderr=subprocess.DEVNULL, stdout=subprocess.DEVNULL)
    c.click("Verifică accesul")


def manual(name, outcome, total, search=False):
    c.click(MANUAL)
    form = w.wait_page("Sosire", SESSION, "Selectați · 0/20", "Verifică selecția")
    if search:
        search_label, = [n.get("text") for n in form if n.get("text", "").startswith("Caută persoana")]
        c.fill(search_label, name.split()[0])
        c.click("Caută")
        nodes = w.wait_page("Sosire", "Șterge căutarea", prefix=name + " · ")
        require(not any(n.get("text", "").startswith(FIRST + " · ") for n in nodes), "Filtrare incorectă.")
    else:
        nodes = w.wait_page("Sosire", SESSION, prefix=name + " · ")
    control, = [n for n in nodes if n.get("class") == "android.widget.CheckBox"
                and n.get("text", "").startswith(name + " · ") and n.get("checked") == "false"]
    label = control.get("text")
    c.click(label)
    c.screen("Selectați · 1/20")
    if search:
        c.capture("M103-manual", HEIGHT)
    c.click("Verifică selecția")
    w.wait_page("Sosire", label, "Motivul înregistrării manuale", "Confirmă · 1")
    c.fill("Motivul înregistrării manuale", "ControlLocal")
    c.click("Confirmă · 1")
    w.wait_page(SESSION, label + " · " + outcome, f"{total} din 2")


def exercise(owner):
    c.sign_in()
    base, household, members, _, _, link = guest.fixture(owner)
    grants = runner.test_plan(owner, base, "PRO")
    require({"check_in.read", "check_in.manage_sessions", "check_in.write", "guest.read"} <= grants,
            "Drepturi incomplete pentru prezență.")
    event = confirm_guests(link, household, members)

    def get(path):
        return qa.api._request(owner, base + path)

    def post(path, body):
        request = Request(qa.api._BASE + base + path, method="POST", data=json.dumps(body).encode(),
                          headers={"Content-Type": "application/json", "Idempotency-Key": str(uuid4()),
                                   "X-CSRF-Token": qa.workspace.csrf(owner)})
        with owner.open(request, timeout=16) as response:
            require(response.status in (200, 201), "Cerere locală respinsă.")
            return json.load(response)["data"]

    now = datetime.now(timezone.utc)

    def stamp(minutes):
        return (now + timedelta(minutes=minutes)).strftime("%Y-%m-%dT%H:%M:%SZ")

    require(not get(SESSIONS)["items"], "Sesiune preexistentă.")
    created = post(SESSIONS, dict(weddingEventId=event, name=SESSION, opensAt=stamp(-5), closesAt=stamp(30),
                                  allowHouseholdCheckIn=True, allowManualLookup=True, allowOffline=False))
    path = SESSIONS + "/" + str(UUID(created["id"]))
    require(created["status"] == "DRAFT" and created["workspaceId"] == base.split("/")[-1]
            and created["weddingEventId"] == event, "Sesiune greșită.")

    def audit(present, left=0):
        counts = get(path + "/attendance")
        row, = counts["byEvent"]
        require(row["eventId"] == event and row["expected"] == counts["expectedGuests"] == 2
                and row["checkedIn"] == counts["checkedInGuests"] == present
                and counts["checkedOutGuests"] == left and counts["notArrivedGuests"] == 2 - present - left
                and counts["householdsArrived"] == int(present > 0) and counts["deniedGuests"] == 0,
                "Totaluri greșite sau sosire dublată.")
        c.note("verified", present=present, left=left)
        return counts

    def transition(action, status, next_button):
        version = get(path)["version"]
        c.click(action)
        c.dialog_button("Confirmă")
        w.wait_page(SESSION)
        c.controls(next_button)
        row = get(path)
        require(row["status"] == status and row["version"] == version + 1, "Tranziție incorectă.")

    c.step("M103 pregătire și deschidere")
    enter()
    w.wait_page(SESSION, "0 din 2", "Pregătește sesiunea")
    audit(0)
    transition("Pregătește sesiunea", "READY", "Deschide sesiunea")
    transition("Deschide sesiunea", "OPEN", ONLINE)
    issued = post(path + "/credentials", dict(credentialType="HOUSEHOLD", householdId=household, expiresAt=stamp(15)))
    revoke = "/check-in/credentials/" + str(UUID(issued["id"])) + "/revoke"
    try:
        require(issued["status"] == "ACTIVE" and issued["weddingEventId"] == event
                and issued["householdId"] == household and not issued["guestId"], "Cod emis altui grup.")
        token = issued["token"]

        def states(first, second, status="USED"):
            check = post(path + "/validate", {"token": token})
            require(check["credentialStatus"] == status and check["household"]["id"] == household
                    and {g["id"]: g["checkInStatus"] for g in check["guests"]} == dict(zip(members, (first, second)))
                    and all(g["eligible"] and g["attendanceStatus"] == "CONFIRMED" for g in check["guests"]),
                    "Starea persoanelor nu corespunde.")

        c.step("M103 selecție online, anulare și sosire individuală")
        validate_online(token, 0)
        first = FIRST + " · Nesosit"
        second = SECOND + " · Nesosit"
        w.wait_page("Prezență", first, second, guest.GROUP)
        c.click(first)
        c.click(second)
        c.controls("Confirmă 2 sosiri")
        c.capture("M103", HEIGHT)
        c.click("Confirmă 2 sosiri")
        c.screen("Confirmi sosirea?")
        c.dialog_button("Anulează")
        audit(0)
        states("NOT_CHECKED_IN", "NOT_CHECKED_IN", "ACTIVE")
        c.click(second)
        c.click("Confirmă sosirea")
        c.dialog_button("Confirmă")
        w.wait_page(SESSION, FIRST + " · Sosire înregistrată", "1 din 2")
        audit(1)
        states("CHECKED_IN", "NOT_CHECKED_IN")

        c.step("M103 duplicat manual și sosire prin căutare")
        manual(FIRST, "Deja înregistrat", 1)
        audit(1)
        states("CHECKED_IN", "NOT_CHECKED_IN")
        c.capture("M103-duplicate", HEIGHT)
        manual(SECOND, "Sosire înregistrată", 2, search=True)
        audit(2)
        states("CHECKED_IN", "CHECKED_IN")

        c.step("M103 plecare online după validarea repetată a codului")
        validate_online(token, 2)
        w.wait_page("Prezență", FIRST + " · Prezent", SECOND + " · Prezent")
        c.click(FIRST + " · Prezent")
        c.click("Confirmă plecarea")
        c.screen("Confirmi plecarea?")
        c.dialog_button("Confirmă")
        w.wait_page(SESSION, FIRST + " · Plecare înregistrată", "1 din 2")
        saved = audit(1, 1)
        states("CHECKED_OUT", "CHECKED_IN")
    finally:
        require(post(revoke, {})["status"] == "REVOKED", "Codul temporar nu a fost revocat.")

    c.step("M103 cod revocat, închidere și recitire")
    validate_online(token, 1)
    c.screen("Codul a fost revocat.")
    c.dialog_button("Am înțeles")
    form = w.wait_page("Prezență", SESSION, "Verifică accesul")
    back, = [n for n in form if n.get("content-desc") == "Înapoi"]
    c.rotation.tap(back)
    w.wait_page(SESSION, "1 din 2")
    transition("Închide sesiunea", "CLOSED", "Arhivează sesiunea")
    enter()
    nodes = w.wait_page(SESSION, "1 din 2", "Arhivează sesiunea", "Reîncarcă")
    require(not any(n.get("text") in (MANUAL, ONLINE, "Înregistrează plecarea") for n in nodes)
            and get(path)["status"] == "CLOSED" and audit(1, 1) == saved
            and not get("/campaigns")["items"] and not get("/event-day/plans")["items"],
            "Acțiuni active după închidere sau efecte neașteptate.")
    c.capture("M103-closed", HEIGHT)
    w.restore()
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
        print("PASS prezență online și manuală, duplicat, plecare, revocare și închidere.")
    except (Exception, SystemExit) as exc:
        frames = [f.lineno for f in traceback.extract_tb(exc.__traceback__)]
        c.note("failure", error=type(exc).__name__, lines=frames)
        print("FAIL prezență", c.stage, type(exc).__name__, frames)
        sys.exit(1)
    finally:
        (c.target / "audit.json").write_text(json.dumps(c.diagnostics, ensure_ascii=False, indent=2))
