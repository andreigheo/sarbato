#!/usr/bin/env python3
"""Public Android journey against private NestJS. No distribution or external guest contact."""
from http.client import HTTPConnection
from importlib.util import module_from_spec, spec_from_file_location
from pathlib import Path
from urllib.request import Request
from uuid import UUID, uuid4
import json
import os
import re
import secrets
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


workspace = load("android-workspace-tour")
share = load("android-verification-link")
c = workspace.tour
qa, local, rotation, login, require = c.qa, c.local, c.rotation, c.login, c.require
c.TITLE = "Forumul" + secrets.token_hex(4)
GROUP = "Grupul Verde"
NAMES = ("Ana Test", "Mihai Test")
def rsvp_control(description, kind, checked=None):
    deadline = c.monotonic() + 16
    while c.monotonic() < deadline:
        nodes = [n for n in rotation.snapshot() if n.get("content-desc") == description and
                 n.get("class") == "android.widget." + kind and n.get("enabled") == "true"]
        if len(nodes) == 1 and (checked is None or nodes[0].get("checked") == checked):
            return nodes[0]
        c.sleep(.25)
    raise rotation.Failure("Opțiunea de participare nu este disponibilă.")


def choose(person, answer):
    label = f"{person} · {workspace.SESSION} · {answer}"
    rotation.tap(rsvp_control(label, "RadioButton"))
    rsvp_control(label, "RadioButton", "true")


HEIGHT = 1056 if sys.argv[2:] in (["extended"], ["manual"]) else 1055
ILLUSTRATED = sys.argv[2:] == ["illustrated"]
SECTION_CTA = "Trimite răspunsul grupului" if sys.argv[2:] == ["extended"] else None

def capture(name):
    c.capture(name, HEIGHT)


def step(label):
    c.stage = label
    c.note("step")
    print("Invitat · " + label, flush=True)


def fixture(owner, publish=None):
    require(not qa.api._request(owner, "/workspaces"), "Contul nou nu este gol.")
    base, _ = workspace.prepare(owner, dated=HEIGHT == 1056 or ILLUSTRATED)
    step("publicare privată și link manual")

    def write(path, body, method="POST", version=None):
        headers = {"Content-Type": "application/json", "X-CSRF-Token": qa.workspace.csrf(owner)}
        if method == "POST":
            headers["Idempotency-Key"] = str(uuid4())
        if version is not None:
            headers["If-Match"] = str(version)
        request = Request(qa.api._BASE + base + path, method=method, headers=headers,
                          data=json.dumps(body).encode())
        with owner.open(request, timeout=16) as response:
            require(response.status == (201 if method == "POST" else 200), "Scrierea fixture a eșuat.")
            return json.load(response)["data"]

    household = write("/households", {"name": GROUP, "side": "COMMON", "preferredLanguage": "ro"})
    household_id = str(UUID(household["id"]))
    people = []
    for name in NAMES:
        first, last = name.split()
        row = write("/guests", dict(householdId=household_id, firstName=first, lastName=last,
                                    preferredLanguage="ro", side="COMMON", email=None, phone=None,
                                    isChild=False, isPlusOne=False, plusOneAllowed=False,
                                    needsTransport=False, needsAccommodation=False))
        people.append(str(UUID(row["id"])))
    form = write("/rsvp-form", {"config": dict(
        deadline=None, languages=["ro"], attendanceEnabled=True, perEventAttendance=True, allowEdits=True,
        plusOneQuestion=False, menuSelection=False, allergyCollection=False, accessibilityCollection=False,
        transportQuestion=False, accommodationQuestion=False, guestMessage=HEIGHT == 1056)}, "PUT")
    write("/rsvp-form/publish", {}, version=form["version"])
    sections = [{"id": "hero", "type": "hero", "visible": True,
                 "content": {"names": c.TITLE, "subtitle": "Programul zilei"}}]
    if SECTION_CTA:
        sections.append({"id": "rsvp", "type": "rsvp", "visible": True, "content": {"buttonLabel": SECTION_CTA}})
    draft = write("/invitation-site/draft", {
        "slug": "qa-guest-" + secrets.token_hex(10), "accessPolicy": "TOKEN_ONLY",
        "availableLanguages": ["ro"], "defaultLanguage": "ro",
        "document": {"sections": sections},
        "settings": {"template": "bujor" if ILLUSTRATED else "classic", "experience": {"enabled": True, "opening": "direct"}},
    }, "PUT")
    site = publish(owner, base, draft) if publish else write("/invitation-site/publish", {}, version=draft["version"])
    version = str(UUID(site["published"]["id"]))
    require(site["accessPolicy"] == "token_only" and site["workspaceId"] == base.split("/")[-1],
            "Invitația nu este privată sau aparține altui spațiu.")
    recipients = write("/invitation-recipients", dict(householdIds=[household_id], guestIds=[],
                                                      invitationVersionId=version))
    recipient, = recipients["recipientIds"]
    recipient = str(UUID(recipient))
    entry, = write("/invitation-recipients/" + recipient + "/access-links", {"channels": ["MANUAL"]})["items"]
    link = entry["url"]
    require(entry["channel"] == "MANUAL" and re.fullmatch(
        r"http://127\.0\.0\.1:3000/guest\?token=[A-Za-z0-9_-]{43}", link), "Link manual local neconfirmat.")
    return base, household_id, people, recipient, version, link


