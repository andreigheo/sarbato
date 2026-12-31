#!/usr/bin/env python3
"""M071. Two private guest links in one process. Keep A's draft and submit only B."""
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
TARGET = c.local.PKG + "/ro.sarbato.mobile.InviteActivity"
GROUPS = (g.GROUP, "Grupul Albastru")
NAMES = (g.NAMES, ("Ioana Proba", "Tudor Proba"))
CHOICES = (("Particip", "Nu particip"), ("Nu particip", "Particip"))
OPTIONS = ("Particip", "Nu particip", "Nu știu încă")


def foreground():
    lines = c.local.shell("dumpsys activity activities | grep -F '" + TARGET + "' || true")
    pattern = rb"ActivityRecord\{(\w+)\s+u\d+\s+" + re.escape(TARGET.encode()) + rb"\s+t(\d+)\b"
    active = set(re.findall(rb"(?:topResumedActivity|mResumedActivity|ResumedActivity)\s*[:=]\s*" + pattern, lines))
    require(len(active) == 1, "Activitatea invitației nu este identificată univoc.")
    record, task = active.pop()
    pid = c.local.shell("pidof", c.local.PKG).strip()
    require(pid.isdigit(), "Proces Android ambiguu.")
    return pid, record, task


def second_group(owner, base, version):
    def create(path, body):
        return options.write(owner, base, path, body)

    group = create("/households", dict(name=GROUPS[1], side="COMMON", preferredLanguage="ro"))
    household = str(UUID(group["id"]))
    people = []
    for name in NAMES[1]:
        first, last = name.split()
        person = create("/guests", dict(householdId=household, firstName=first, lastName=last, side="COMMON",
                                       preferredLanguage="ro", email=None, phone=None, isChild=False, isPlusOne=False,
                                       plusOneAllowed=False, needsTransport=False, needsAccommodation=False))
        require(person["householdId"] == household and not person["email"] and not person["phone"],
                "Persoană atribuită incorect sau cu date de contact.")
        people.append(str(UUID(person["id"])))
    recipients = create("/invitation-recipients", dict(householdIds=[household], guestIds=[],
                                                        invitationVersionId=version))
    recipient, = recipients["recipientIds"]
    recipient = str(UUID(recipient))
    entry, = create("/invitation-recipients/" + recipient + "/access-links", {"channels": ["MANUAL"]})["items"]
    require(entry["channel"] == "MANUAL" and re.fullmatch(
            r"http://127\.0\.0\.1:3000/guest\?token=[A-Za-z0-9_-]{43}", entry["url"]),
            "Acces manual local neconfirmat.")
    return household, people, recipient, entry["url"]


