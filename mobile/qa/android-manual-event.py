#!/usr/bin/env python3
"""M009–M014, M049–M054, M058–M060 · one private Android event with no digital invitation."""
from importlib.util import module_from_spec, spec_from_file_location
from pathlib import Path
from uuid import UUID
import json
import secrets
import signal
import sys
import traceback

sys.dont_write_bytecode = True
import android_event_setup as setup
import android_event_people as people
import android_event_task as task
import android_event_agenda as agenda
import android_event_team as team

spec = spec_from_file_location("manual_event", Path(__file__).with_name("android-budget-flow.py"))
runner = module_from_spec(spec)
spec.loader.exec_module(runner)
c, w, qa, require = runner.c, runner.w, runner.qa, runner.require


def checkpoint():
    tmp = c.target / "progress.tmp"
    tmp.write_text(json.dumps(c.diagnostics, ensure_ascii=False, indent=2), encoding="utf-8")
    tmp.replace(c.target / "progress.json")


def exercise(owner, kind):
    require(not qa.private_env() and not qa.api._request(owner, "/workspaces"), "Cont de probă incorect.")
    c.sign_in()
    day = setup.setup(c, kind)
    event, = qa.api._request(owner, "/workspaces")
    base = "/workspaces/" + str(UUID(event["id"]))
    (c.target.parent / (c.target.name + ".event")).write_text(event["id"], encoding="ascii")

    def read(path):
        return qa.api._request(owner, base + path)

    scope = read("/bootstrap")
    member = str(UUID(scope["membership"]["id"]))
    require({"task.read", "task.write", "guest.read", "guest.read_pii", "calendar.read", "calendar.write"}
            <= set(scope["membership"]["capabilities"]), "Acces incomplet pentru verificarea evenimentului.")

    def validate():
        current, = qa.api._request(owner, "/workspaces")
        ctx = read("/bootstrap")
        record = read("/onboarding")
        dates, identity = record["dateEvents"], record["couple"]
        require(current["id"] == ctx["workspace"]["id"] == record["workspaceId"] == event["id"]
                and current["title"] == ctx["workspace"]["title"] == identity["title"] == c.TITLE
                and current["eventType"] == ctx["workspace"]["eventType"] == identity["eventType"] == kind
                and current["status"] == ctx["workspace"]["status"] == "active"
                and current["role"] == ctx["membership"]["roleTemplate"] == "couple_owner"
                and ctx["membership"]["id"] == member, "Alt tip de eveniment, rol sau spațiu.")
        require(record["status"] == "ready" and record["completedAt"] and record["currentStep"] == 8
                and identity["confirmed"] and dates["confirmed"] and record["location"]["city"] == "Brasov"
                and identity["organizerName"] == current["organizerName"] == "AsociatiaTest"
                and dates["date"] == current["eventDate"] == ctx["workspace"]["eventDate"] == day
                and dates["extraEvents"] == [c.TITLE] and all(dates.get(field) is False for field in
                    ("civil", "religious", "reception", "welcomeDinner", "brunch", "flexibleDate")),
                "Date de configurare, ceremonii sau moment principal incorecte.")
        moments = read("/event-day/command-center")["availableEvents"]
        require(len(moments) == 1 and moments[0]["title"] == c.TITLE
                and moments[0]["startAt"] == day + "T12:00:00.000Z",
                "Momentul principal lipsește, este duplicat sau are alt titlu ori altă dată.")
        w.assert_empty(owner, base)
        if "planning.read" in ctx["membership"]["capabilities"]:
            require(not read("/plan-proposals")["items"], "Propunere generată fără acțiunea organizatorului.")
        return record, moments[0]["id"]

    tab = "Invitați" if kind == "baptism" else "Participanți"

    def home():
        nodes = w.wait_page(c.TITLE, "PLANUL TĂU", tab)
        texts = {node.get("text", "") for node in nodes}
        require(any(text.startswith(setup.LABELS[kind] + " · Proprietar") for text in texts)
                and texts.isdisjoint({"Invitația ta", "Publică invitația", "Publică invitația digitală",
                                      "Continuă editarea", "Propunerea de plan"}),
                "Recomandare de invitație, rol sau tip greșit.")

    home()
    original = validate()
    require(not read("/tasks")["items"] and not read("/guests")["items"], "Evenimentul nu este gol.")
    c.note("configured", kind=kind, moments=1, invitations=0, tasks=0)
    checkpoint()
    task.add(c, w, kind)
    completed, = read("/tasks")["items"]
    require(completed["title"] == c.TASK and completed["status"] == "completed" and completed["completedAt"]
            and completed["dueAt"], "Sarcina finalizată nu s-a păstrat.")
    checkpoint()
    appointment = agenda.add(c, w, kind, owner, base, day)
    appointment_path = "/calendar-events/" + str(UUID(appointment["id"]))
    require(read(appointment_path) == appointment, "Activitatea nu corespunde după repornire.")
    checkpoint()
    home()
    people.add(c, w, kind)

    def verify():
        require(validate() == original and read("/tasks")["items"] == [completed]
                and read(appointment_path) == appointment, "Configurarea, sarcina sau programul s-au modificat.")
        directory = read("/guests")
        person, = directory["items"]
        group, = read("/households")["items"]
        guest = read("/guests/" + str(UUID(person["id"])))
        require(directory["summary"]["totalGuests"] == directory["summary"]["totalHouseholds"] == 1
                and directory["summary"]["rsvp"]["noResponse"] == 1 and group["name"] == c.GROUP
                and person["householdId"] == guest["householdId"] == group["id"]
                and guest["workspaceId"] == event["id"] and guest["status"] == "active"
                and guest["firstName"] + " " + guest["lastName"] == c.PERSON
                and guest["email"] is None and guest["phone"] is None and guest["communication"] == [],
                "Persoană, grup, date de contact sau comunicări neașteptate.")
        return guest

    saved = verify()
    checkpoint()
    w.restore()
    home()
    c.click(tab)
    directory = w.wait_page(tab, "Persoane", c.PERSON)
    require(any(node.get("content-desc") == "Acasă · " + c.TITLE for node in directory),
            "Lista a fost deschisă în alt eveniment.")
    c.capture("M058")
    c.back()
    home()
    if kind in {"festival", "fundraiser"}:
        import android_manual_library
        android_manual_library.check(c, w, kind, owner, base)
        home()
        checkpoint()
    team.check(c, w, kind, owner, base)
    checkpoint()
    w.restore()
    home()
    require(verify() == saved, "Fișa persoanei a fost modificată.")
    c.capture("M049-restored")
    if kind in {"private_party", "other"}:
        import android_manual_search
        android_manual_search.check(c, w, read, completed, appointment, kind)
        home()
        checkpoint()
    c.click("Schimbă evenimentul")
    w.wait_page("Evenimentele mele", c.TITLE)
    c.click("Deconectare")
    runner.login.welcome()
    runner.login.qa.no_saved_session()
    c.note("verified", kind=kind, manual=True, moments=1, tasks=1, guests=1, groups=1,
           invitations=0, campaigns=0, restarted=True, logout=True)