def public_read(link, resource, expired=False):
    # Separate direct loopback connection, no owner cookie, proxy or redirect.
    host, port = rotation.API
    require(host == "127.0.0.1" and port != 4000 and resource in ("invitation", "rsvp/bootstrap"),
            "Destinație publică neașteptată.")
    connection = HTTPConnection(host, port, timeout=12)
    try:
        connection.request("GET", "/api/v1/guest/" + resource + "?" + link.split("?", 1)[1])
        response = connection.getresponse()
        data = json.load(response)
        if expired:
            require(response.status == 401 and data.get("code") == "TOKEN_INVALID", "Linkul încă este valabil.")
        else:
            require(response.status == 200, "Citire publică eșuată.")
        return data
    finally:
        connection.close()


def expire_fixture(user_id, base, household_id, recipient):
    # Manual links have no API expiry option. Set only the expiry of this fresh
    # fixture via the same development DatabaseService, owner context and RLS.
    # No link, token or account secret enters the program or command line.
    ids = [str(UUID(v)) for v in (user_id, base.split("/")[-1], household_id, recipient)]
    source = "const [userId,workspaceId,householdId,invitationRecipientId]=" + json.dumps(ids) + ";\n" + r"""
    const env = require('dotenv').parse(require('node:fs').readFileSync('../../.env'))
    const url = new URL(env.DATABASE_URL)
    if ((env.NODE_ENV ?? 'development') !== 'development' ||
        (env.DATABASE_PURPOSE ?? 'persistent-runtime') !== 'persistent-runtime' ||
        url.protocol !== 'postgresql:' || url.hostname !== '127.0.0.1' || url.hash ||
        !['', '?schema=public'].includes(url.search)) process.exit(2)
    const { DatabaseService } = require('./dist/common/database.service.js')
    const db = new DatabaseService({NODE_ENV:'development', DATABASE_PURPOSE:'persistent-runtime',
                                    DATABASE_URL:env.DATABASE_URL})
    async function expire() {
        await db.onModuleInit()
        try {
            await db.withContext({userId,workspaceId}, async tx => {
                const result = await tx.guestAccessGrant.updateMany({
                    where: {workspaceId, householdId, invitationRecipientId, channel:'MANUAL',
                            expiresAt:null, revokedAt:null, createdAt:{gte:new Date(Date.now()-900000)}},
                    data: {expiresAt:new Date(Date.now()-1000), version:{increment:1}}
                })
                if (result.count !== 1) throw Error()
            })
        } finally { await db.onModuleDestroy() }
        process.stdout.write('expired')
    }
    expire().catch(() => process.exit(2))
    """
    result = subprocess.run(["node", "--input-type=commonjs", "-"], input=source.encode(),
                            cwd=Path(__file__).resolve().parents[2] / "apps/api",
                            env={"PATH": os.environ["PATH"]}, timeout=18,
                            stdout=subprocess.PIPE, stderr=subprocess.DEVNULL)
    require(result.returncode == 0 and result.stdout == b"expired", "Expirarea sintetică nu a fost confirmată.")


