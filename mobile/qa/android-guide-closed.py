#!/usr/bin/env python3
"""M072. Private guide after the deadline and after a single non-editable RSVP."""
from datetime import datetime, timedelta, timezone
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
spec = spec_from_file_location("contacts", Path(__file__).with_name("android-invitation-links-flow.py"))
contacts = module_from_spec(spec)
spec.loader.exec_module(contacts)
options, g = contacts.options, contacts.g
c, w, qa, login, require = g.c, g.workspace, g.qa, g.login, g.require
HEIGHT = g.HEIGHT = 1055
g.ILLUSTRATED = False
# Keep only the synthetic phone contact. No map, domain, registry or video.
contacts.SECTIONS = [contacts.section("contact", title="Contact", name="Echipa Test", phone="000 000 0000")]
GUIDE = "Ghidul zilei"
CONTACT = "Contactează gazdele"
CLOSED = "Termenul de confirmare a trecut."
LOCKED = "Răspunsul a fost înregistrat. Pentru schimbări, contactează gazdele."
VIEW = "Răspunsul meu"
READ_ONLY = "Doar vizualizare"
CONFIRM = "Confirmă prezența"
MIXED = "Participă · 1 din 2"
EDIT = {"Poți modifica răspunsul.", "Modifică răspunsul", "Trimite răspunsul", "Salvează schimbarea"}


def no_edit(nodes, forbidden=()):
    require(not (EDIT | set(forbidden)).intersection(n.get("text") for n in nodes)
            and not any(n.get("content-desc", "").startswith("Modifică pentru ")
                        or n.get("class") in ("android.widget.EditText", "android.widget.RadioButton")
                        for n in nodes), "Editare sau stare RSVP incorectă în ghidul închis.")


def open_guide():
    c.screen("Pentru " + g.GROUP)
    c.click(GUIDE)
    return w.wait_page(GUIDE, c.TITLE, g.GROUP + " · 2 persoane")


def inspect_guide(answered):
    nodes = open_guide()
    forbidden = (CONFIRM, CONTACT, CLOSED) if answered else (CONFIRM, VIEW, READ_ONLY, MIXED, "Prezență confirmată")
    no_edit(nodes, forbidden)
    g.capture("M072-read-only" if answered else "M072-closed")
    c.inspect_controls(("Anunțuri și acces", "Cum ajung", "Locul meu și transportul", "Fotografii"), nodes)
    if answered:
        c.inspect_controls((MIXED, VIEW, READ_ONLY, w.SESSION, g.NAMES[0] + " · Participă",
                            g.NAMES[1] + " · Nu participă", "Actualizează"))
    else:
        c.inspect_controls((CLOSED, CONTACT, w.SESSION, "Actualizează"))
    no_edit(c.rotation.snapshot(), forbidden)
    action = contacts.button(VIEW if answered else CONTACT)
    no_edit(c.rotation.snapshot(), forbidden)
    c.rotation.tap(action)


