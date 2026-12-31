#!/usr/bin/env python3
"""M179–183 · conditional organizer preview and individual RSVP options on private NestJS."""
from datetime import datetime, timedelta, timezone
from importlib.util import module_from_spec, spec_from_file_location
from pathlib import Path
from urllib.request import Request
from uuid import UUID, uuid4
import json
import signal
import sys
import traceback

sys.dont_write_bytecode = True
spec = spec_from_file_location("options_guest", Path(__file__).with_name("android-guest-flow.py"))
g = module_from_spec(spec)
spec.loader.exec_module(g)
c, w, qa, login, require = g.c, g.workspace, g.qa, g.login, g.require
# Keep the dated guest fixture on either reference profile. The launcher owns display changes.
g.HEIGHT = 1056
ORGANIZER = sys.argv[2:] == ["organizer"]
GROUP_MENUS = sys.argv[2:] == ["group-menus"]
HEIGHT = 1055 if GROUP_MENUS else 1058 if ORGANIZER else 1056
ADULT, CHILD = g.NAMES
MENUS = ("Vegetarian", "Clasic") if GROUP_MENUS else ("MeniuVerde", "MeniuJunior")
ALLERGIES = ("AluneTest", "SoiaTest")
TRANSPORT, ROOM = "Am nevoie de transport", "Am nevoie de cazare"
ALLERGY_FIELD = "Alergii, câte una pe rând"
OPTIONS = {"Alegere meniu": "menuSelection", "Alergii": "allergyCollection",
           "Transport": "transportQuestion", "Cazare": "accommodationQuestion"}
CLOSED = "Termenul de confirmare a trecut."


def write(owner, base, path, body, method="POST", version=None):
    headers = {"Content-Type": "application/json", "X-CSRF-Token": qa.workspace.csrf(owner)}
    if method == "POST":
        headers["Idempotency-Key"] = str(uuid4())
    if version is not None:
        headers["If-Match"] = str(version)
    request = Request(qa.api._BASE + base + path, method=method, headers=headers, data=json.dumps(body).encode())
    with owner.open(request, timeout=16) as response:
        require(response.status == (201 if method == "POST" else 200), "Datele de test nu au fost salvate.")
        return json.load(response)["data"]


def capture(label):
    c.capture(label, HEIGHT)


def labels():
    return {n.get("text", "") for n in c.local.snapshot() if n.get("package") == c.local.PKG}


def check(label, state, toggle=False):
    option = c.controls(label)
    require(option.get("checkable") == "true" and option.get("checked") == str(state).lower(),
            "Opțiunea nu are starea așteptată.")
    if toggle:
        c.rotation.tap(option)
        check(label, not state)


def hidden():
    texts = labels()
    require(not texts.intersection({ROOM, TRANSPORT, ALLERGY_FIELD, "Meniu"})
            and not any(text.startswith("Meniu · ") for text in texts), "Opțiuni afișate fără participare.")


