#!/usr/bin/env python3
"""M054 · detect stale calendar data and inspect the private preview. Never start a chooser."""
from datetime import datetime, timezone
from importlib.util import module_from_spec, spec_from_file_location
import json
from pathlib import Path
import signal
import sys
import traceback
from urllib.request import Request
from uuid import UUID, uuid4
from zoneinfo import ZoneInfo

sys.dont_write_bytecode = True
spec = spec_from_file_location("agenda", Path(__file__).with_name("android-agenda-flow.py"))
agenda = module_from_spec(spec)
spec.loader.exec_module(agenda)
runner, c, w, qa, require = agenda.runner, agenda.c, agenda.w, agenda.qa, agenda.require
HEIGHT = 1055
SHARE = "Distribuie programul"
RELOAD = "Reîncarcă programul"
TITLE, PLACE = "Atelier de lumină", "Sala Albastră"
NOTE = "Notă internă QA M054"
MEETING = "https://meeting.example.test/qa-m054"
SLOT = "10:15 – 11:45"


def write(owner, base, data, existing=None):
    headers = {"Content-Type": "application/json", "X-CSRF-Token": qa.workspace.csrf(owner)}
    endpoint = qa.api._BASE + base + "/calendar-events"
    if existing is None:
        headers["Idempotency-Key"] = str(uuid4())
    else:
        endpoint += "/" + str(UUID(existing["id"]))
        headers["If-Match"] = str(existing["version"])
    req = Request(endpoint, method="POST" if existing is None else "PATCH",
                  headers=headers, data=json.dumps(data).encode())
    with owner.open(req, timeout=16) as response:
        require(response.status in (200, 201), "Operațiune calendar neconfirmată.")
        row = json.load(response)["data"]
    if existing is None:
        require(row["id"] == row["sourceId"] and row["editable"] and row["sourceType"] == "native_event"
                and all(row[k] == v for k, v in data.items()), "Activitate sintetică incompletă.")
    else:
        require(row == dict(existing, **data, version=existing["version"] + 1),
                "Actualizarea a modificat alte date.")
    read(owner, base, row)
    return row


def read(owner, base, expected):
    require(agenda.native_rows(owner, base) == [expected]
            and qa.api._request(owner, base + "/calendar-events/" + str(UUID(expected["id"]))) == expected,
            "Activitatea nu mai corespunde versiunii așteptate.")


def program(row):
    nodes = w.wait_page("Programul zilei", row["title"], SHARE, prefix=row["location"])
    require(any(" ".join(n.get("text", "").split()) == SLOT for n in nodes)
            and any(n.get("text", "").split() == (row["location"] + " " + NOTE).split() for n in nodes),
            "Programul intern nu afișează activitatea și nota de control.")
    action, = [n for n in nodes if n.get("text") == SHARE and n.get("class") == "android.widget.Button"]
    require(action.get("enabled") == action.get("clickable") == "true", "Distribuirea nu este disponibilă.")
    return action


def cancel_preview(identity, zone):
    # Inspect the dialog message alone. The calendar underneath legitimately displays the private note.
    cancel, nodes = c.intents.wait_for(c.local, "Button", "Anulează", timeout=22)
    require(cancel.get("resource-id") == "android:id/button2" and cancel.get("clickable") == "true"
            and c.rotation.activity() == identity, "Dialog local de anulare neconfirmat.")
    message, = [n.get("text", "") for n in nodes if n.get("resource-id") == "android:id/message"]
    require(any(n.get("text") == SHARE and n.get("class") == "android.widget.TextView" for n in nodes)
            and any(n.get("resource-id") == "android:id/button1" and
                    n.get("text", "").casefold() == "alege aplicația" for n in nodes),
            "Dialog de distribuire neidentificat.")
    require(c.TITLE in message and zone.key in message and SLOT + " · " + TITLE in message
            and PLACE in message and message.count(TITLE) == message.count(PLACE) == 1
            and all(value not in message for value in (agenda.SESSION, agenda.PLACE, NOTE, MEETING,
                                                       "meeting.example.test", "qa-m054", "https://")),
            "Conținut expirat, incomplet sau privat în previzualizare.")
    c.capture("preview", HEIGHT)
    c.rotation.tap(cancel)