def exercise(owner, user):
    c.TITLE = "Forum" + secrets.token_hex(4)
    fixture = g.fixture(owner, publish=contacts.publish)
    base, household, people, recipient, version, link = fixture

    def get(path):
        return qa.api._request(owner, base + path)

    def public():
        return g.public_read(link, "rsvp/bootstrap")

    def publish_form(deadline, message):
        current = get("/rsvp-form")
        config = dict(current["published"]["config"], deadline=deadline, closedMessage=message, allowEdits=False)
        draft = options.write(owner, base, "/rsvp-form", {"config": config}, "PUT", current["version"])
        options.write(owner, base, "/rsvp-form/publish", {}, version=draft["version"])
        data = public()
        require(data["household"]["id"] == household and data["closedMessage"] == message
                and data["rsvpConfig"]["allowEdits"] is False and data["allowEdits"] == (deadline is None)
                and data["rsvp"]["submissionId"] is None and not data["rsvp"]["responses"],
                "Stare incorectă a formularului publicat.")
        return data

    g.step("M072 · termen depășit fără răspuns")
    cutoff = (datetime.now(timezone.utc) - timedelta(days=1)).isoformat(timespec="seconds").replace("+00:00", "Z")
    closed = publish_form(cutoff, CLOSED)
    contacts.check_state(owner, *fixture)
    g.share.private_share(link)
    inspect_guide(False)
    nodes = w.wait_page(CONTACT, "Echipa Test", "000 000 0000", "Înapoi la formular")
    no_edit(nodes)
    g.capture("M072-contact")
    contacts.cancel_action(*contacts.ACTIONS[0])
    c.click("Înapoi la formular")
    c.controls(CLOSED)
    no_edit(c.rotation.snapshot(), (VIEW, CONFIRM))
    require(public()["rsvp"] == closed["rsvp"], "Consultarea contactului a schimbat răspunsul.")
    contacts.check_state(owner, *fixture)

    # Replacing a form creates a new submission scope. Set allowEdits=false BEFORE
    # submitting: the first answer is accepted and remains visible on this version.
    g.step("M072 · formular cu o singură confirmare permisă")
    login.stop_localqa()
    ready = publish_form(None, LOCKED)
    event, = ready["events"]
    require(event["title"] == w.SESSION and event["rsvpEnabled"], "Moment RSVP incorect.")
    expected = dict(zip(people, ("confirmed", "declined")))
    g.share.private_share(link)
    nodes = open_guide()
    c.inspect_controls((CONFIRM,), nodes)
    no_edit(c.rotation.snapshot(), (CONTACT, VIEW, READ_ONLY, CLOSED))
    c.click(CONFIRM)
    c.screen("Cine vine?")
    g.choose(g.NAMES[0], "Particip")
    g.choose(g.NAMES[1], "Nu particip")
    options.submit("Trimite răspunsul")
    c.controls(LOCKED)
    no_edit(c.rotation.snapshot(), (CONFIRM,))

    def saved_answer():
        data = public()
        saved = data["rsvp"]
        group, = get("/rsvp-dashboard")["items"]
        require(data["household"]["id"] == group["householdId"] == household and not data["allowEdits"]
                and not data["rsvpConfig"]["allowEdits"] and data["closedMessage"] == LOCKED
                and str(UUID(saved["submissionId"])) == group["submission"]["id"]
                and saved["version"] == group["submission"]["version"] == 2
                and group["submission"]["source"] == "guest" and len(saved["responses"]) == 2
                and all(row["eventId"] == event["id"] for row in saved["responses"])
                and {row["guestId"]: row["attendance"] for row in saved["responses"]} == expected
                and {row["guestId"] for row in group["members"]} == set(people)
                and all(m["responses"] == [dict(eventId=event["id"], attendance=expected[m["guestId"]])]
                        for m in group["members"]), "Răspuns diferit în contul organizatorului sau al invitatului.")
        return saved

    snapshot = saved_answer()
    c.click("Înapoi la invitație")
    g.step("M072 · răspuns trimis și disponibil doar pentru vizualizare")
    inspect_guide(True)
    nodes = c.screen("Cine vine?")
    no_edit(nodes, (CONFIRM,))
    c.inspect_controls(("Răspuns trimis", g.NAMES[0], w.SESSION + " · Participă", g.NAMES[1],
                        w.SESSION + " · Nu participă", LOCKED, CONTACT, "Recitește răspunsurile"), nodes)
    no_edit(c.rotation.snapshot(), (CONFIRM,))
    g.capture("M072-saved")
    c.click("Recitește răspunsurile")
    no_edit(w.wait_page("Cine vine?", g.GROUP, "Răspuns trimis"), (CONFIRM,))
    c.controls(LOCKED)
    no_edit(c.rotation.snapshot(), (CONFIRM,))
    require(saved_answer() == snapshot and not get("/campaigns")["items"], "Modificare la simpla consultare.")
    row, = get("/invitation-recipients")["items"]
    site = get("/invitation-site")
    require(row["id"] == recipient and row["householdId"] == household and row["invitationVersionId"] == version
            and site["accessPolicy"] == "token_only" and site["published"]["id"] == version,
            "Versiune sau destinatar diferit.")
    c.note("verified", closedWithoutSubmission=True, readOnlyAfterSubmission=True, submissions=1, campaigns=0)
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
        sys.exit("android-guide-closed.py OUTPUT")
    c.target = Path(sys.argv[1])
    c.target.mkdir(parents=True, exist_ok=False)
    signal.signal(signal.SIGTERM, lambda *_: sys.exit(143))
    try:
        run()
        print("PASS M072 ghid închis, contact anulat și răspuns doar pentru consultare.")
    except (Exception, SystemExit) as exc:
        frames = [f.lineno for f in traceback.extract_tb(exc.__traceback__) if f.filename == __file__]
        c.note("failure", error=type(exc).__name__, lines=frames)
        print("FAIL M072", c.stage, type(exc).__name__, frames)
        sys.exit(1)
    finally:
        (c.target / "audit.json").write_text(json.dumps(c.diagnostics, ensure_ascii=False, indent=2))
