#!/usr/bin/env python3
"""One private conference, from Android creation to the last available closing action."""
from importlib.util import module_from_spec, spec_from_file_location
from pathlib import Path
from uuid import UUID
import json
import signal
import sys
import traceback

sys.dont_write_bytecode = True
import android_conference_budget as budget
import android_conference_closing as closing
import android_conference_export as reports

spec = spec_from_file_location("conference_full", Path(__file__).with_name("android-budget-flow.py"))
runner = module_from_spec(spec)
spec.loader.exec_module(runner)
c, w, qa, require = runner.c, runner.w, runner.qa, runner.require


def checkpoint():
    tmp = c.target / "audit.tmp"
    tmp.write_text(json.dumps(c.diagnostics, ensure_ascii=False, indent=2), encoding="utf-8")
    tmp.replace(c.target / "audit.json")


def exercise(owner):
    c.sign_in()
    day = c.setup(dated=True)
    event, = qa.api._request(owner, "/workspaces")
    base = "/workspaces/" + str(UUID(event["id"]))

    def read(path):
        return qa.api._request(owner, base + path)

    membership = str(UUID(read("/bootstrap")["membership"]["id"]))

    def verify_event():
        current, = qa.api._request(owner, "/workspaces")
        require(current["id"] == event["id"] and current["title"] == c.TITLE
                and current["eventType"] == "conference" and current["eventDate"] == day
                and current["status"] == "active" and current["role"] == "couple_owner",
                "Identitatea, data sau starea conferinței diferă.")
        scoped = read("/bootstrap")
        require(scoped["workspace"]["id"] == current["id"] and scoped["membership"]["id"] == membership
                and scoped["membership"]["roleTemplate"] == "couple_owner", "Membrul conferinței diferă.")
        setup = read("/onboarding")
        dates = setup["dateEvents"]
        require(setup["workspaceId"] == current["id"] and setup["couple"]["title"] == c.TITLE
                and current["organizerName"] == setup["couple"]["organizerName"] == "AsociatiaTest"
                and setup["status"] == "ready" and setup["location"]["city"] == "Brasov"
                and setup["couple"]["eventType"] == "conference" and dates.get("flexibleDate") is False
                and dates["date"] == day and dates["extraEvents"] == [c.TITLE]
                and all(dates.get(k) is False for k in ("civil", "religious", "reception")),
                "Configurarea sau sesiunea principală nu corespunde.")
        w.assert_empty(owner, base)

    def read_person():
        require("guest.read_pii" in read("/bootstrap")["membership"]["capabilities"],
                "Nu se pot verifica datele de contact ale participantului.")
        people = read("/guests")
        guest, = people["items"]
        group, = read("/households")["items"]
        person = read("/guests/" + str(UUID(guest["id"])))
        require(people["summary"]["totalGuests"] == people["summary"]["totalHouseholds"] == 1
                and people["summary"]["rsvp"]["noResponse"] == 1 and group["name"] == c.GROUP
                and guest["id"] == person["id"] and guest["householdId"] == person["householdId"] == group["id"]
                and person["workspaceId"] == event["id"] and person["status"] == "active"
                and person["firstName"] + " " + person["lastName"] == c.PERSON
                and person["email"] is None and person["phone"] is None and person["communication"] == [],
                "Participant, grup sau comunicări neașteptate.")
        return person

    verify_event()
    # Activate while the freshly created private workspace still meets the
    # fixture's two-minute age limit. The next restart refreshes Android grants.
    c.step("activarea temporară a planului de test pentru rapoarte")
    runner.test_plan(owner, base, "PRO")
    c.task_and_person()
    c.step("recitire conferință, sarcină și participant")
    original, = read("/tasks")["items"]
    require(original["title"] == c.TASK and original["status"] == "completed" and original["completedAt"],
            "Sarcina inițială nu este finalizată.")
    person = read_person()
    verify_event()
    c.note("conference-start", tasks=1, participants=1, groups=1, invitations=0)
    checkpoint()
    w.restore()
    ledger = budget.check(c, w, owner, base)
    expense, = read("/expenses")["items"]

    def audit(*tasks):
        verify_event()
        actual = read("/tasks")["items"]
        require(len(actual) == len(tasks) and all(t in actual for t in tasks) and read_person() == person,
                "Sarcini sau participant schimbate.")
        require(read("/budget") == ledger and read("/expenses")["items"] == [expense]
                and not read("/payments")["items"] and not read("/payment-schedules")["items"],
                "Sume, cheltuieli sau plăți schimbate.")
        c.note("cross-check", active=True, tasks=len(tasks), guests=1, invitations=0, payments=0)
        checkpoint()

    audit(original)
    sources = reports.check(c, w, owner, base)
    audit(original)
    final = closing.check(c, w, owner, base)
    c.step("recitire finală după repornire și deconectare")
    audit(original, final)
    # Detail reads alone cannot detect an additional plan or check-in session.
    main, = read("/event-day/command-center")["availableEvents"]
    plan, = read("/event-day/plans")["items"]
    session, = read("/check-in/sessions")["items"]
    require(main["title"] == c.TITLE and main["id"] == plan["weddingEventId"] == session["weddingEventId"]
            and plan["id"] == session["planId"] and plan["workspaceId"] == session["workspaceId"] == event["id"]
            and plan["status"] == "DRAFT" and session["status"] == "CLOSED",
            "Programul sau sesiunea de prezență nu mai corespunde conferinței.")
    program = "/event-day/plans/" + str(UUID(plan["id"]))
    check_in = "/check-in/sessions/" + str(UUID(session["id"]))
    require(set(sources) == {program, program + "/run-of-show", check_in, check_in + "/attendance"},
            "Alt program sau altă sesiune de prezență la încheiere.")
    reports.verify_sources(c, read, sources)
    c.note("conference-final", membership_unchanged=True, sources_unchanged=True,
           plans=1, moments=2, closed_sessions=1, checked_in=1)
    checkpoint()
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
        runner.run(exercise, 1055, journey="conference-full")
        print("PASS conference-full · o conferință fără invitații, buget, rapoarte și lista finală. "
              "Arhivarea rămâne indisponibilă.", flush=True)
    except (Exception, SystemExit) as exc:
        frames = [(Path(f.filename).name, f.lineno) for f in traceback.extract_tb(exc.__traceback__)]
        c.note("failure", error=type(exc).__name__, frames=frames)
        print("FAIL conference-full", c.stage, type(exc).__name__, frames, flush=True)
        sys.exit(1)
    finally:
        checkpoint()
