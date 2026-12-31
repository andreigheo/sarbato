#!/usr/bin/env python3
"""M224. Private QA household arrival, cancellation, retry and individual state readback."""
from datetime import datetime, timedelta, timezone
from importlib.util import module_from_spec, spec_from_file_location
from pathlib import Path
from urllib.request import Request
from uuid import UUID, uuid4
import json
import signal
import sys
import traceback

sys.dont_write_bytecode = True
spec = spec_from_file_location("attendance", Path(__file__).with_name("android-attendance-flow.py"))
attendance = module_from_spec(spec)
spec.loader.exec_module(attendance)
runner, guest = attendance.runner, attendance.guest
c, w, qa, require = runner.c, runner.w, runner.qa, runner.require
HEIGHT = 1050
SESSION, SESSIONS = attendance.SESSION, attendance.SESSIONS
CONTEXT = SESSION + " · " + w.SESSION
SEARCH = "Caută persoana sau grupul"
SELECT = "Selectează tot grupul"
REASON = "Motivul înregistrării manuale"
MARK = "Marchează 2 sosiri"


def select_group(search):
    c.click("Sosire grup")
    w.wait_page("Sosiri", CONTEXT, SEARCH, guest.GROUP)
    if search:
        c.fill(SEARCH, "Pop")
        c.click("Caută")
        w.wait_page("Sosiri", CONTEXT, "Șterge căutarea", guest.GROUP)
        require(c.controls(SEARCH, editor=True).get("text") == "Pop", "Căutarea nu a fost păstrată.")
    c.click(guest.GROUP)
    nodes = w.wait_page("Sosiri", CONTEXT, guest.GROUP, SELECT, *guest.NAMES)
    require(sum(node.get("text") == "Participă" for node in nodes) == 2, "Confirmări diferite pentru momentul curent.")
    for control in c.inspect_controls((SELECT, *guest.NAMES), nodes).values():
        require(control.get("checked") == "false", "Selecția unei comenzi anterioare a fost reutilizată.")
    c.click(SELECT)
    for control in c.inspect_controls(guest.NAMES).values():
        require(control.get("checked") == "true", "Selecția nu conține întregul grup.")
    if search:
        c.click(guest.NAMES[1])
        c.controls("Marchează o sosire")
        require(c.controls(SELECT).get("checked") == "false", "Selecție parțială atribuită întregului grup.")
        c.click(guest.NAMES[1])
    c.fill(REASON, "ControlLocal")
    c.controls(MARK)


def confirm_group(cancel=False):
    c.click(MARK)
    nodes = c.screen("Confirmi sosirea?")
    detail, = [node.get("text", "") for node in nodes if node.get("resource-id") == "android:id/message"]
    require(all(label in detail for label in (CONTEXT, guest.GROUP, *guest.NAMES)),
            "Confirmarea nu identifică momentul și persoanele.")
    c.dialog_button("Anulează" if cancel else "Confirmă")
    if cancel:
        c.controls(MARK)
        require(c.controls(REASON, editor=True).get("text") == "ControlLocal" and
                all(node.get("checked") == "true" for node in c.inspect_controls(guest.NAMES).values()),
                "Anularea a șters motivul sau selecția.")


def report(outcome):
    nodes = w.wait_page(SESSION, "2 din 2")
    expected = {name + " · " + outcome for name in guest.NAMES}
    require(any(set(node.get("text", "").splitlines()) == expected for node in nodes),
            "Rezultatul nu acoperă exact ambii participanți.")


