#!/usr/bin/env python3
"""M056 · real task assignment projection, routing, read state and destructive confirmations."""
from importlib.util import module_from_spec, spec_from_file_location
from pathlib import Path
from time import monotonic, sleep
from urllib.request import Request
from uuid import UUID, uuid4
import json
import signal
import sys
import traceback

sys.dont_write_bytecode = True
spec = spec_from_file_location("notifications_runner", Path(__file__).with_name("android-budget-flow.py"))
runner = module_from_spec(spec)
spec.loader.exec_module(runner)
c, w, qa, require = runner.c, runner.w, runner.qa, runner.require
TASK = "ReceptieInvitati"
ASSIGNED = "Ai primit o sarcină"


def create(owner, path, payload):
    request = Request(qa.api._BASE + path, method="POST", data=json.dumps(payload).encode(),
                      headers={"Content-Type": "application/json", "Idempotency-Key": str(uuid4()),
                               "X-CSRF-Token": qa.workspace.csrf(owner)})
    with owner.open(request, timeout=16) as response:
        require(response.status == 201, "Crearea datelor private a eșuat.")
        return json.load(response)["data"]


def inbox(owner, base):
    result = qa.api._request(owner, base + "/notifications")
    rows = result["items"]
    require(result["nextCursor"] is None and all(row["workspaceId"] == base.split("/")[-1] for row in rows),
            "Notificări din alt eveniment sau o pagină neașteptată.")
    indexed = {str(UUID(row["id"])): row for row in rows}
    require(len(indexed) == len(rows), "Notificare duplicată.")
    return indexed


def wait_projection(owner, base, expected):
    # The worker consumes committed outbox records asynchronously. No direct DB write.
    deadline = monotonic() + 40
    while monotonic() < deadline:
        rows = inbox(owner, base)
        if expected <= {row["kind"] for row in rows.values()}:
            return rows
        sleep(.8)
    raise c.rotation.Failure("Workerul nu a proiectat notificările așteptate.")


def unread(owner, base, rows):
    count = qa.api._request(owner, base + "/notifications/unread-count")["count"]
    require(count == sum(row["readAt"] is None for row in rows.values()), "Contorul nu corespunde listei.")
    filtered = qa.api._request(owner, base + "/notifications?read=false")["items"]
    require({row["id"] for row in filtered} == {key for key, row in rows.items() if row["readAt"] is None},
            "Filtrul de notificări necitite este incorect.")
    c.note("inbox", total=len(rows), unread=count)
    return count


def open_inbox():
    w.enter_more()
    c.click("Notificări")
    w.wait_page("Notificări", c.TITLE, "Toate", "Necitite")


def open_assignment(read=False):
    c.click(ASSIGNED)
    w.wait_page(ASSIGNED, TASK, "Deschide", "Marchează ca necitită" if read else "Marchează ca citită")


def verify_update(owner, base, before, key, read):
    updated = inbox(owner, base)
    require(before.keys() == updated.keys() and all(updated[k] == before[k] for k in before if k != key)
            and updated[key]["version"] == before[key]["version"] + 1
            and (updated[key]["readAt"] is not None) == read, "Marcarea individuală nu a fost izolată.")
    unread(owner, base, updated)
    return updated