def exercise(owner):
    c.step("M054 · activitate privată cu oră, loc, notiță și legătură sintetică")
    c.sign_in()
    base, grants = w.prepare(owner, dated=True)
    boot = qa.api._request(owner, base + "/bootstrap")
    workspace, member = boot["workspace"], boot["membership"]
    require(base == "/workspaces/" + workspace["id"] and workspace["title"] == c.TITLE
            and workspace["eventType"] == "conference" and workspace["status"] == "active"
            and member["roleTemplate"] == "couple_owner"
            and {"calendar.read", "calendar.write"} <= grants.intersection(member["capabilities"])
            and not agenda.native_rows(owner, base), "Alt spațiu sau activitate preexistentă.")
    zone = ZoneInfo(workspace["timezone"])
    day = datetime.fromisoformat(workspace["eventDate"]).replace(tzinfo=zone)

    def at(hour, minute):
        return day.replace(hour=hour, minute=minute).astimezone(timezone.utc).strftime("%Y-%m-%dT%H:%M:%S.000Z")

    original = write(owner, base, dict(title=agenda.SESSION, location=agenda.PLACE, description=NOTE,
                     meetingUrl=MEETING, startAt=at(10, 15), endAt=at(11, 45), timezone=zone.key, allDay=False))
    w.restore()
    c.click("Programul zilei")
    program(original)
    identity = c.rotation.activity()
    c.step("M054 · modificare în altă sesiune cu programul afișat")
    changed = write(owner, base, dict(title=TITLE, location=PLACE), original)
    c.rotation.tap(program(original))
    nodes = c.screen("Programul s-a schimbat")
    require(not any(n.get("text", "").casefold() == "alege aplicația" for n in nodes)
            and c.rotation.activity() == identity, "S-a propus distribuirea programului vechi.")
    reload_button, _ = c.intents.wait_for(c.local, "Button", RELOAD)
    c.capture("stale", HEIGHT)
    c.rotation.tap(reload_button)
    c.step("M054 · conținut actualizat fără notițe sau adresă de conectare")
    c.rotation.tap(program(changed))
    cancel_preview(identity, zone)
    program(changed)
    require(c.rotation.activity() == identity, "Aplicația a pierdut controlul după anulare.")
    read(owner, base, changed)
    w.assert_empty(owner, base)
    c.note("share-cancelled", version=changed["version"], preview=True, chooser=False)
    c.back()
    w.wait_page("Plan", c.TITLE)
    c.back()
    w.home()
    w.enter_more()
    c.click("Setări și cont")
    c.click("Deconectare")
    runner.login.welcome()
    runner.login.qa.no_saved_session()


if __name__ == "__main__":
    if len(sys.argv) != 2:
        raise SystemExit("android-program-share.py OUTPUT")
    c.target = Path(sys.argv[1])
    c.target.mkdir(parents=True, exist_ok=False)
    signal.signal(signal.SIGTERM, lambda *_: sys.exit(143))
    try:
        runner.run(exercise, HEIGHT)
        print("PASS M054 · program vechi refuzat, previzualizare verificată și anulată")
    except (Exception, SystemExit) as exc:
        frames = [f.lineno for f in traceback.extract_tb(exc.__traceback__)]
        c.note("failure", error=type(exc).__name__, lines=frames)
        print("FAIL program-share", c.stage, type(exc).__name__, frames)
        sys.exit(1)
    finally:
        (c.target / "audit.json").write_text(json.dumps(c.diagnostics, ensure_ascii=False, indent=2))