def exercise(owner):
    c.TITLE = "Forum" + secrets.token_hex(4)
    base, first, members, recipient, version, link = g.fixture(owner)
    groups = ((first, members, recipient, link), second_group(owner, base, version))
    require(all(groups[0][i] != groups[1][i] for i in (0, 2, 3))
            and len(set(members + groups[1][1])) == 4, "Identități suprapuse.")
    moment, = g.public_read(link, "invitation")["events"]
    event_id = str(UUID(moment["id"]))
    require(moment["title"] == w.SESSION and moment["rsvpEnabled"], "Moment de test incorect.")

    def get(path):
        return qa.api._request(owner, base + path)

    def verify(submitted=False):
        site = get("/invitation-site")
        require(site["accessPolicy"] == "token_only" and site["published"]["id"] == version
                and not get("/campaigns")["items"], "Invitația sau distribuirea s-a schimbat.")
        dashboard = get("/rsvp-dashboard")["items"]
        recipients = get("/invitation-recipients")["items"]
        require(len(dashboard) == len(recipients) == 2, "Număr incorect de grupuri sau destinatari.")
        submission_id = None
        for index, (household, people, recipient_id, url) in enumerate(groups):
            group, = [row for row in dashboard if row["householdId"] == household]
            entry, = [row for row in recipients if row["id"] == recipient_id]
            public = g.public_read(url, "rsvp/bootstrap")
            data, rsvp = public["household"], public["rsvp"]
            expected = dict(zip(people, NAMES[index]))
            answered = submitted and index == 1
            require(data["id"] == entry["householdId"] == household
                    and entry["invitationVersionId"] == version and entry["guestId"] is None
                    and [a["channel"] for a in entry["activeLinks"]] == ["MANUAL"]
                    and bool(entry["rsvpCompletedAt"]) == answered
                    and data["name"] == group["householdName"] == GROUPS[index]
                    and len(data["members"]) == len(group["members"]) == 2
                    and {m["id"]: m["displayName"] for m in data["members"]} == expected
                    and {m["guestId"]: m["name"] for m in group["members"]} == expected,
                    "Un link sau un rând din dashboard conține alt grup.")
            attendance = dict(zip(people, ("declined", "confirmed") if answered else (None, None)))
            require(all(m["responses"] == [dict(eventId=event_id, attendance=attendance[m["guestId"]])]
                        for m in group["members"]), "Participare schimbată la altă persoană.")
            if not answered:
                require(group["submission"] is None and rsvp["submissionId"] is None
                        and rsvp["version"] == 1 and not rsvp["responses"], "Schița a fost trimisă.")
            else:
                submission_id = str(UUID(rsvp["submissionId"]))
                saved = group["submission"]
                require(saved["source"] == "guest" and saved["id"] == submission_id
                        and saved["version"] == rsvp["version"] == 2 and len(rsvp["responses"]) == 2
                        and all(row["eventId"] == event_id for row in rsvp["responses"])
                        and {row["guestId"]: row["attendance"] for row in rsvp["responses"]} == attendance,
                        "Răspuns diferit sau duplicat în grupul B.")
        c.note("verified", groups=2, draftsSubmitted=0, submissions=int(submitted))
        return submission_id

    def isolated(index, nodes):
        other = 1 - index
        forbidden = [GROUPS[other], *NAMES[other], groups[other][0], *groups[other][1],
                     groups[other][2], "token=", "://", *(row[3].split("token=", 1)[1] for row in groups)]
        require(not any(value in node.get(key, "") for node in nodes for key in ("text", "content-desc", "hint")
                        for value in forbidden), "Date din alt grup sau link privat expus.")

    def inspect(index, chosen):
        nodes = w.wait_page("Cine vine?", GROUPS[index], *NAMES[index])
        isolated(index, nodes)
        radios = [n for n in nodes if n.get("class") == "android.widget.RadioButton"]
        expected = {f"{name} · {w.SESSION} · {choice}": str(chosen and choice == selected).lower()
                    for name, selected in zip(NAMES[index], CHOICES[index]) for choice in OPTIONS}
        require(len(radios) == len(expected) and all(n.get("enabled") == n.get("checkable") == "true" for n in radios)
                and {n.get("content-desc"): n.get("checked") for n in radios} == expected,
                "Selecții moștenite din alt grup sau alegeri pierdute.")

    def open_form(index):
        # The localQa sender passes each URL through a private FIFO. Never restart
        # the app for B, otherwise clearing all state could hide a cross-group leak.
        g.share.private_share(groups[index][3], allow_resume=index == 0, separate_task=index == 1)
        isolated(index, c.screen("Pentru " + GROUPS[index]))
        c.click("Confirmă prezența")
        inspect(index, False)
        return foreground()

    def choose(index):
        for name, choice in zip(NAMES[index], CHOICES[index]):
            g.choose(name, choice)
        inspect(index, True)

    g.step("M071 · grupul A, schiță fără trimitere")
    verify()
    task_a = open_form(0)
    choose(0)
    g.capture("M071-draft-a")
    g.step("M071 · grupul B, formular gol în același proces")
    task_b = open_form(1)
    require(task_b[0] == task_a[0] and task_b[1] != task_a[1] and task_b[2] != task_a[2],
            "A doua invitație nu se află într-o activitate distinctă a aceluiași proces.")
    g.capture("M071-empty-b")
    verify()
    g.step("M071 · trimitere exclusiv pentru grupul B")
    choose(1)
    c.click("Trimite răspunsul")
    isolated(1, c.screen("Trimiți răspunsul?"))
    require(foreground() == task_b, "Instanța destinatarului s-a schimbat înainte de trimitere.")
    c.dialog_button("Trimite")
    nodes = w.wait_page("Cine vine?", GROUPS[1], "Răspuns trimis", *NAMES[1])
    isolated(1, nodes)
    g.capture("M181-saved-b")
    saved = verify(True)

    g.step("M071 · revenire la schița A, răspunsul B rămâne separat")
    c.local.shell("am", "task", "focus", task_a[2].decode("ascii"))
    inspect(0, True)
    require(foreground() == task_a and verify(True) == saved, "Schiță sau răspuns modificat la revenire.")
    g.capture("M071-return-a")
    login.qa.no_saved_session()
    # Close only this run's token-only site through the organizer API.
    login.stop_localqa()
    site = get("/invitation-site")
    require(site["workspaceId"] == base.split("/")[-1] and site["accessPolicy"] == "token_only"
            and site["status"] == "published" and site["published"]["id"] == version,
            "Versiunea sintetică nu mai este cea verificată.")
    closed = options.write(owner, base, "/invitation-site/unpublish", {}, version=site["version"])
    require(closed["id"] == site["id"] and closed["status"] == "unpublished",
            "Invitația sintetică nu a fost retrasă.")
    for _, _, _, url in groups:
        g.public_read(url, "rsvp/bootstrap", expired=True)


def run():
    require(not os.getenv("ADB_TRACE") and g.share.PKG == c.local.PKG == "ro.sarbato.mobile.localqa"
            and g.share.local.SERIAL == c.local.SERIAL == "emulator-5580"
            and re.fullmatch(r"a[0-9a-f]{6}@qa\.test", c.local.EMAIL), "Profil localQa incorect.")
    w.installed_apk()
    with qa.private_api(journey=True):
        c.rotation.preflight(HEIGHT)
        login.qa.no_saved_session()
        host, port = c.rotation.API
        require(host == "127.0.0.1" and port != 4000 and qa.api._BASE == f"http://{host}:{port}/api/v1",
                "API privată neidentificată.")
        with qa.new_account(c.local.EMAIL, c.local.PASSWORD) as (owner, _, messages), c.rotation.reverse(port):
            try:
                exercise(owner)
                if not qa.private_env():
                    require(qa.inbox(c.local.EMAIL) == messages, "Email suplimentar în Mailpit.")
            finally:
                login.stop_localqa()


if __name__ == "__main__":
    if len(sys.argv) != 2:
        sys.exit("android-guest-groups.py OUTPUT")
    c.target = Path(sys.argv[1])
    c.target.mkdir(parents=True, exist_ok=False)
    signal.signal(signal.SIGTERM, lambda *_: sys.exit(143))
    try:
        run()
        print("PASS M071 două grupuri separate, schiță în A și un singur răspuns în B.")
    except (Exception, SystemExit) as exc:
        frames = [f.lineno for f in traceback.extract_tb(exc.__traceback__) if f.filename == __file__]
        c.note("failure", error=type(exc).__name__, lines=frames)
        print("FAIL M071", c.stage, type(exc).__name__, frames)
        sys.exit(1)
    finally:
        (c.target / "audit.json").write_text(json.dumps(c.diagnostics, ensure_ascii=False, indent=2))