def exercise(owner, user_id):
    base, household_id, people, recipient, version, link = fixture(owner)
    invitation = public_read(link, "invitation")
    event, = invitation["events"]
    require(invitation["household"]["id"] == household_id and invitation["invitation"]["baseVersionId"] == version
            and event["title"] == workspace.SESSION and event["rsvpEnabled"] is True
            and invitation["interaction"]["shouldPlayReveal"] is True, "Invitație inițială diferită.")
    event_id = str(UUID(event["id"]))

    def check_answers(expected, number, submission_id=None):
        dashboard = qa.api._request(owner, base + "/rsvp-dashboard")
        group, = dashboard["items"]
        require(group["householdId"] == household_id and {m["guestId"] for m in group["members"]} == set(people),
                "Alt grup sau alți membri în contul organizatorului.")
        if expected is None:
            require(group["submission"] is None, "A apărut un răspuns înainte de confirmare.")
        else:
            saved = group["submission"]
            require(saved["version"] == number and saved["source"] == "guest"
                    and (submission_id is None or saved["id"] == submission_id), "Versiune sau sursă RSVP incorectă.")
            for member in group["members"]:
                require(member["responses"] == [dict(eventId=event_id, attendance=expected[member["guestId"]])],
                        "Răspuns diferit în contul organizatorului.")
        return group["submission"]

    def verify_public(expected, number):
        data = public_read(link, "rsvp/bootstrap")
        rsvp = data["rsvp"]
        require(data["household"]["id"] == household_id and data["allowEdits"]
                and [m["id"] for m in data["household"]["members"]] == people
                and rsvp["version"] == number, "Formularul sau versiunea nu corespunde.")
        if expected is None:
            require(not rsvp["responses"] and rsvp["submissionId"] is None, "Formularul nu este gol.")
            check_answers(None, number)
            return None
        require(len(rsvp["responses"]) == len(expected) and all(
            row["eventId"] == event_id for row in rsvp["responses"]) and
            {row["guestId"]: row["attendance"] for row in rsvp["responses"]} == expected,
            "Participarea individuală nu a fost păstrată.")
        submission_id = str(UUID(rsvp["submissionId"]))
        check_answers(expected, number, submission_id)
        return submission_id

    step("M070 · invitația publicată și accesul fără cont")
    verify_public(None, 1)
    share.private_share(link)
    c.screen("Pentru " + GROUP)
    if ILLUSTRATED:
        require(invitation["invitation"]["settings"]["template"] == "bujor", "Model diferit.")
        c.sleep(1)
        capture("M025")
    c.inspect_controls((c.TITLE, "Programul zilei"))
    capture("M070")
    markers = public_read(link, "invitation")["interaction"]
    require(markers["invitationOpenedAt"] and markers["lastAccessedAt"] and not markers["shouldPlayReveal"],
            "Deschiderea nu a fost înregistrată.")
    login.qa.no_saved_session()
    step("M071 · două răspunsuri distincte și anulare")
    if SECTION_CTA:
        require(not any(n.get("text") == "Confirmă prezența" for n in rotation.snapshot()), "Acțiune dublată.")
        require(c.controls(SECTION_CTA).get("class") == "android.widget.Button", "Acțiunea personalizată este text static.")
    c.click(SECTION_CTA or "Confirmă prezența")
    c.screen("Cine vine?")
    c.inspect_controls(NAMES)
    choose(NAMES[0], "Particip")
    choose(NAMES[1], "Nu particip")
    capture("M071")
    c.click("Trimite răspunsul")
    c.dialog_button("Înapoi")
    rsvp_control(f"{NAMES[1]} · {workspace.SESSION} · Nu particip","RadioButton","true")
    verify_public(None, 1)
    step("M181 · confirmare și recitire în ambele roluri")
    c.click("Trimite răspunsul")
    c.dialog_button("Trimite")
    c.screen("Cine vine?")
    c.controls("Răspuns trimis")
    capture("M181")
    expected = dict(zip(people, ("confirmed", "declined")))
    submission_id = verify_public(expected, 2)
    if sys.argv[2:] == ["summary"]:
        # Keep the household mixed so both non-zero totals can be tested.
        login.stop_localqa()
        expire_fixture(user_id, base, household_id, recipient)
        public_read(link, "invitation", expired=True)
        try:
            summary(owner, base, people, submission_id, event_id)
            check_answers(expected, 2, submission_id)
        finally:
            c.failure_logout()
        return
    step("M182 · redeschidere și schimbarea unui singur răspuns")
    share.private_share(link)
    c.screen("Pentru " + GROUP)
    c.click(SECTION_CTA or "Confirmă prezența")
    c.screen("Cine vine?")
    c.controls("Răspuns trimis")
    rotation.tap(rsvp_control("Modifică pentru " + NAMES[1], "TextView"))
    c.screen("Modifică răspunsul")
    capture("M182")
    if HEIGHT == 1056:
        note = c.controls("Mesaj pentru gazde", editor=True)
        local.type_at(*c.intents.center(note), "Multumim")
        require(any(node.get("text") == "Multumim" for node in rotation.fields(rotation.snapshot())),
                "Mesajul nu apare în câmp.")
    rsvp_control(f"{NAMES[1]} · {workspace.SESSION} · Nu particip","RadioButton","true")
    choose(NAMES[1], "Particip")
    c.click("Salvează schimbarea")
    c.dialog_button("Trimite")
    c.screen("Cine vine?")
    c.controls("Răspuns trimis")
    expected[people[1]] = "confirmed"
    require(verify_public(expected, 3) == submission_id, "A fost creată o a doua confirmare.")
    if HEIGHT == 1056:
        require(public_read(link, "rsvp/bootstrap")["rsvp"]["message"] == "Multumim",
                "Mesajul către organizator nu a persistat.")
        c.click("Adaugă în calendar")
        c.screen("Deschizi calendarul?")
        c.dialog_button("Renunță")
        require(verify_public(expected, 3) == submission_id, "Anularea calendarului a schimbat răspunsul.")
    step("M072 · ghidul zilei")
    c.click("Înapoi la invitație")
    c.screen("Pentru " + GROUP)
    c.click("Ghidul zilei")
    nodes = c.screen("Ghidul zilei")
    capture("M072")
    c.inspect_controls(("Anunțuri și acces", "Locul meu și transportul", "Răspunsul meu"), nodes)
    c.inspect_text("Poți modifica răspunsul.", workspace.SESSION)
    step("expirarea aceluiași link și refuzul accesului")
    login.stop_localqa()
    expire_fixture(user_id, base, household_id, recipient)
    for endpoint in ("invitation", "rsvp/bootstrap"):
        public_read(link, endpoint, expired=True)
    share.private_share(link)
    nodes = c.screen("Redeschide invitația")
    require(not any(n.get("text") in (GROUP, c.TITLE, *NAMES, "Confirmă prezența", "Ghidul zilei") for n in nodes),
            "Datele invitației au rămas vizibile.")
    c.controls("Închide")
    capture("expired")
    c.click("Închide")
    check_answers(expected, 3, submission_id)
    require(not qa.api._request(owner, base + "/campaigns")["items"], "A apărut o campanie neașteptată.")
    login.qa.no_saved_session()
    if sys.argv[2:] == ["manual"]:
        try:
            manual(owner, base, people, submission_id, event_id)
        finally:
            c.failure_logout()


