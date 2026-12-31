#!/usr/bin/env python3
"""M020. Three private events, M009 cancellation, navigation and cold restart."""
from importlib.util import module_from_spec, spec_from_file_location
from pathlib import Path
from typing import NamedTuple
from urllib.request import Request
from uuid import UUID, uuid4
import json
import re
import signal
import sys
import traceback

sys.dont_write_bytecode = True
spec = spec_from_file_location("private_runner", Path(__file__).with_name("android-budget-flow.py"))
runner = module_from_spec(spec)
spec.loader.exec_module(runner)
c, w, qa, require = runner.c, runner.w, runner.qa, runner.require
LIST = "Evenimentele mele"
CREATE = "Creează un eveniment"
SWITCH = "Schimbă evenimentul"
PROFILE = dict(firstName="Ana", lastName="Dima")


class Event(NamedTuple):
    title: str
    kind: str
    label: str
    date: str
    display_date: str
    location: str | None = None


EVENTS = (
    Event("Ana & Mihai", "wedding", "Nuntă", "2027-09-12", "12 septembrie 2027", "Brașov"),
    Event("Aniversarea Ioanei", "birthday", "Aniversare personală", "2027-05-08", "8 mai 2027"),
    Event("Gala de primăvară", "conference", "Conferință", "2027-03-06", "6 martie 2027"),
)
c.TITLE = EVENTS[0].title


def verify_event(row, event):
    require(row["title"] == event.title and row["eventType"] == event.kind and row["eventDate"] == event.date
            and row["location"] == event.location and row["status"] == "active" and row["role"] == "couple_owner",
            "Identitatea, data sau locul evenimentului diferă.")


def readback(owner, ids):
    rows = qa.api._request(owner, "/workspaces")
    require([row["id"] for row in rows] == [ids[event] for event in EVENTS],
            "Altă ordine, spațiu duplicat sau eveniment lipsă.")
    for row, event in zip(rows, EVENTS):
        verify_event(row, event)
    w.assert_empty(owner, "/workspaces/" + ids[EVENTS[2]])
    c.note("readback", workspaces=3, order=[v.kind for v in EVENTS], conference_invitation=False,
           conference_rsvp=False, conference_campaigns=0, conference_recipients=0)


def prepare(owner):
    require(qa.api._request(owner, "/workspaces") == [], "Contul conține deja evenimente.")
    qa.api._request(owner, "/me", method="PATCH", csrf=qa.workspace.csrf(owner), body=PROFILE)
    user = qa.api._request(owner, "/me")["user"]
    require(user["email"] == c.local.EMAIL and all(user[k] == v for k, v in PROFILE.items()),
            "Profilul sintetic nu corespunde.")
    ids = {}
    # GET /workspaces orders by updatedAt descending. Never sort the API or UI results.
    for event in reversed(EVENTS):
        data = dict(title=event.title, eventType=event.kind, eventDate=event.date, timezone="Europe/Bucharest")
        if event.kind == "wedding":
            data.update(partnerOneName="Ana", partnerTwoName="Mihai", location=event.location)
        else:
            data.update(organizerName="Ana Dima")
        request = Request(qa.api._BASE + "/workspaces", method="POST", data=json.dumps(data).encode(),
                          headers={"Content-Type": "application/json", "Idempotency-Key": str(uuid4()),
                                   "X-CSRF-Token": qa.workspace.csrf(owner)})
        with owner.open(request, timeout=16) as response:
            require(response.status == 201, "Evenimentul nu a fost creat.")
            row = json.load(response)["data"]
        verify_event(row, event)
        ids[event] = str(UUID(row["id"]))
    require(len(set(ids.values())) == 3, "Spații nedistincte.")
    readback(owner, ids)
    return ids


def tappable(node):
    x, y, right, bottom = map(int, re.findall(r"-?\d+", node.get("bounds", "")))
    require(node.get("enabled") == node.get("clickable") == node.get("focusable") == "true"
            and 0 <= x < right <= 500 and 0 <= y < bottom <= 1055 and min(right - x, bottom - y) >= 60,
            "Acțiune inaccesibilă, decupată sau sub 48 dp.")
    return node


def listing():
    nodes = w.wait_page(LIST, *(event.title for event in EVENTS))
    account, = [node for node in nodes if node.get("content-desc") == "Setările contului"]
    require(account.get("text") == "AD", "Inițialele profilului sintetic diferă.")
    cards = []
    for node in nodes:
        if node.get("clickable") != "true":
            continue
        texts = [child.get("text", "") for child in node.iter("node")]
        if any(event.title in texts for event in EVENTS):
            cards.append((tappable(node), texts))
    require(len(cards) == 3, "Lista nu are trei acțiuni distincte.")
    for event, (_, texts) in zip(EVENTS, cards):
        values = [text for text in texts if text and text != "Proprietar"]
        expected = [event.title, event.display_date] + ([event.location] if event.location else [])
        require(values == expected, "Nume, dată, loc sau ordine incorectă pe telefon.")
    c.note("list-visible", rows=3, initials="AD")
    return tappable(account), [card for card, _ in cards]