def exercise(owner):
    c.sign_in()
    base, grants = w.prepare(owner)
    bootstrap = qa.api._request(owner, base + "/bootstrap")
    workspace, member = bootstrap["workspace"], bootstrap["membership"]
    require(base == "/workspaces/" + workspace["id"] and workspace["status"] == "active"
            and member["roleTemplate"] == "couple_owner"
            and {"workspace.read", "task.read", "task.write"} <= grants.intersection(member["capabilities"]),
            "Drepturi incorecte în spațiul de test.")
    c.step("M056 · atribuire și notificare prin worker")
    membership = str(UUID(member["id"]))
    task = create(owner, base + "/tasks", {"title": TASK, "assigneeMembershipId": membership})
    task_id = str(UUID(task["id"]))
    require(task["assigneeMembershipId"] == membership and task["title"] == TASK
            and task["status"] == "not_started", "Sarcină atribuită incorect.")
    initial = wait_projection(owner, base, {"workspace", "onboarding", "task_assigned"})
    key, = (k for k, row in initial.items() if row["kind"] == "task_assigned")
    assignment = initial[key]
    require(assignment["title"] in ("Ai primit un task", ASSIGNED) and assignment["module"] == "planning"
            and assignment["actionUrl"] == "/plan?task=" + task_id and assignment["body"] == TASK
            and assignment["readAt"] is None and unread(owner, base, initial) >= 2,
            "Notificarea nu indică sarcina atribuită.")
    # A second event belonging to the same user must keep its own unread counter.
    other = create(owner, "/workspaces", {"title": "AtelierSecundar", "eventType": "conference"})
    second = "/workspaces/" + str(UUID(other["id"]))
    require(second != base and other["role"] == "couple_owner", "Al doilea eveniment nu este independent.")
    untouched = wait_projection(owner, second, {"workspace"})
    require(initial.keys().isdisjoint(untouched) and unread(owner, second, untouched) > 0,
            "Notificările celor două evenimente se suprapun.")

    def check_resources():
        saved = qa.api._request(owner, base + "/tasks/" + task_id)
        require(saved["id"] == task_id and saved["version"] == task["version"] and saved["title"] == TASK
                and saved["status"] == task["status"] and saved["assigneeMembershipId"] == membership,
                "O acțiune pe notificare a modificat sarcina.")
        require(inbox(owner, second) == untouched and unread(owner, second, untouched) > 0,
                "Alt eveniment a fost modificat.")

    c.step("M056 · deschidere explicită a resursei autorizate")
    w.restore()
    open_inbox()
    c.controls(ASSIGNED)
    require(not any("nunții" in node.get("text", "").casefold() for node in c.local.snapshot()),
            "Notificare de nuntă la conferință.")
    c.capture("M056")
    c.click("Necitite")
    nodes = w.wait_page("Notificări", c.TITLE, ASSIGNED)
    require(any(n.get("text") == "Necitite" and n.get("selected") == "true" for n in nodes),
            "Filtrul de notificări necitite nu este activ.")
    open_assignment()
    c.capture("M056-detail")
    c.click("Deschide")
    c.screen("Sarcină")
    c.screen(TASK)
    c.capture("M056-task")
    c.controls("Marchează ca finalizată")
    check_resources()
    require(inbox(owner, base) == initial, "Deschiderea a marcat automat notificarea.")
    c.back()
    w.home()
    c.step("M056 · citită, repornire, necitită")
    open_inbox()
    open_assignment()
    c.click("Marchează ca citită")
    w.wait_page("Notificări", c.TITLE, "Necitite")
    read = verify_update(owner, base, initial, key, True)
    w.restore()
    open_inbox()
    require(inbox(owner, base) == read, "Starea citită s-a schimbat după repornire.")
    open_assignment(read=True)
    c.click("Marchează ca necitită")
    w.wait_page("Notificări", c.TITLE, "Necitite")
    restored = verify_update(owner, base, read, key, False)
    c.step("M056 · confirmare pentru marcarea în bloc")
    c.click("Marchează toate ca citite")
    c.screen("Marchezi toate notificările?")
    c.dialog_button("Anulează")
    require(inbox(owner, base) == restored, "Anularea a schimbat notificările.")
    c.click("Marchează toate ca citite")
    c.dialog_button("Marchează")
    w.wait_page("Notificări", c.TITLE, "Necitite")
    marked = inbox(owner, base)
    require(marked.keys() == restored.keys() and unread(owner, base, marked) == 0
            and all(row["version"] == restored[k]["version"] + int(restored[k]["readAt"] is None)
                    for k, row in marked.items()), "Marcarea în bloc nu corespunde.")
    c.click("Necitite")
    w.wait_page("Notificări", "Ai citit toate notificările.")
    c.capture("M056-empty")
    c.click("Toate")
    open_assignment(read=True)
    c.step("M056 · ștergere individuală și recitire")
    c.click("Șterge notificarea")
    c.screen("Ștergi notificarea?")
    c.dialog_button("Anulează")
    require(inbox(owner, base) == marked, "Notificarea a dispărut după anulare.")
    c.click("Șterge notificarea")
    c.dialog_button("Șterge")
    w.wait_page("Notificări", c.TITLE, "Necitite")
    w.restore()
    open_inbox()
    remaining = inbox(owner, base)
    require(remaining == {k: row for k, row in marked.items() if k != key} and unread(owner, base, remaining) == 0,
            "Ștergerea nu s-a păstrat.")
    require(not any(node.get("text") == ASSIGNED for node in c.local.snapshot()), "Notificare rămasă în interfață.")
    check_resources()
    w.assert_empty(owner, base)
    c.back()
    w.more()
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
        runner.run(exercise)
        print("PASS M056 · worker, resursă autorizată, filtre, confirmări, izolare și persistență.")
    except (Exception, SystemExit) as exc:
        frames = [f.lineno for f in traceback.extract_tb(exc.__traceback__)]
        c.note("failure", error=type(exc).__name__, lines=frames)
        print("FAIL notificări", c.stage, type(exc).__name__, frames)
        sys.exit(1)
    finally:
        (c.target / "audit.json").write_text(json.dumps(c.diagnostics, ensure_ascii=False, indent=2))