def organizer_overview(initial=False):
    if initial:
        c.sign_in(c.TITLE)
        c.click(c.TITLE)
        workspace.home()
    else:
        workspace.restore()
    c.click("Participanți")
    c.screen("Persoane", "Button")
    c.click("Confirmări")


def summary(owner, base, people, submission_id, event_id):
    step("M073 · grup cu un răspuns afirmativ și un refuz")
    route = base + "/rsvp-dashboard"
    before = qa.api._request(owner, route)
    group, = before["items"]
    moment, = before["events"]
    totals = before["summary"]
    expected = dict(totalGuests=2, totalHouseholds=1, respondedHouseholds=1, confirmed=1, declined=1,
                    unsure=0, noResponse=0, mixed=0, incomplete=0, menuIncomplete=0,
                    transportRequested=0, accommodationRequested=0)
    require(group["submission"]["id"] == submission_id and group["submission"]["version"] == 2
            and moment["id"] == event_id and group["status"] == "mixed"
            and all(totals[k] == v for k, v in expected.items())
            and {m["guestId"]: m["status"] for m in group["members"]}
            == dict(zip(people, ("confirmed", "declined"))), "Totalurile nu corespund participanților.")
    grants = set(qa.api._request(owner, base + "/bootstrap")["membership"]["capabilities"])

    def overview():
        nodes = c.screen("1 din 2")
        require(any(n.get("text") == "Confirmări" and n.get("selected") == "true" for n in nodes)
                and any(n.get("text") == "Fără răspuns" for n in nodes)
                and any(n.get("text") == "0" for n in nodes), "Rezumat incomplet.")
        buttons = {n.get("content-desc"): n for n in nodes if n.get("clickable") == "true"}
        require({"Participă · 1", "Nu participă · 1"} <= buttons.keys()
                and "Fără răspuns · 0" not in buttons, "Totaluri inaccesibile sau categorie goală activă.")
        return buttons

    organizer_overview(initial=True)
    buttons = overview()
    capture("M073")
    for index, (label, name) in enumerate(zip(("Participă", "Nu participă"), NAMES)):
        rotation.tap(buttons[label + " · 1"])
        nodes = workspace.wait_page(label, name, GROUP)
        require(not any(n.get("text") == NAMES[1-index] for n in nodes), "Filtrul a inclus altă persoană.")
        capture(("summary-confirmed", "summary-declined")[index])
        c.back()
        buttons = overview()
    if "seating.read" in grants:
        require(not qa.api._request(owner, base + "/seating-plans")["items"], "Plan de mese neașteptat.")
        c.click("Plan de mese")
        workspace.wait_page("Planul meselor", c.TITLE, "Nu ai creat încă un plan de mese.")
        capture("summary-seating")
        organizer_overview()
        overview()
    if "menu.read" in grants:
        # The RSVP form has menuSelection disabled. The menu inventory still
        # counts confirmed guests without a selection independently of that form.
        menus = qa.api._request(owner, base + "/guest-menu-selections")
        require(not menus["items"] and menus["missingMenus"] == 1, "Selecții de meniu neașteptate.")
        c.click("Meniuri")
        workspace.wait_page("Meniuri", c.TITLE, "Selecții · 0   Confirmări fără meniu · 1")
        capture("summary-menus")
    organizer_overview()
    overview()
    c.click(GROUP)
    workspace.wait_page(GROUP, *NAMES)
    for status in ("Participă", "Nu participă"):
        c.controls(workspace.SESSION + " · " + status)
    c.controls("Sursa răspunsului · Participant")
    require(qa.api._request(owner, route) == before and not qa.api._request(owner, base + "/campaigns")["items"],
            "Consultarea sumarului a modificat răspunsurile sau a creat o campanie.")