if __name__ == "__main__":
    if len(sys.argv) != 3 or sys.argv[2] not in setup.LABELS:
        sys.exit("Utilizare — android-manual-event.py DIRECTOR TIP")
    kind = sys.argv[2]
    def stage(name):
        c.stage = name
        c.note("step", kind=kind)
        print(setup.LABELS[kind], "·", name, flush=True)
    c.step = stage
    c.TITLE = "Eveniment" + secrets.token_hex(4)
    c.TASK = "VerificaLocul"
    c.GROUP = "FamiliaPop" if kind == "baptism" else "GrupulPop"
    c.target = Path(sys.argv[1])
    c.target.mkdir(mode=0o700, parents=True, exist_ok=False)
    signal.signal(signal.SIGTERM, lambda *_: sys.exit(143))
    try:
        # Use the same private-service lifetime as the other complete organizer journey.
        runner.run(lambda owner: exercise(owner, kind), journey="conference-full")
        print("PASS", kind, "· plan manual, program, persoană, echipă, fără invitație digitală.")
    except (Exception, SystemExit) as exc:
        frames = [(Path(f.filename).name, f.lineno) for f in traceback.extract_tb(exc.__traceback__)]
        c.note("failure", error=type(exc).__name__, frames=frames)
        print("FAIL", kind, c.stage, type(exc).__name__, frames, flush=True)
        sys.exit(1)
    finally:
        (c.target / "audit.json").write_text(json.dumps(c.diagnostics, ensure_ascii=False, indent=2))
