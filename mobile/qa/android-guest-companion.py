#!/usr/bin/env python3
"""M071. Add, rename and withdraw a companion in the native private RSVP form."""
from importlib.util import module_from_spec, spec_from_file_location
import json
import os
from pathlib import Path
import re
import secrets
import signal
import sys
import traceback
from uuid import UUID

sys.dont_write_bytecode = True
spec = spec_from_file_location("options", Path(__file__).with_name("android-guest-options-flow.py"))
options = module_from_spec(spec)
spec.loader.exec_module(options)
g, c, w, qa, login, require = options.g, options.c, options.w, options.qa, options.login, options.require
HEIGHT = g.HEIGHT = 1055
PRIMARY, OTHER = g.NAMES
WITH = "Vine un însoțitor cu " + PRIMARY
FIRST, LAST = "Prenumele însoțitorului", "Numele însoțitorului"
ADDED, REVISED = ("Daria", "Test"), ("Mara", "Test")
SAVE = "Salvează schimbarea"


def exercise(owner, user):
    c.TITLE = "Forum" + secrets.token_hex(4)
    base, household, people, recipient, version, link = g.fixture(owner)
    primary, other = people

    def get(path):
        return qa.api._request(owner, base + path)

    def bootstrap():
        return g.public_read(link, "rsvp/bootstrap")

    g.step("M071 · un singur membru eligibil în grupul privat")
    account, = qa.api._request(owner, "/workspaces")
    require(base == "/workspaces/" + account["id"] and account["title"] == c.TITLE
            and {"guest.read", "guest.write", "rsvp.configure", "rsvp.read"} <= set(account["capabilities"]),
            "Spațiu sau permisiuni incorecte.")
    path = "/guests/" + primary
    guest = get(path)
    require(guest["householdId"] == household and guest["id"] == primary and not guest["plusOneAllowed"],
            "Alt participant principal.")
    options.write(owner, base, path, {"plusOneAllowed": True}, "PATCH", guest["version"])
    form = get("/rsvp-form")
    config = dict(form["published"]["config"], plusOneQuestion=True)
    draft = options.write(owner, base, "/rsvp-form", {"config": config}, "PUT", form["version"])
    options.write(owner, base, "/rsvp-form/publish", {}, version=draft["version"])
    initial = bootstrap()
    event, = initial["events"]
    event_id = str(UUID(event["id"]))
    require(initial["allowEdits"] and event["title"] == w.SESSION and event["rsvpEnabled"]
            and g.public_read(link, "invitation")["invitation"]["baseVersionId"] == version
            and not initial["rsvp"]["responses"] and initial["rsvp"]["submissionId"] is None
            and initial["rsvp"]["version"] == 1, "Formularul inițial nu este gol.")

    def members(data):
        rows = data["household"]["members"]
        require(data["household"]["id"] == household and data["rsvpConfig"]["plusOneQuestion"]
                and [m["id"] for m in rows if m["plusOneAllowed"]] == [primary]
                and {m["id"]: m["displayName"] for m in rows if not m["isPlusOne"]} == dict(zip(people, g.NAMES)),
                "Grupul sau permisiunile individuale s-au schimbat.")
        return [m for m in rows if m["isPlusOne"]]

    require(not members(initial), "Însoțitor deja existent.")

    def verify(number, name, previous=None):
        data = bootstrap()
        companions = members(data)
        rsvp = data["rsvp"]
        submission = str(UUID(rsvp["submissionId"]))
        expected = {primary: "confirmed", other: "declined"}
        names = dict(zip(people, g.NAMES))
        if name:
            extra, = companions
            uid = str(UUID(extra["id"]))
            require(extra["primaryGuestId"] == primary and uid not in people
                    and (extra["firstName"], extra["lastName"]) == name
                    and extra["displayName"] == " ".join(name), "Însoțitor greșit în formular.")
            expected[uid] = "confirmed"
            names[uid] = " ".join(name)
        else:
            require(previous and not companions, "Însoțitor încă prezent în formular.")
            uid = previous[1]
        if previous:
            require(previous[:2] == (submission, uid), "Identitatea însoțitorului sau a răspunsului s-a schimbat.")
        # Nest keeps the withdrawn guest's DECLINED response as history.
        answers = rsvp["responses"]
        require(rsvp["version"] == number and len(answers) == 3 and not rsvp["selections"]
                and all(row["eventId"] == event_id for row in answers)
                and {row["guestId"]: row["attendance"] for row in answers}
                == {**expected, uid: "confirmed" if name else "declined"}, "Participări individuale incorecte.")
        group, = get("/rsvp-dashboard")["items"]
        saved = group["submission"]
        require(group["householdId"] == household and saved["id"] == submission and saved["version"] == number
                and saved["source"] == "guest" and len(group["members"]) == len(names)
                and {m["guestId"]: m["name"] for m in group["members"]} == names,
                "Sumarul organizatorului nu corespunde grupului.")
        for row in group["members"]:
            require(row["isPlusOne"] == (row["guestId"] == uid)
                    and row["responses"] == [dict(eventId=event_id, attendance=expected[row["guestId"]])],
                    "Răspuns diferit în contul organizatorului.")
        person = get("/guests/" + uid)
        require(person["id"] == uid and person["householdId"] == household and person["primaryGuestId"] == primary
                and person["isPlusOne"] and not person["plusOneAllowed"]
                and (person["firstName"], person["lastName"]) == (name or REVISED)
                and person["status"] == ("active" if name else "archived")
                and not person["email"] and not person["phone"], "Stare incorectă a persoanei în lista organizatorului.")
        if previous:
            require(person["version"] == previous[2] + (number != previous[3]), "Scriere duplicată la însoțitor.")
        c.note("verified", version=number, members=len(names), companion=person["status"])
        return submission, uid, person["version"], number

    def edit_primary(name):
        options.edit(PRIMARY)
        options.check(WITH, True)
        require(c.controls(FIRST, editor=True).get("text") == name[0]
                and c.controls(LAST, editor=True).get("text") == name[1], "Numele nu s-a păstrat în editor.")

    def removal():
        c.click(SAVE)
        nodes = c.screen("Trimiți răspunsul?")
        require(any(PRIMARY in n.get("text", "") and "Însoțitorul " + " ".join(REVISED) +
                    " va fi retras din grup." in n.get("text", "") and "link individual" in n.get("text", "")
                    for n in nodes), "Avertizarea nu identifică persoana și efectul retragerii.")

    g.step("M071 · adăugare alături de participantul confirmat")
    options.open_rsvp(link)
    g.choose(PRIMARY, "Particip")
    g.choose(OTHER, "Nu particip")
    options.check(WITH, False, toggle=True)
    c.fill(FIRST, ADDED[0])
    c.fill(LAST, ADDED[1])
    g.capture("M071")
    options.submit("Trimite răspunsul")
    c.controls(" ".join(ADDED))
    added = verify(2, ADDED)

    g.step("M071 · editare numai prin persoana eligibilă")
    options.edit(OTHER)
    require(not {WITH, FIRST, LAST, "Vine un însoțitor cu " + OTHER}.intersection(options.labels()),
            "Însoțitor disponibil pentru membrul fără drept.")
    c.back()
    c.controls("Răspuns trimis")
    edit_primary(ADDED)
    c.rotation.tap(c.controls(FIRST, editor=True))
    c.local.shell("input", "keyevent", "KEYCODE_MOVE_END", *(["KEYCODE_DEL"] * len(ADDED[0])))
    if b"mInputShown=true" in c.local.shell("dumpsys", "input_method"):
        c.back()
    c.fill(FIRST, REVISED[0])
    g.capture("M071-rename")
    options.submit(SAVE)
    c.controls(" ".join(REVISED))
    changed = verify(3, REVISED, added)

    g.step("M071 · redeschidere, anularea retragerii și retragere explicită")
    options.open_rsvp(link)
    c.controls("Răspuns trimis")
    edit_primary(REVISED)
    options.check(WITH, True, toggle=True)
    require(not {FIRST, LAST}.intersection(options.labels()), "Câmpuri vizibile după debifare.")
    removal()
    g.capture("M071-withdraw")
    c.dialog_button("Înapoi")
    options.check(WITH, False)
    require(verify(3, REVISED, changed) == changed, "Anularea a schimbat însoțitorul.")
    removal()
    c.dialog_button("Trimite")
    c.controls("Răspuns trimis")
    c.controls(OTHER)
    c.controls("Modifică răspunsul")
    require(not {" ".join(ADDED), " ".join(REVISED)}.intersection(options.labels()), "Însoțitor rămas în sumar.")
    g.capture("M071-withdrawn")
    verify(4, None, changed)
    entry, = get("/invitation-recipients")["items"]
    require(entry["id"] == recipient and entry["householdId"] == household and not get("/campaigns")["items"],
            "Distribuire sau destinatar suplimentar.")
    login.qa.no_saved_session()
    login.stop_localqa()
    g.expire_fixture(user, base, household, recipient)
    g.public_read(link, "rsvp/bootstrap", expired=True)