def manual(owner, base, people, submission_id, event_id):
    step("M192 · corecție manuală după expirarea linkului")
    organizer_overview(initial=True)
    c.screen("2 din 2")
    c.click(GROUP)
    workspace.wait_page(GROUP, *NAMES)
    c.controls("Sursa răspunsului · Participant")
    c.controls("Multumim")
    c.click("Confirmare manuală")
    workspace.wait_page("Confirmare manuală", NAMES[0], workspace.SESSION)

    def choose_field(caption, current, value):
        # The same moment is rendered once per person. Use the first caption
        # beneath the first member, and bring the source spinner fully onscreen.
        c.controls(current)
        nodes = rotation.snapshot()
        start = next(i for i, n in enumerate(nodes) if n.get("text") == caption)
        picker = next(n for n in nodes[start + 1:] if n.get("class") == "android.widget.Spinner")
        if caption == workspace.SESSION:
            require(any(n.get("text") == NAMES[0] for n in nodes[:start]), "Alt membru în editor.")
        rotation.tap(picker)
        deadline = c.monotonic() + 12
        while c.monotonic() < deadline:
            options = [n for n in rotation.snapshot() if n.get("text") in (current, value)]
            if {n.get("text") for n in options} == {current, value}:
                option, = [n for n in options if n.get("text") == value]
                rotation.tap(option)
                c.controls(value)
                return
            c.sleep(.25)
        raise rotation.Failure("Opțiunea de corecție nu este disponibilă.")

    choose_field(workspace.SESSION, "Participă", "Nehotărât")
    choose_field("Sursă", "Alege sursa", "Telefon")
    c.fill("Motivul corecției", "Reconfirmare")
    capture("M192")

    def verify(changed):
        data = qa.api._request(owner, base + "/rsvp-dashboard")
        group, = data["items"]
        record = group["submission"]
        require(record["id"] == submission_id and record["version"] == 3 + int(changed)
                and record["source"] == ("admin_override" if changed else "guest")
                and record["message"] == "Multumim", "Versiune, mesaj sau sursă incorectă.")
        expected = {people[0]: "unsure" if changed else "confirmed", people[1]: "confirmed"}
        require({row["guestId"]: row["responses"] for row in group["members"]} ==
                {key: [dict(eventId=event_id, attendance=value)] for key, value in expected.items()}
                and data["summary"]["confirmed"] == 2 - int(changed)
                and data["summary"]["unsure"] == int(changed),
                "Răspuns schimbat pentru persoana greșită.")

    c.click("Salvează răspunsul")
    nodes = c.screen("Corectezi confirmările?")
    require(any(all(part in n.get("text", "") for part in (
                    "își pierd opțiunile de meniu, transport și cazare", NAMES[0] + " · " + workspace.SESSION,
                    "Participă → Nehotărât", "Sursă · Telefon"))
                and NAMES[1] not in n.get("text", "") for n in nodes),
            "Rezumatul trebuie să indice numai persoana schimbată, sursa și consecințele.")
    capture("M192-confirm")
    c.dialog_button("Anulează")
    verify(False)
    c.click("Salvează răspunsul")
    c.screen("Corectezi confirmările?")
    c.dialog_button("Salvează")
    c.controls("Sursa răspunsului · Organizator")
    verify(True)
    organizer_overview()
    c.screen("1 din 2")
    c.click(GROUP)
    workspace.wait_page(GROUP, *NAMES)
    c.controls(workspace.SESSION + " · Nehotărât")
    c.controls("Sursa răspunsului · Organizator")
    c.click("Istoricul confirmărilor")
    workspace.wait_page("Activitate", "Toate categoriile")
    # The activity projection is asynchronous and may not yet be populated.
    items = qa.api._request(owner, base + "/activity?limit=50&category=rsvp")["items"]
    require(all(row["category"] == "rsvp" for row in items), "Istoric nefiltrat.")
    correction = "Organizatorul a corectat un răspuns RSVP."
    projected = [row for row in items if row["entityId"] == submission_id and row["summary"] == correction]
    require(len(projected) <= 1, "Corecția apare de mai multe ori în istoric.")
    if projected:
        # Refresh after the read to allow for a projection that arrived while
        # the previous page was loading.
        organizer_overview()
        c.click(GROUP)
        c.click("Istoricul confirmărilor")
        c.controls(correction)
    print("M192 · corecție în istoricul asincron", "vizibilă" if projected else "încă neproiectată", flush=True)
    capture("manual-history")
    verify(True)


