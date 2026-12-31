#!/usr/bin/env python3
"""M010, mixed event types after a second client updates a private QA workspace."""
from importlib.util import module_from_spec, spec_from_file_location
from pathlib import Path
from uuid import UUID
import json
import signal
import sys
import traceback

sys.dont_write_bytecode = True
spec = spec_from_file_location("event_resume", Path(__file__).with_name("android-resume-flow.py"))
resume = module_from_spec(spec)
spec.loader.exec_module(resume)
runner, c, w, qa, require = resume.runner, resume.c, resume.w, resume.qa, resume.require
ORGANIZER = "OrganizatorQA"
MOMENT = "DeschidereQA"
OLD_TITLE = "CeremonieQA"
CEREMONIES = ("civil", "religious", "reception")
PROMPT = "Aliniezi tipul evenimentului?"


def create_wedding(owner):
    require(qa.api._request(owner, "/workspaces") == [], "Contul nou are deja evenimente.")
    c.sign_in()
    c.click("Creează un eveniment")
    c.screen("Ce organizezi?")
    c.click("Nuntă")
    c.click("Continuă")
    c.screen("Numele și data")
    c.fill("Primul partener", "AnaTest")
    c.fill("Al doilea partener", "IonTest")
    c.fill("Titlul nunții", OLD_TITLE)
    unknown = c.controls("Încă nu știm data")
    if unknown.get("checked") != "true":
        c.rotation.tap(unknown)
    c.click("Momentele zilei")
    c.screen("Momentele zilei")
    c.fill("Alte momente, câte unul pe rând", MOMENT)
    c.click("Păstrează momentele")
    c.screen("Numele și data")
    resume.save_exit()
    w.wait_page("Evenimentele mele", OLD_TITLE)
    event, = qa.api._request(owner, "/workspaces")
    require(event["title"] == OLD_TITLE and event["role"] == "couple_owner"
            and event["eventType"] == "wedding" and "workspace.update" in event["capabilities"],
            "Evenimentul privat nu corespunde.")
    return "/workspaces/" + str(UUID(event["id"]))


def check_fields():
    # Cancelling the confirmation may leave the form scrolled to its last button.
    c.controls("Pasul 1 din 4")
    nodes = c.screen("Numele și data")
    texts = {n.get("text") for n in nodes}
    require("Conferință" in texts and not texts.intersection(
        {"Primul partener", "Al doilea partener", "Titlul nunții", "AnaTest", "IonTest"}),
        "Formular incompatibil cu profilul conferinței.")
    require(c.controls("Organizator", editor=True).get("text") == ORGANIZER
            and c.controls("Titlul evenimentului", editor=True).get("text") == c.TITLE
            and c.controls("Încă nu știm data").get("checked") == "true",
            "Identitatea sau data flexibilă nu a fost recuperată.")


def reopen_identity():
    resume.restore_setup("Reia de la locație")
    c.click("Reia de la locație")
    c.screen("Locul și participanții")
    c.back()
    check_fields()