def configure(owner, base):
    g.step("M179 · organizatorul configurează opțiunile condiționale")
    form = lambda: qa.api._request(owner, base + "/rsvp-form")
    before = form()
    w.restore()
    w.enter_more()
    c.click("Destinatari și răspunsuri")
    w.wait_page("Distribuire", "Formular publicat · v1")
    c.click("Confirmări RSVP")
    c.screen("Formular RSVP")
    capture("M178")
    for caption in OPTIONS:
        check(caption, False, toggle=True)
    if ORGANIZER:
        check("Însoțitor, dacă este permis", False, toggle=True)
        c.click("Întrebare")
        w.wait_page("Întrebare nouă", "Ai nevoie de transport?", "Da / Nu · opțional")
        capture("M179")
        check("Include în formular", True, toggle=True)
        c.click("Anulează")
        w.wait_page("Formular RSVP", c.TITLE)
        check("Transport", True)
    g.step("M180 · previzualizare condițională fără răspuns")
    c.click("Testează formularul")
    w.wait_page("Test formular", "Previzualizare fără salvarea răspunsurilor", w.SESSION)
    c.click("Nu particip")
    hidden()
    c.click("Particip")
    check(TRANSPORT, False)
    check(ROOM, False)
    c.controls(ALLERGY_FIELD, editor=True)
    capture("M180")
    if ORGANIZER:
        permission = "Testez un grup care permite însoțitor"
        extra = "Vin cu un însoțitor"
        check(permission, False)
        require(extra not in labels(), "Însoțitor oferit fără permisiune.")
        check(permission, False, toggle=True)
        check(extra, False, toggle=True)
        c.fill("Prenumele însoțitorului", "NumeTest")
        c.fill(ALLERGY_FIELD, "AluneTest")
        check(TRANSPORT, False, toggle=True)
        c.click("Verifică răspunsul de test")
        summary = labels()
        require(any("Însoțitor · Da" in line and "Transport · Da" in line and
                    "Alergii menționate · 1" in line and "NumeTest" not in line and "AluneTest" not in line
                    for line in summary), "Sumar incorect sau cu date private.")
        capture("M180-summary")
        c.dialog_button("Am înțeles")
        check(permission, True, toggle=True)
        c.click("Nu particip")
        hidden()
        c.click("Verifică răspunsul de test")
        summary = next(line for line in labels() if "Test local." in line)
        require("Nu particip" in summary and not any(k in summary for k in ("Însoțitor", "Transport", "Alergii")),
                "Sumarul include întrebările ascunse.")
        c.dialog_button("Am înțeles")
    c.click("Înapoi la formular")
    c.screen("Formular RSVP")
    recipient, = qa.api._request(owner, base + "/invitation-recipients")["items"]
    group, = qa.api._request(owner, base + "/rsvp-dashboard")["items"]
    require(form() == before and not group["submission"]
            and all(recipient[field] is None for field in ("openedAt", "lastAccessedAt", "rsvpCompletedAt")),
            "Previzualizarea a modificat datele invitatului.")
    c.click("Salvează schița")
    c.screen("Schița a fost salvată.")
    c.dialog_button("Am înțeles")
    draft = form()
    require(before["published"] == draft["published"] and draft["draft"]["versionNumber"] == 2
            and all(draft["draft"]["config"][key] is True for key in OPTIONS.values()),
            "Schița nu a păstrat întrebările.")
    c.click("Publică schița salvată")
    c.dialog_button("Anulează")
    require(form() == draft, "Publicare aplicată după anulare.")
    c.click("Publică schița salvată")
    c.dialog_button("Publică")
    w.wait_page("Distribuire", "Formular publicat · v2")
    live = form()
    require(live["published"]["id"] == draft["draft"]["id"], "Altă versiune publicată.")
    w.restore()
    c.click("Schimbă evenimentul")
    w.wait_page("Evenimentele mele", c.TITLE)
    c.click("Deconectare")
    login.welcome()
    login.qa.no_saved_session()
    return live


def open_rsvp(link):
    g.share.private_share(link)
    c.screen("Pentru " + g.GROUP)
    c.click("Confirmă prezența")
    c.screen("Cine vine?")
    login.qa.no_saved_session()


def pick_menu(i):
    c.click("Meniu · Fără selecție")
    c.controls(MENUS[i])
    require(MENUS[1 - i] not in labels(), "Meniu pentru altă categorie de vârstă.")
    c.click(MENUS[i])
    c.controls("Meniu · " + MENUS[i])


def edit(name):
    c.controls(name)
    c.rotation.tap(g.rsvp_control("Modifică pentru " + name, "TextView"))
    c.screen("Modifică răspunsul")
    c.controls(name)
    require(not set(g.NAMES).difference([name]).intersection(labels()), "Se editează și altă persoană.")


def submit(button):
    c.click(button)
    c.dialog_button("Trimite")
    c.controls("Răspuns trimis")