def run():
    workspace.installed_apk()
    require(share.PKG == local.PKG and share.local.SERIAL == local.SERIAL, "Expeditor QA incorect.")
    c.target.mkdir(parents=True, exist_ok=False)
    with qa.private_api(journey=True):
        rotation.preflight(HEIGHT)
        login.qa.no_saved_session()
        host, port = rotation.API
        require(host == "127.0.0.1" and port != 4000 and qa.api._BASE == f"http://{host}:{port}/api/v1",
                "API privată neidentificată.")
        with qa.new_account(local.EMAIL, local.PASSWORD) as (owner, user_id, _), rotation.reverse(port):
            try:
                exercise(owner, user_id)
            finally:
                login.stop_localqa()
    if sys.argv[2:] == ["summary"]:
        print("PASS M073 · sumar, totaluri, selecții și recitire fără modificări.", flush=True)
    else:
        print("PASS invitat · publicare privată, RSVP reluat, ghid, expirare și recitire.", flush=True)


if __name__ == "__main__":
    c.target = Path(sys.argv[1])
    signal.signal(signal.SIGTERM, lambda *_: sys.exit(143))
    try:
        run()
    except (Exception, SystemExit) as exc:
        frames = [str(x.lineno) for x in traceback.extract_tb(exc.__traceback__) if x.filename == __file__]
        print("FAIL invitat", c.stage, type(exc).__name__, "→".join(frames), flush=True)
        sys.exit(1)
