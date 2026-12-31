#!/usr/bin/env python3
"""Private Android G12 menu assignments and allergy review with two synthetic RSVP answers."""
from http.client import HTTPConnection
from importlib.util import module_from_spec, spec_from_file_location
from pathlib import Path
from time import monotonic, sleep
from urllib.request import Request
from uuid import UUID, uuid4
import json
import re
import secrets
import signal
import sys
import traceback

sys.dont_write_bytecode = True
spec = spec_from_file_location("menu_runner", Path(__file__).with_name("android-budget-flow.py"))
runner = module_from_spec(spec)
spec.loader.exec_module(runner)
c, w, qa, require = runner.c, runner.w, runner.qa, runner.require
DETAIL = sys.argv[2:] == ["detail"]
HEIGHT = 1281 if DETAIL else 1055
CHILD = "Matei Stan"
ADULT_MENU, CHILD_MENU = "MeniuVerde", "MeniuJunior"
ALLERGY, DETAILS = "AluneTest", "DetaliuSintetic"
AUDIENCES = ("Toți", "Adulți", "Copii")
STATES = ("Schiță", "Activ", "Inactiv")
REVIEWS = ("Neverificat", "În verificare", "Confirmat cu furnizorul", "Rezolvat")


def fixture(owner):
    c.step("doi participanți sintetici și un răspuns privat fără distribuire")
    require(not qa.api._request(owner, "/workspaces"), "Contul nou nu este gol.")
    base, grants = w.prepare(owner, dated=True)
    require({"guest.read", "guest.write", "guest.read_sensitive", "menu.read", "menu.write",
             "menu.read_allergies", "menu.resolve_allergies", "rsvp.configure", "rsvp.read",
             "invitation.write", "invitation.publish", "invitation.manage_recipients"} <= grants,
            "Acces incomplet.")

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

    household = write("/households", {"name": c.GROUP, "side": "COMMON", "preferredLanguage": "ro"})
    household_id = str(UUID(household["id"]))
    people = []
    for name in (c.PERSON, CHILD):
        first, last = name.split()
        row = write("/guests", dict(householdId=household_id, firstName=first, lastName=last,
                                    preferredLanguage="ro", side="COMMON", email=None, phone=None,
                                    isChild=name == CHILD, isPlusOne=False, plusOneAllowed=False,
                                    needsTransport=False, needsAccommodation=False))
        people.append(str(UUID(row["id"])))
    form = write("/rsvp-form", {"config": dict(
        deadline=None, languages=["ro"], attendanceEnabled=True, perEventAttendance=True, allowEdits=True,
        plusOneQuestion=False, menuSelection=True, allergyCollection=True, accessibilityCollection=False,
        transportQuestion=False, accommodationQuestion=False, guestMessage=False)}, "PUT")
    write("/rsvp-form/publish", {}, version=form["version"])
    draft = write("/invitation-site/draft", {
        "slug": "qa-menu-" + secrets.token_hex(10), "accessPolicy": "TOKEN_ONLY",
        "availableLanguages": ["ro"], "defaultLanguage": "ro",
        "document": {"sections": [{"id": "hero", "type": "hero", "visible": True,
                                   "content": {"names": c.TITLE, "subtitle": "Programul zilei"}}]},
        "settings": {"template": "classic", "experience": {"enabled": True, "opening": "direct"}},
    }, "PUT")
    site = write("/invitation-site/publish", {}, version=draft["version"])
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
    # Only the private RSVP endpoint creates an allergy issue. Never open the link in
    # a browser, log it, or send an owner session to the public endpoint.
    host, port = c.rotation.API
    require(host == "127.0.0.1" and port != 4000 and qa.api._BASE == f"http://{host}:{port}/api/v1",
            "API locală neconfirmată.")
    connection = HTTPConnection(host, port, timeout=16)
    try:
        connection.request("GET", "/api/v1/guest/rsvp/bootstrap?" + link.split("?", 1)[1])
        response = connection.getresponse()
        require(response.status == 200, "Formularul local nu poate fi deschis.")
        data = json.load(response)
        require(data["household"]["id"] == household_id
                and {m["id"] for m in data["household"]["members"]} == set(people)
                and data["rsvp"]["submissionId"] is None, "Grup sau formular diferit.")
        event, = data["events"]
        require(event["title"] == w.SESSION, "Moment diferit.")
        moment = str(UUID(event["id"]))
        members = [dict(guestId=guest, events=[dict(eventId=moment, attendance="CONFIRMED")]) for guest in people]
        members[1].update(allergies=[ALLERGY], allergyDetails=DETAILS)
        answer = dict(token=link.split("token=", 1)[1], version=data["rsvp"]["version"],
                      idempotencyKey=str(uuid4()), members=members)
        connection.request("PUT", "/api/v1/guest/rsvp", json.dumps(answer), {"Content-Type": "application/json"})
        response = connection.getresponse()
        require(response.status == 200, "Răspunsul sintetic nu a fost salvat.")
        saved = json.load(response)
        require(saved["version"] == data["rsvp"]["version"] + 1,
                "Prima salvare RSVP nu a avansat versiunea inițială.")
        submission = (str(UUID(saved["id"])), saved["version"])
    finally:
        connection.close()
    return base, people, moment, submission