def exercise(owner, user):
    c.sign_in()
    base, household, people, recipient, _, link = g.fixture(owner)
    account, = qa.api._request(owner, "/workspaces")
    require(base == "/workspaces/" + account["id"] and account["title"] == c.TITLE
            and {"guest.read", "guest.write", "menu.write", "menu.read_allergies", "rsvp.configure",
                 "rsvp.read", "invitation.manage_recipients"} <= set(account["capabilities"]),
            "Spațiu sau drepturi incorecte.")
    path = "/guests/" + people[1]
    person = qa.api._request(owner, base + path)
    require(person["householdId"] == household and person["id"] == people[1], "Altă persoană.")
    child = write(owner, base, path, {"isChild": True}, "PATCH", person["version"])
    require(child["isChild"] is True, "Categoria copil nu s-a păstrat.")
    menus = [str(UUID(write(owner, base, "/menus", {"name": name, "status": "ACTIVE",
                 "audience": audience, "position": i})["id"]))
             for i, (name, audience) in enumerate(zip(MENUS, ("ADULT", "CHILD")))]
    if ORGANIZER:
        live = configure(owner, base)
    else:
        existing = qa.api._request(owner, base + "/rsvp-form")
        config = dict(existing["published"]["config"], **{key: True for key in OPTIONS.values()})
        if GROUP_MENUS:
            config.update(transportQuestion=False, accommodationQuestion=False, guestMessage=False)
        draft = write(owner, base, "/rsvp-form", {"config": config}, "PUT", existing["version"])
        write(owner, base, "/rsvp-form/publish", {}, version=draft["version"])
        live = qa.api._request(owner, base + "/rsvp-form")
        w.restore()
        c.click("Schimbă evenimentul")
        w.wait_page("Evenimentele mele", c.TITLE)
        c.click("Deconectare")
        login.welcome()
        login.qa.no_saved_session()
    public = lambda: g.public_read(link, "rsvp/bootstrap")
    data = public()
    event, = data["events"]
    require(data["allowEdits"] and event["title"] == w.SESSION and event["rsvpEnabled"]
            and data["household"]["id"] == household and data["rsvp"]["submissionId"] is None
            and [m["isChild"] for m in data["household"]["members"]] == [False, True]
            and {m["id"] for m in data["menus"]} == set(menus)
            and all(data["rsvpConfig"][k] == live["published"]["config"][k] for k in OPTIONS.values()),
            "Formularul invitatului nu corespunde.")
    if GROUP_MENUS:
        require(data["rsvpConfig"]["menuSelection"] and data["rsvpConfig"]["allergyCollection"]
                and not any(data["rsvpConfig"][k] for k in ("transportQuestion", "accommodationQuestion", "guestMessage")),
                "Nu este configurația cu meniuri din M071.")
        g.step("M071 · două persoane cu meniuri și câmpuri de alergii, fără trimitere")
        open_rsvp(link)
        for i, person in enumerate((ADULT, CHILD)):
            g.choose(person, "Particip")
            pick_menu(i)
        c.local.shell("input", "swipe", "482", "255", "482", "930", "460")
        c.sleep(.65)
        visible = labels()
        capture("M071")
        require({"Cine vine?", ADULT, CHILD, ALLERGY_FIELD, *("Meniu · " + name for name in MENUS)} <= visible,
                "Nu se văd ambele meniuri pe ecranul M071.")
        c.controls("Trimite răspunsul")
        require(public()["rsvp"]["submissionId"] is None, "A apărut un răspuns nesolicitat.")
        login.stop_localqa()
        g.expire_fixture(user, base, household, recipient)
        g.public_read(link, "rsvp/bootstrap", expired=True)
        return
    require(all(data["rsvpConfig"][k] for k in OPTIONS.values()), "Opțiuni lipsă.")
    if ORGANIZER:
        require(data["rsvpConfig"]["plusOneQuestion"] and not qa.api._request(owner, base + "/campaigns")["items"],
                "Configurare însoțitor sau distribuire incorectă.")
        g.expire_fixture(user, base, household, recipient)
        g.public_read(link, "rsvp/bootstrap", expired=True)
        return
    moment = str(UUID(event["id"]))

    def verify(version, previous=None):
        data = public()
        rsvp = data["rsvp"]
        group, = qa.api._request(owner, base + "/rsvp-dashboard")["items"]
        require(group["householdId"] == household == data["household"]["id"] and data["allowEdits"]
                and rsvp["version"] == version == group["submission"]["version"]
                and rsvp["submissionId"] == group["submission"]["id"] and group["submission"]["source"] == "guest"
                and (previous is None or rsvp["submissionId"] == previous), "Alt răspuns sau versiune.")
        confirmed = (version < 4, version >= 3)
        selections = {people[i]: menus[i] for i in range(2) if confirmed[i]}
        require(len(rsvp["selections"]) == len(selections)
                and {m["guestId"]: m["menuId"] for m in rsvp["selections"]} == selections,
                "Selecția meniurilor nu corespunde.")
        require(len(rsvp["responses"]) == 2 and len(group["members"]) == 2, "Grup diferit.")
        for i, key in enumerate(people):
            member, = (m for m in data["household"]["members"] if m["id"] == key)
            saved, = (m for m in group["members"] if m["guestId"] == key)
            attendance = "confirmed" if confirmed[i] else "declined"
            require(saved["menuId"] == selections.get(key) and saved["menuName"] == (MENUS[i] if confirmed[i] else None)
                    and member["needsTransport"] == saved["needsTransport"] == (i == 0 and confirmed[i])
                    and member["needsAccommodation"] == saved["needsAccommodation"] == (i == 1 and confirmed[i])
                    and member["allergies"] == ([ALLERGIES[i]] if i == 0 or version >= 3 else [])
                    and saved["responses"] == [dict(eventId=moment, attendance=attendance)]
                    and dict(guestId=key, eventId=moment, attendance=attendance) in rsvp["responses"],
                    "Opțiunile unei persoane au fost pierdute sau transferate.")
        issues = qa.api._request(owner, base + "/allergy-issues")["items"]
        require(len(issues) == (1 if version == 2 else 2) and
                {(item["guestId"], item["allergy"]) for item in issues} ==
                {(key, ALLERGIES[i]) for i, key in enumerate(people) if not i or version >= 3},
                "Raportările de alergii nu corespund.")
        c.note("verified", version=version, menus=len(selections), people=2, issues=len(issues))
        return str(UUID(rsvp["submissionId"]))

    g.step("M181 · adult cu transport, copil absent, anulare și confirmare")
    open_rsvp(link)
    c.controls(CHILD)
    g.choose(CHILD, "Nu particip")
    hidden()
    g.choose(ADULT, "Nu știu încă")
    hidden()
    g.choose(ADULT, "Particip")
    check(TRANSPORT, False, toggle=True)
    check(ROOM, False)
    pick_menu(0)
    c.fill(ALLERGY_FIELD, ALLERGIES[0])
    c.click("Trimite răspunsul")
    c.dialog_button("Înapoi")
    require(public()["rsvp"]["submissionId"] is None, "Anularea a transmis răspunsul.")
    submit("Trimite răspunsul")
    capture("M181")
    submission = verify(2)

    g.step("M182 · răspunsul copilului, cu meniu și cazare, după repornire")
    open_rsvp(link)
    c.controls("Răspuns trimis")
    edit(CHILD)
    hidden()
    g.choose(CHILD, "Particip")
    check(TRANSPORT, False)
    check(ROOM, False, toggle=True)
    pick_menu(1)
    c.fill(ALLERGY_FIELD, ALLERGIES[1])
    capture("M182")
    submit("Salvează schimbarea")
    verify(3, submission)
    edit(ADULT)
    check(TRANSPORT, True)
    check(ROOM, False)
    c.controls("Meniu · " + MENUS[0])
    allergy = c.controls(ALLERGY_FIELD, editor=True)
    require(allergy.get("text") == ALLERGIES[0], "Alergia nu a fost reîncărcată.")
    c.local.type_at(*c.intents.center(allergy), "Modificare")
    require("Modificare" in c.controls(ALLERGY_FIELD, editor=True).get("text", ""), "Modificare locală absentă.")
    c.controls(ADULT)
    g.choose(ADULT, "Nu particip")
    hidden()
    submit("Salvează schimbarea")
    verify(4, submission)

    g.step("M183 · termen depășit în timpul editării")
    edit(CHILD)
    check(ROOM, True)
    c.controls("Meniu · " + MENUS[1])
    require(c.controls(ALLERGY_FIELD, editor=True).get("text") == ALLERGIES[1], "Alergie modificată.")
    # New immutable form version. This deliberately makes the active editor stale.
    cutoff = (datetime.now(timezone.utc) - timedelta(days=1)).isoformat(timespec="seconds").replace("+00:00", "Z")
    config = dict(live["published"]["config"], deadline=cutoff, closedMessage=CLOSED)
    draft = write(owner, base, "/rsvp-form", {"config": config}, "PUT", live["version"])
    write(owner, base, "/rsvp-form/publish", {}, version=draft["version"])
    closed = public()
    require(not closed["allowEdits"] and closed["closedMessage"] == CLOSED and closed["rsvp"]["submissionId"] is None,
            "Versiunea cu termen depășit a rămas editabilă.")
    c.click("Salvează schimbarea")
    c.dialog_button("Trimite")
    c.screen("Organizatorul a închis formularul.")
    c.dialog_button("Recitește răspunsurile")
    c.controls(CLOSED)
    capture("M183")
    c.click("Contactează gazdele")
    c.controls("Nu este publicat un număr de telefon. Răspunde mesajului prin care ai primit invitația.")
    capture("M183-contact")
    c.click("Înapoi la formular")
    c.controls(CLOSED)
    require(public()["rsvp"] == closed["rsvp"], "Consultarea contactelor a modificat răspunsul.")
    open_rsvp(link)
    c.controls(CLOSED)
    require(not labels().intersection({"Particip", "Modifică răspunsul", "Trimite răspunsul"})
            and public()["rsvp"] == closed["rsvp"], "Răspuns nou după închidere.")
    require(not qa.api._request(owner, base + "/campaigns")["items"], "A apărut o campanie.")
    login.stop_localqa()
    g.expire_fixture(user, base, household, recipient)
    g.public_read(link, "rsvp/bootstrap", expired=True)


def run():
    w.installed_apk()
    require(g.share.PKG == c.local.PKG and g.share.local.SERIAL == c.local.SERIAL, "Expeditor QA incorect.")
    c.target.mkdir(parents=True, exist_ok=False)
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
            except (Exception, SystemExit):
                try:
                    c.failure_logout()
                except (Exception, SystemExit):
                    c.note("logout-not-confirmed")
                raise
            finally:
                login.stop_localqa()
    print("PASS M071 · meniuri distincte, fără trimitere." if GROUP_MENUS else
          "PASS M178–180 · întrebări, însoțitor și sumar fără răspuns." if ORGANIZER else
          "PASS M181–183 · opțiuni condiționale, meniuri, alergii, transport, cazare și termen.", flush=True)


if __name__ == "__main__":
    c.target = Path(sys.argv[1])
    signal.signal(signal.SIGTERM, lambda *_: sys.exit(143))
    try:
        run()
    except (Exception, SystemExit) as exc:
        frames = [str(x.lineno) for x in traceback.extract_tb(exc.__traceback__) if x.filename == __file__]
        print("FAIL opțiuni RSVP", c.stage, type(exc).__name__, "→".join(frames), flush=True)
        sys.exit(1)