def exercise(owner):
    c.step("salvare M010 cu momente de nuntă și moment personalizat")
    base = create_wedding(owner)

    def get(path):
        return qa.api._request(owner, base + path)

    before = get("/onboarding")
    require(before["status"] == "draft" and base.endswith("/" + before["workspaceId"])
            and before["couple"]["eventType"] == "wedding" and before["couple"]["title"] == OLD_TITLE
            and before["couple"]["partnerOne"] == "AnaTest" and before["couple"]["partnerTwo"] == "IonTest"
            and before["dateEvents"]["extraEvents"] == [MOMENT] and before["dateEvents"]["flexibleDate"]
            and all(before["dateEvents"][key] is True for key in CEREMONIES), "Schiță inițială incompletă.")
    runner.login.stop_localqa()
    c.step("schimbare de tip prin API cu aplicația oprită")
    profile = get("/bootstrap")["workspace"]
    require(profile["id"] == before["workspaceId"] and profile["eventType"] == "wedding",
            "Profil inițial diferit de schiță.")
    # Workspace version belongs in the PATCH body. The separate onboarding
    # version must remain untouched until the Android user confirms alignment.
    changed = qa.api._request(owner, base, method="PATCH", csrf=qa.workspace.csrf(owner), body={
        "version": profile["version"], "title": c.TITLE, "eventType": "conference",
        "organizerName": ORGANIZER, "partnerOneName": None, "partnerTwoName": None,
    })

    def verify_workspace():
        event, = qa.api._request(owner, "/workspaces")
        require(event["id"] == changed["id"] == before["workspaceId"] and event["title"] == c.TITLE
                and event["organizerName"] == ORGANIZER and event["eventType"] == "conference"
                and get("/bootstrap")["workspace"]["version"] == changed["version"] == profile["version"] + 1,
                "Eveniment duplicat sau profil modificat.")

    verify_workspace()
    require(get("/onboarding") == before, "API-ul a sincronizat deja schița.")
    c.step("reluare M010 și anularea alinierii")
    reopen_identity()
    c.capture("M010-recovery")
    c.click("Continuă")
    c.screen(PROMPT)
    c.capture("M010-confirm")
    c.dialog_button("Anulează")
    check_fields()
    verify_workspace()
    require(get("/onboarding") == before, "Anularea a schimbat schița.")

    c.step("confirmare și verificarea aceleiași schițe")
    c.click("Continuă")
    c.screen(PROMPT)
    c.dialog_button("Aliniază")
    c.screen("Locul și participanții")
    saved = get("/onboarding")
    people, dates = saved["couple"], saved["dateEvents"]
    require(saved["version"] == before["version"] + 1 and saved["status"] == "draft"
            and all(saved[key] == before[key] for key in (
                "id", "workspaceId", "currentStep", "location", "guests", "budget", "style",
                "existingProgress", "planningPreferences")), "Altă schiță sau scrieri suplimentare.")
    require(people["eventType"] == dates["eventType"] == "conference"
            and people["organizerName"] == ORGANIZER and people["title"] == c.TITLE
            and not set(people).intersection({"partnerOne", "partnerTwo", "partnerOneName", "partnerTwoName",
                                               "partnerOnePhotoId", "partnerTwoPhotoId"})
            and people["confirmed"] and dates["confirmed"] and dates["flexibleDate"] and not dates["date"]
            and dates["extraEvents"] == [MOMENT] and all(dates[key] is False for key in CEREMONIES),
            "Datele nunții au rămas sau s-au pierdut detalii compatibile.")

    c.step("repornire și continuare fără o a doua confirmare")
    reopen_identity()
    c.click("Continuă")
    c.screen("Locul și participanții")
    verify_workspace()
    require(get("/onboarding") == saved, "Reluarea identică a produs o versiune nouă.")
    w.assert_empty(owner, base)
    resume.restore_setup("Reia de la locație")
    c.click("Schimbă evenimentul")
    w.wait_page("Evenimentele mele", c.TITLE)
    c.click("Deconectare")
    runner.login.welcome()
    runner.login.qa.no_saved_session()
    c.note("verified", workspaces=1, draftVersionDelta=1, cancelled=True, restarted=True)


if __name__ == "__main__":
    c.target = Path(sys.argv[1])
    c.target.mkdir(parents=True, exist_ok=False)
    signal.signal(signal.SIGTERM, lambda *_: sys.exit(143))
    try:
        runner.run(exercise, height=1055)
        print("PASS M010 recuperare, anulare, aliniere și repornire.")
    except (Exception, SystemExit) as exc:
        frames = [f.lineno for f in traceback.extract_tb(exc.__traceback__)]
        c.note("failure", error=type(exc).__name__, lines=frames)
        print("FAIL M010", c.stage, type(exc).__name__, frames)
        sys.exit(1)
    finally:
        (c.target / "audit.json").write_text(json.dumps(c.diagnostics, ensure_ascii=False, indent=2))