def select(label, options, choice):
    # The visible text may be a child of Spinner. Tap the enclosing selector,
    # then require the complete dropdown rather than matching the closed control.
    c.controls(label)
    nodes = c.rotation.snapshot()
    index, = [i for i, n in enumerate(nodes) if n.get("text") == label]
    spinner = next(n for n in nodes[index + 1:] if n.get("class") == "android.widget.Spinner")
    c.rotation.tap(spinner)
    deadline = monotonic() + 12
    while monotonic() < deadline:
        rows = [n for n in c.rotation.snapshot() if n.get("text") in options]
        if {n.get("text") for n in rows} == set(options):
            item, = [n for n in rows if n.get("text") == choice]
            c.rotation.tap(item)
            break
        sleep(.25)
    else:
        raise c.rotation.Failure("Lista de opțiuni nu este completă.")
    c.controls(choice)


def menus(count):
    nodes = w.wait_page("Meniuri", c.TITLE, "Alergii", "Adaugă meniu",
                        f"Selecții · {count}   Confirmări fără meniu · {2-count}")
    require(not any(value in n.get(key, "") for n in nodes for key in ("text", "content-desc")
                    for value in (ALLERGY, DETAILS)), "Datele sensibile apar în lista generală.")


def open_menus(count):
    w.enter_more()
    c.click("Logistică")
    w.wait_page("Logistică", c.TITLE, "Meniuri")
    c.click("Meniuri")
    menus(count)


def create_menu(name, audience):
    c.click("Adaugă meniu")
    w.wait_page("Adaugă meniu", "Nume", "Descriere")
    c.fill("Nume", name)
    select("Pentru cine", AUDIENCES, audience)
    select("Stare", STATES, "Activ")
    if DETAIL and audience == "Copii":
        c.fill("Preț pe porție, opțional", "250")
        c.fill("Furnizor, opțional", "CateringLocal")
    c.click("Salvează")
    menus(0)
    c.controls(name)


def assign(person, menu, other, count):
    c.click("Repartizează meniuri")
    w.wait_page("Repartizează meniuri", c.PERSON, CHILD)
    c.click(person)
    nodes = w.wait_page(person, menu)
    require(not any(n.get("text") == other for n in nodes), "Meniu nepotrivit oferit participantului.")
    c.click(menu)
    menus(count)


def issue(get, guest, status):
    item, = get("/allergy-issues")["items"]
    require(item["guestId"] == guest and item["guestName"] == CHILD and item["allergy"] == ALLERGY
            and item["details"] == DETAILS and item["status"] == status
            and bool(item["resolvedAt"]) == (status == "resolved"), "Raportare sau stare incorectă.")
    return item


def allergy_page(state):
    nodes = w.wait_page("Alergii", CHILD, "Actualizează starea")
    require(any(n.get("text", "").split() == [ALLERGY, *state.split(), DETAILS] for n in nodes),
            "Detaliile autorizate sau starea nu apar în fișă.")


def review(get, guest):
    c.step("M196 · examinare și rezolvare cu recitire după fiecare schimbare")
    original = issue(get, guest, "unreviewed")
    c.click("Alergii")
    allergy_page("Neverificat")
    c.capture("allergy")
    for choice, status in (("În verificare", "reviewing"), ("Rezolvat", "resolved")):
        c.click("Actualizează starea")
        w.wait_page(CHILD, "Stare", "Notă de rezolvare")
        select("Stare", REVIEWS, choice)
        if status == "resolved":
            c.fill("Notă de rezolvare", "VerificareTest")
        c.click("Salvează")
        allergy_page(choice)
        updated = issue(get, guest, status)
        require(original["id"] == updated["id"] and original["version"] < updated["version"],
                "Raportare duplicată sau neactualizată.")
        original = updated
    c.capture("resolved")


def audit(get, base, people, moment, submission):
    group, = get("/rsvp-dashboard")["items"]
    require((group["submission"]["id"], group["submission"]["version"]) == submission
            and {m["guestId"] for m in group["members"]} == set(people)
            and all(m["responses"] == [dict(eventId=moment, attendance="confirmed")] for m in group["members"]),
            "Confirmările s-au schimbat.")
    menus_data = get("/menus")["items"]
    selections = get("/guest-menu-selections")
    require(len(menus_data) == len(selections["items"]) == 2 and selections["missingMenus"] == 0,
            "Meniu lipsă sau selecție duplicată.")
    rows = []
    for guest, person, menu, audience in ((people[0], c.PERSON, ADULT_MENU, "adult"),
                                          (people[1], CHILD, CHILD_MENU, "child")):
        row, = [item for item in menus_data if item["name"] == menu]
        choice, = [item for item in selections["items"] if item["guestId"] == guest]
        require(base == "/workspaces/" + row["workspaceId"] and row["status"] == "active"
                and row["audience"] == audience and row["selections"] == 1
                and choice["guestName"] == person and choice["menuId"] == row["id"]
                and choice["menuName"] == menu and choice["source"] == "organizer",
                "Selecția nu corespunde persoanei sau evenimentului.")
        rows.extend((row, choice))
    rows.append(issue(get, people[1], "resolved"))
    require(not get("/campaigns")["items"] and len(get("/invitation-recipients")["items"]) == 1,
            "Campanie sau destinatari suplimentari.")
    c.note("verified", confirmed=2, assigned=2, resolved=1, campaigns=0)
    return tuple((row["id"], row["version"]) for row in rows)