def create_and_back(owner, ids):
    c.step("M020 · intrare în M009 și revenire fără creare")
    c.rotation.tap(tappable(c.controls(CREATE)))
    nodes = c.screen("Ce organizezi?")
    options = [n for n in nodes if n.get("class") == "android.widget.RadioButton"]
    require([n.get("text") for n in options if n.get("checked") == "true"] == ["Nuntă"]
            and any(n.get("text") == "Conferință" for n in options), "Selectorul M009 nu este în starea inițială.")
    back, = [n for n in nodes if n.get("content-desc") == "Înapoi"]
    c.capture("M009-from-M020")
    c.rotation.tap(tappable(back))
    listing()
    c.capture("M020-after-create-back")
    readback(owner, ids)


def account_and_spaces():
    c.step("M020 · setările contului și spațiile mele")
    account, _ = listing()
    c.rotation.tap(account)
    nodes = w.wait_page("Setări și cont", "Ana Dima", "Profil")
    require(not any(n.get("text") == "EVENIMENT" for n in nodes), "Setările au preselectat un eveniment.")
    c.capture("M020-account")
    c.back()
    listing()
    c.click("Spațiile mele")
    w.wait_page("Bun venit, Ana!", "Unde vrei să intri?", LIST)
    c.capture("M020-contexts")
    c.back()
    listing()
    c.note("returned", account=True, contexts=True)


def choose(owner, ids, index):
    event = EVENTS[index]
    c.step("M020 · " + event.label)
    _, cards = listing()
    c.rotation.tap(cards[index])
    nodes = w.wait_page(event.title, "PLANUL TĂU")
    texts = [n.get("text", "") for n in nodes]
    subtitle = " · ".join(v for v in (event.label, "Proprietar", event.display_date, event.location) if v)
    require(subtitle in texts and all(other.title not in texts for other in EVENTS if other != event),
            "Eveniment greșit sau date din alt spațiu.")
    base = "/workspaces/" + ids[event]
    active = qa.api._request(owner, base + "/bootstrap")
    row = active["workspace"]
    require(row["id"] == ids[event] and row["title"] == event.title and row["eventType"] == event.kind
            and row["eventDate"] == event.date and active["membership"]["roleTemplate"] == "couple_owner",
            "Contextul evenimentului este incorect.")
    if event.kind == "conference":
        require("Participanți" in texts and "Invitația ta" not in texts and "Publică invitația" not in texts,
                "Conferința cere o invitație sau nu arată participanții.")
        w.assert_empty(owner, base)
    c.capture("M020-" + event.kind)
    if index == 1:
        c.back()
    else:
        c.click(SWITCH)
    listing()
    c.note("selected", kind=event.kind, returned_by="back" if index == 1 else "switch")


def exercise(owner):
    c.step("M020 · trei evenimente private în ordinea referinței")
    ids = prepare(owner)
    c.sign_in(expected=LIST)
    c.capture("M020")
    if sys.argv[2:] == ["profiles"]:
        import android_event_list_profiles
        android_event_list_profiles.check(c)
    listing()
    create_and_back(owner, ids)
    account_and_spaces()
    for index in range(len(EVENTS)):
        choose(owner, ids, index)
    c.step("M020 · recitire după repornire și deconectare")
    runner.login.stop_localqa()
    c.launch()
    c.rotation.tap(runner.login.welcome())
    listing()
    c.capture("M020-restart")
    readback(owner, ids)
    c.click("Deconectare")
    runner.login.welcome()
    runner.login.qa.no_saved_session()
    c.note("verified", choices=3, extra_events=0, conference_invitation=False, restart=True, logout=True)


if __name__ == "__main__":
    if len(sys.argv) not in (2, 3) or sys.argv[2:] not in ([], ["profiles"]):
        sys.exit("Utilizare — android-event-list.py OUT [profiles]")
    c.target = Path(sys.argv[1])
    c.target.mkdir(parents=True, exist_ok=False)
    signal.signal(signal.SIGTERM, lambda *_: sys.exit(143))
    try:
        runner.run(exercise, 1055)
        print("PASS M020 · trei evenimente, schimbare, întoarcere, M009 și conferință fără invitații.")
    except (Exception, SystemExit) as exc:
        lines = [f.lineno for f in traceback.extract_tb(exc.__traceback__)]
        c.note("failure", error=type(exc).__name__, lines=lines)
        print("FAIL M020", c.stage, type(exc).__name__, lines)
        sys.exit(1)
    finally:
        (c.target / "audit.json").write_text(json.dumps(c.diagnostics, ensure_ascii=False, indent=2))