def exercise(owner):
    c.sign_in()
    c.step("M224 · două confirmări private pentru același moment")
    base, household, members, _, _, link = guest.fixture(owner)
    grants = runner.test_plan(owner, base, "PRO")
    require({"check_in.read", "check_in.manage_sessions", "check_in.write", "guest.read", "rsvp.read"} <= grants,
            "Permisiuni incomplete.")
    moment = attendance.confirm_guests(link, household, members)

    def get(path):
        return qa.api._request(owner, base + path)

    def post(path, payload):
        request = Request(qa.api._BASE + base + path, method="POST", data=json.dumps(payload).encode(),
                          headers={"Content-Type": "application/json", "Idempotency-Key": str(uuid4()),
                                   "X-CSRF-Token": qa.workspace.csrf(owner)})
        with owner.open(request, timeout=16) as response:
            require(response.status in (200, 201), "Cererea locală a fost respinsă.")
            return json.load(response)["data"]

    now = datetime.now(timezone.utc)

    def stamp(minutes):
        return (now + timedelta(minutes=minutes)).strftime("%Y-%m-%dT%H:%M:%SZ")

    require(not get(SESSIONS)["items"], "Sesiune preexistentă.")
    created = post(SESSIONS, dict(weddingEventId=moment, name=SESSION, opensAt=stamp(-5), closesAt=stamp(30),
                                  allowHouseholdCheckIn=True, allowManualLookup=True, allowOffline=False))
    path = SESSIONS + "/" + str(UUID(created["id"]))
    require(created["status"] == "DRAFT" and created["workspaceId"] == base.split("/")[-1] and
            created["weddingEventId"] == moment and created["allowHouseholdCheckIn"] and
            created["allowManualLookup"] and not created["allowOffline"], "Sesiune greșită.")

    def transition(action, status, marker):
        version = get(path)["version"]
        c.click(action)
        c.dialog_button("Confirmă")
        w.wait_page(SESSION)
        c.controls(marker)
        current = get(path)
        require(current["status"] == status and current["version"] == version + 1, "Tranziție neconfirmată.")

    attendance.enter()
    w.wait_page(SESSION, "0 din 2", "Pregătește sesiunea")
    transition("Pregătește sesiunea", "READY", "Deschide sesiunea")
    transition("Deschide sesiunea", "OPEN", "Sosire grup")
    # Read individual states only through an ephemeral credential in this private API.
    # No credential enters the UI, screenshots, command arguments or audit trail.
    issued = post(path + "/credentials", dict(credentialType="HOUSEHOLD", householdId=household, expiresAt=stamp(15)))
    revoke = "/check-in/credentials/" + str(UUID(issued["id"])) + "/revoke"
    try:
        require(issued["status"] == "ACTIVE" and issued["weddingEventId"] == moment and
                issued["householdId"] == household and not issued["guestId"], "Cod emis altui grup.")

        def audit(present):
            counts = get(path + "/attendance")
            row, = counts["byEvent"]
            require(row["eventId"] == moment and row["title"] == w.SESSION and row["expected"] ==
                    counts["expectedGuests"] == 2 and row["checkedIn"] == counts["checkedInGuests"] == present
                    and counts["checkedOutGuests"] == counts["deniedGuests"] == 0
                    and counts["notArrivedGuests"] == 2 - present and counts["householdsArrived"] == int(present > 0),
                    "Moment incorect, grup separat sau sosire dublată.")
            checked = post(path + "/validate", {"token": issued["token"]})
            status = "CHECKED_IN" if present else "NOT_CHECKED_IN"
            require(checked["credentialStatus"] == "ACTIVE" and checked["household"]["id"] == household
                    and len(checked["guests"]) == 2 and {g["id"] for g in checked["guests"]} == set(members)
                    and all(g["checkInStatus"] == status and g["eligible"] and g["attendanceStatus"] == "CONFIRMED"
                            for g in checked["guests"]), "Stările individuale nu corespund.")
            c.note("verified", present=present, expected=2, individualStates=True)
            return counts

        before = audit(0)
        c.step("M224 · căutare, selecție, anulare fără modificare")
        select_group(True)
        c.capture("M224", HEIGHT)
        confirm_group(cancel=True)
        require(audit(0) == before, "Anularea a modificat prezența.")
        c.step("M224 · înregistrarea ambilor participanți")
        confirm_group()
        report("Sosire înregistrată")
        saved = audit(2)
        c.capture("M224-saved", HEIGHT)
        c.step("M224 · repornire, comandă repetată și două rezultate de duplicat")
        attendance.enter()
        w.wait_page(SESSION, "2 din 2")
        require(audit(2) == saved, "Prezența s-a schimbat după repornire.")
        select_group(False)
        confirm_group()
        report("Deja înregistrat")
        require(audit(2) == saved, "Comanda repetată a schimbat totalurile.")
        c.capture("M224-duplicate", HEIGHT)
    finally:
        require(post(revoke, {})["status"] == "REVOKED", "Codul temporar nu a fost revocat.")
    transition("Închide sesiunea", "CLOSED", "Arhivează sesiunea")
    nodes = w.wait_page(SESSION, "2 din 2", "Arhivează sesiunea", "Reîncarcă")
    require(not any(n.get("text") == "Sosire grup" for n in nodes)
            and not get("/campaigns")["items"] and get(path + "/attendance") == saved,
            "Acțiune rămasă activă sau totaluri modificate după închidere.")
    w.restore()
    c.click("Schimbă evenimentul")
    w.wait_page("Evenimentele mele", c.TITLE)
    c.click("Deconectare")
    runner.login.welcome()
    runner.login.qa.no_saved_session()


if __name__ == "__main__":
    if len(sys.argv) != 2:
        sys.exit("Utilizare: android-arrival-flow.py DIRECTOR_NOU")
    c.target = Path(sys.argv[1])
    c.target.mkdir(parents=True, exist_ok=False)
    signal.signal(signal.SIGTERM, lambda *_: sys.exit(143))
    try:
        runner.run(exercise, HEIGHT)
        print("PASS M224 · grup, anulare, repornire, duplicat și recitire individuală.")
    except (Exception, SystemExit) as exc:
        frames = [f.lineno for f in traceback.extract_tb(exc.__traceback__)]
        c.note("failure", error=type(exc).__name__, lines=frames)
        print("FAIL M224", c.stage, type(exc).__name__, frames)
        sys.exit(1)
    finally:
        (c.target / "audit.json").write_text(json.dumps(c.diagnostics, ensure_ascii=False, indent=2))
