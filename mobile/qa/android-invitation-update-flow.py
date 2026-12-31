#!/usr/bin/env python3
"""M169–171. Same private manual link across revision, cancellation and unpublish."""
from copy import deepcopy
from importlib.util import module_from_spec, spec_from_file_location
from pathlib import Path
from urllib.request import Request
from uuid import UUID
import json
import signal
import sys
import traceback

sys.dont_write_bytecode = True
spec = spec_from_file_location("attendance", Path(__file__).with_name("android-attendance-flow.py"))
attendance = module_from_spec(spec)
spec.loader.exec_module(attendance)
runner, guest = attendance.runner, attendance.guest
c, w, qa, require = runner.c, runner.w, runner.qa, runner.require
HEIGHT = 1056
guest.ILLUSTRATED = True
SITE = "/invitation-site"
UPDATE = "Programul actualizat al conferinței"


def second_draft(owner, base, site):
    require(site["status"] == "published" and site["accessPolicy"] == "token_only"
            and site["workspaceId"] == base.split("/")[-1] and site["draft"] == site["published"]
            and site["published"]["versionNumber"] == 1, "Invitația inițială nu este cea privată de test.")
    document = deepcopy(site["draft"]["document"])
    hero, = document["sections"]
    require(hero["type"] == "hero" and hero["content"]["names"] == c.TITLE
            and hero["content"]["subtitle"] == "Programul zilei", "Copertă neașteptată.")
    hero["content"]["subtitle"] = UPDATE
    body = dict(slug=site["slug"], accessPolicy="TOKEN_ONLY", defaultLanguage="ro", availableLanguages=["ro"],
                document=document, settings=site["draft"]["settings"])
    request = Request(qa.api._BASE + base + SITE + "/draft", method="PUT", data=json.dumps(body).encode(),
                      headers={"Content-Type": "application/json", "If-Match": str(site["version"]),
                               "X-CSRF-Token": qa.workspace.csrf(owner)})
    with owner.open(request, timeout=16) as response:
        require(response.status == 200, "Nu s-a salvat noua schiță.")
        result = json.load(response)["data"]
    require(result["id"] == site["id"] and result["status"] == "published"
            and result["version"] == site["version"] + 1 and result["accessPolicy"] == "token_only"
            and result["published"] == site["published"] and result["draft"]["publishedAt"] is None
            and result["draft"]["id"] != site["draft"]["id"] and result["draft"]["versionNumber"] == 2
            and result["draft"]["document"] == document, "Schița a afectat versiunea publicată.")
    return result


def distribution(*markers):
    w.restore()
    w.enter_more()
    c.click("Destinatari și răspunsuri")
    w.wait_page("Distribuire", *markers)