def exercise(owner):
    c.sign_in()
    base, people, moment, submission = fixture(owner)

    def get(path):
        return qa.api._request(owner, base + path)

    require(not get("/menus")["items"] and get("/guest-menu-selections")["missingMenus"] == 2,
            "Situația inițială nu corespunde.")
    issue(get, people[1], "unreviewed")
    w.restore()
    c.step("M075 · meniuri active distincte pentru adulți și copii")
    open_menus(0)
    c.capture("missing-menus", HEIGHT)
    create_menu(ADULT_MENU, "Adulți")
    create_menu(CHILD_MENU, "Copii")
    assign(c.PERSON, ADULT_MENU, CHILD_MENU, 1)
    require(get("/guest-menu-selections")["missingMenus"] == 1, "Confirmare fără meniu neraportată.")
    assign(CHILD, CHILD_MENU, ADULT_MENU, 2)
    if DETAIL:
        c.step("M196 · o singură raportare la meniul copilului")
        def verify_details():
            child, = [item for item in get("/menus")["items"] if item["name"] == CHILD_MENU]
            require(child["priceMinor"] == 25000 and child["currency"] == "RON"
                    and child["vendorNameSnapshot"] == "CateringLocal", "Preț sau furnizor incorect.")
            c.click(ADULT_MENU)
            nodes = w.wait_page(ADULT_MENU, c.PERSON, "Editează meniul")
            require(not any(ALLERGY in node.get("text", "") or node.get("text") == "Alergii raportate"
                            for node in nodes), "Alergie din alt meniu.")
            c.back()
            menus(2)
            c.click(CHILD_MENU)
            nodes = w.wait_page(CHILD_MENU, CHILD, "Preț · 250,00 RON", "Furnizor · CateringLocal",
                                "Alergii raportate", ALLERGY + " · o persoană")
            require(not any(DETAILS in n.get("text", "") for n in nodes), "Notă sensibilă în detaliul meniului.")
        verify_details()
        c.capture("M196", HEIGHT)
        w.restore()
        open_menus(2)
        verify_details()
        c.capture("M196-restored", HEIGHT)
        w.restore()
        c.click("Schimbă evenimentul")
        w.wait_page("Evenimentele mele", c.TITLE)
        c.click("Deconectare")
        runner.login.welcome()
        runner.login.qa.no_saved_session()
        return
    c.capture("M075")
    c.click("Vezi lista pentru bucătărie")
    kitchen = w.wait_page("Lista pentru bucătărie", "Toate selecțiile · 2", "Confirmări fără meniu · 0")
    require(not any(value in n.get(key, "") for n in kitchen for key in ("text", "content-desc")
                    for value in (ALLERGY, DETAILS)), "Lista de bucătărie expune detaliile alergiei.")
    c.controls("Doar diferențe · 0")
    c.capture("kitchen")
    c.click("Doar diferențe · 0")
    c.controls("Nu există diferențe pentru această selecție.")
    c.click("Toate persoanele")
    c.controls("Doar diferențe · 0")
    c.back()
    menus(2)
    review(get, people[1])
    before = audit(get, base, people, moment, submission)
    c.step("repartizări și alergie rezolvată după repornire")
    w.restore()
    open_menus(2)
    c.click("Repartizează meniuri")
    w.wait_page("Repartizează meniuri", c.PERSON, CHILD, ADULT_MENU, CHILD_MENU)
    c.capture("restored-menus")
    c.back()
    menus(2)
    c.click("Alergii")
    allergy_page("Rezolvat")
    c.capture("restored-allergy")
    require(before == audit(get, base, people, moment, submission), "Repornirea a rescris datele.")
    w.restore()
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
        runner.run(exercise, HEIGHT)
        print("PASS M196, preț, furnizor, alergie filtrată și repornire." if DETAIL else "PASS meniuri adult și copil, alergie rezolvată și recitire după repornire.")
    except (Exception, SystemExit) as exc:
        frames = [f.lineno for f in traceback.extract_tb(exc.__traceback__)]
        c.note("failure", error=type(exc).__name__, lines=frames)
        print("FAIL meniuri", c.stage, type(exc).__name__, frames)
        sys.exit(1)
    finally:
        (c.target / "audit.json").write_text(json.dumps(c.diagnostics, ensure_ascii=False, indent=2))