def run():
    require(not os.getenv("ADB_TRACE") and not qa.private_env() and g.share.PKG == c.local.PKG
            and g.share.local.SERIAL == c.local.SERIAL == "emulator-5580"
            and re.fullmatch(r"a[0-9a-f]{6}@qa\.test", c.local.EMAIL), "Profil localQa incorect.")
    w.installed_apk()
    with qa.private_api(journey=True):
        c.rotation.preflight(HEIGHT)
        login.qa.no_saved_session()
        host, port = c.rotation.API
        require(host == "127.0.0.1" and port != 4000 and qa.api._BASE == f"http://{host}:{port}/api/v1",
                "API privată neidentificată.")
        with qa.new_account(c.local.EMAIL, c.local.PASSWORD) as (owner, user, messages), c.rotation.reverse(port):
            try:
                exercise(owner, user)
                require(qa.inbox(c.local.EMAIL) == messages, "Email suplimentar în Mailpit.")
            finally:
                login.stop_localqa()


if __name__ == "__main__":
    if len(sys.argv) != 2:
        sys.exit("android-guest-companion.py OUTPUT")
    c.target = Path(sys.argv[1])
    c.target.mkdir(parents=True, exist_ok=False)
    signal.signal(signal.SIGTERM, lambda *_: sys.exit(143))
    try:
        run()
        print("PASS M071 adăugare, editare, anulare și retragere însoțitor.")
    except (Exception, SystemExit) as exc:
        frames = [f.lineno for f in traceback.extract_tb(exc.__traceback__) if f.filename == __file__]
        c.note("failure", error=type(exc).__name__, lines=frames)
        print("FAIL M071", c.stage, type(exc).__name__, frames)
        sys.exit(1)
    finally:
        (c.target / "audit.json").write_text(json.dumps(c.diagnostics, ensure_ascii=False, indent=2))