def exercise(owner):
    c.sign_in()
    c.step("Conferință privată cu două confirmări și un singur link manual")
    base, household, people, recipient, first, link = guest.fixture(owner)
    account, = qa.api._request(owner, "/workspaces")
    require(base == "/workspaces/" + str(UUID(account["id"])) and account["title"] == c.TITLE
            and account["eventType"] == "conference" and account["status"] == "active"
            and {"invitation.read", "invitation.write", "invitation.publish", "rsvp.read"} <= set(account["capabilities"]),
            "Eveniment sau acces incorect.")

    def get(path):
        return qa.api._request(owner, base + path)

    initial = get(SITE)
    require(initial["accessPolicy"] == "token_only" and initial["published"]["id"] == first,
            "Versiune inițială incorectă.")
    event = attendance.confirm_guests(link, household, people)
    form = get("/rsvp-form")
    saved, = get("/rsvp-dashboard")["items"]
    submission = saved["submission"]
    require(submission["version"] == 2 and submission["source"] == "guest", "Răspuns inițial greșit.")
    submission_id = str(UUID(submission["id"]))
    entry, = get("/invitation-recipients")["items"]
    grant, = entry["activeLinks"]
    require(grant["channel"].upper() == "MANUAL" and entry["id"] == recipient and entry["rsvpCompletedAt"],
            "Link sau confirmare absentă.")

    def audit(site, accessible=True):
        require(get(SITE) == site and site["accessPolicy"] == "token_only" and site["id"] == initial["id"]
                and site["slug"] == initial["slug"] and site["status"] == ("published" if accessible else "unpublished"),
                "Starea invitației diferă.")
        require(get("/rsvp-form") == form and not get("/campaigns")["items"], "Formular schimbat sau campanie creată.")
        entries = get("/invitation-recipients")
        current, = entries["items"]
        # The recipient retains the original assignment. Guest GET resolves the
        # current site publication, not that historical assignment.
        require(not entries.get("nextCursor") and current["id"] == recipient and current["householdId"] == household
                and current["invitationSiteId"] == initial["id"] and current["invitationVersionId"] == first
                and current["activeLinks"] == [grant] and current["rsvpCompletedAt"] == entry["rsvpCompletedAt"],
                "Destinatar sau acces manual înlocuit.")
        group, = get("/rsvp-dashboard")["items"]
        require(group["householdId"] == household and group["submission"] == submission
                and {member["guestId"] for member in group["members"]} == set(people)
                and all(member["responses"] == [dict(eventId=event, attendance="confirmed")]
                        for member in group["members"]), "Confirmările nu mai corespund.")
        for path in ("invitation", "rsvp/bootstrap"):
            public = guest.public_read(link, path, expired=not accessible)
            if not accessible:
                continue
            if path == "invitation":
                invitation = public["invitation"]
                require(public["household"]["id"] == household and invitation["siteId"] == site["id"]
                        and invitation["baseVersionId"] == site["published"]["id"]
                        and invitation["document"] == site["published"]["document"],
                        "Același link nu mai arată versiunea publicată.")
            else:
                require(public["household"]["id"] == household, "Grup diferit la confirmare.")
                rsvp = public["rsvp"]
                require(rsvp["submissionId"] == submission_id and rsvp["version"] == 2
                        and len(rsvp["responses"]) == 2 and all(r["eventId"] == event for r in rsvp["responses"])
                        and {r["guestId"]: r["attendance"] for r in rsvp["responses"]} ==
                        {person: "confirmed" for person in people}, "Răspuns diferit la invitat.")
        c.note("verified", publication=site["published"]["versionNumber"], accessible=accessible,
               confirmed=2, recipients=1, campaigns=0)

    audit(initial)
    if sys.argv[2:] == ["withdraw"]:
        published = initial
        distribution("Invitație publicată · v1")
    else:
        c.step("M169 · schiță nouă fără schimbarea invitației de pe link")
        draft = second_draft(owner, base, initial)
        audit(draft)
        distribution("Invitație publicată · v1", "Schiță · v2")
        c.capture("M169", HEIGHT)
        c.step("M170 · anularea publicării păstrează versiunea veche")
        c.click("Vezi modificările")
        w.wait_page("Actualizare", "Modificări nepublicate")
        c.capture("M170", HEIGHT)
        c.controls("Modificată · Copertă\nSubtitlu · Programul zilei → " + UPDATE)
        c.controls("Linkurile active vor deschide versiunea actualizată. Răspunsurile se păstrează. Publicarea nu trimite mesaje.")
        c.click("Compară cu versiunea publicată")
        w.wait_page("Previzualizare", "Telefon")
        c.back()
        w.wait_page("Actualizare", "Modificări nepublicate")
        c.click("Mai târziu")
        w.wait_page("Distribuire", "Invitație publicată · v1", "Schiță · v2")
        audit(draft)
        c.click("Vezi modificările")
        w.wait_page("Actualizare", "Modificări nepublicate")
        c.click("Publică modificările")
        w.wait_page("Verificarea invitației", c.TITLE)
        c.click("Publică invitația")
        c.screen("Publici invitația?")
        c.dialog_button("Anulează")
        audit(draft)
        c.step("M170 · publicare privată pe același link și recitire")
        c.click("Publică invitația")
        c.screen("Publici invitația?")
        c.dialog_button("Publică")
        c.screen("Invitația mea")
        published = get(SITE)
        require(published["version"] == draft["version"] + 1 and published["published"] == published["draft"]
                and published["published"]["id"] == draft["draft"]["id"]
                and published["published"]["document"] == draft["draft"]["document"]
                and published["published"]["publishedAt"], "Versiunea actualizată nu a fost publicată.")
        audit(published)
        distribution("Invitație publicată · v2")
        c.capture("M170-restored", HEIGHT)
        audit(published)

    c.step("M171 · anularea retragerii păstrează accesul")
    c.click("Oprește accesul")
    c.screen("Retragi invitația?")
    c.capture("M171", HEIGHT)
    c.dialog_button("Anulează")
    audit(published)
    c.step("M171 · acces oprit, răspunsuri păstrate și recitire după repornire")
    c.click("Oprește accesul")
    c.screen("Retragi invitația?")
    c.dialog_button("Oprește accesul")
    w.wait_page("Distribuire", "Invitație nepublicată")
    withdrawn = get(SITE)
    require(withdrawn["version"] == published["version"] + 1 and withdrawn["published"] == published["published"]
            and withdrawn["draft"] == published["draft"], "Retragerea a schimbat conținutul invitației.")
    audit(withdrawn, False)
    distribution("Invitație nepublicată")
    c.capture("M171-restored", HEIGHT)
    audit(withdrawn, False)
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
        print("PASS M171 · retragere și recitire, două confirmări păstrate." if sys.argv[2:] == ["withdraw"]
              else "PASS M169–171 · link manual, actualizare privată, oprire, două confirmări păstrate.")
    except (Exception, SystemExit) as exc:
        frames = [f.lineno for f in traceback.extract_tb(exc.__traceback__)]
        c.note("failure", error=type(exc).__name__, lines=frames)
        print("FAIL actualizare invitație", c.stage, type(exc).__name__, frames)
        sys.exit(1)
    finally:
        (c.target / "audit.json").write_text(json.dumps(c.diagnostics, ensure_ascii=False, indent=2))
