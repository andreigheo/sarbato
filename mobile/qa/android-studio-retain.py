#!/usr/bin/env python3
"""M159/M170 · a separate local story survives publication of a private server revision."""
from importlib.util import module_from_spec, spec_from_file_location
import json
from pathlib import Path
import secrets
import signal
import sys
import traceback
from uuid import UUID

sys.dont_write_bytecode = True
spec = spec_from_file_location("update", Path(__file__).with_name("android-invitation-update-flow.py"))
update = module_from_spec(spec)
spec.loader.exec_module(update)
runner, guest, c, w, qa = update.runner, update.guest, update.c, update.w, update.qa
require, HEIGHT, SITE = update.require, update.HEIGHT, update.SITE


def studio():
    w.restore()
    w.enter_more()
    c.click("Studio de invitații")


def conflict(capture):
    nodes = w.wait_page("Două versiuni", "Ambele versiuni sunt păstrate.")
    c.inspect_controls(("Păstrează ambele", "Compară și combină"), nodes)
    c.capture(capture, HEIGHT)


def exercise(owner):
    c.sign_in()
    c.step("Conferință privată cu două confirmări și un singur link manual")
    base, household, people, recipient, first, link = guest.fixture(owner)
    account, = qa.api._request(owner, "/workspaces")
    require(base == "/workspaces/" + str(UUID(account["id"])) and account["title"] == c.TITLE
            and account["status"] == "active" and account["eventType"] == "conference"
            and {"invitation.read", "invitation.write", "invitation.publish", "rsvp.read"} <= set(account["capabilities"]),
            "Eveniment sau acces incorect.")

    def get(path):
        return qa.api._request(owner, base + path)

    initial = get(SITE)
    require(initial["accessPolicy"] == "token_only" and initial["draft"] == initial["published"]
            and initial["published"]["id"] == first and initial["published"]["versionNumber"] == 1,
            "Versiune inițială incorectă.")
    event = update.attendance.confirm_guests(link, household, people)
    replies = guest.public_read(link, "rsvp/bootstrap")["rsvp"]
    require(replies["submissionId"] and replies["version"] == 2 and len(replies["responses"]) == 2
            and {r["guestId"] for r in replies["responses"]} == set(people)
            and all(r["eventId"] == event and r["attendance"] == "confirmed" for r in replies["responses"]),
            "Confirmări inițiale incorecte.")
    local = "PovesteLocala" + secrets.token_hex(4)

    def audit(expected):
        site = get(SITE)
        require(site == expected and site["id"] == initial["id"] and site["workspaceId"] == account["id"]
                and site["status"] == "published" and site["accessPolicy"] == "token_only",
                "Starea invitației diferă.")
        versions = get(SITE + "/versions")
        require(not versions.get("nextCursor") and len(versions["items"]) == expected["draft"]["versionNumber"]
                and {v["id"] for v in versions["items"]} == {first, expected["draft"]["id"]}
                and all(local not in json.dumps(v["document"]) for v in versions["items"]),
                "Schița locală a fost trimisă pe server sau istoricul a fost modificat.")
        current, = get("/invitation-recipients")["items"]
        grant, = current["activeLinks"]
        require(current["id"] == recipient and current["householdId"] == household
                and grant["channel"].upper() == "MANUAL" and not get("/campaigns")["items"],
                "Accesul manual sau distribuirea s-au schimbat.")
        opened = guest.public_read(link, "invitation")
        require(opened["household"]["id"] == household and opened["invitation"]["siteId"] == initial["id"]
                and opened["invitation"]["baseVersionId"] == site["published"]["id"]
                and opened["invitation"]["document"] == site["published"]["document"]
                and guest.public_read(link, "rsvp/bootstrap")["rsvp"] == replies,
                "Linkul inițial, documentul publicat sau răspunsurile s-au schimbat.")
        c.note("verified", publication=site["published"]["versionNumber"], versions=len(versions["items"]),
               local_on_server=False, confirmed=2, campaigns=0)

    audit(initial)
    c.step("Studio · păstrarea unei secțiuni numai pe telefon")
    studio()
    c.screen("Schiță salvată")
    c.click("Adaugă o secțiune")
    c.screen("Adaugă o secțiune")
    c.click("Poveste")
    c.controls("Numele secțiunii", editor=True)
    c.fill("Text", local)
    c.click("Aplică modificările")
    c.screen("Modificări nesalvate")
    c.back()
    c.click("Păstrează pe acest dispozitiv")
    c.controls("PLANUL TĂU")
    audit(initial)

    c.step("Două versiuni · păstrarea poveștii locale și a copertei noi de pe server")
    draft = update.second_draft(owner, base, initial)
    studio()
    conflict("before-publish")
    c.click("Păstrează ambele")
    c.controls("PLANUL TĂU")
    audit(draft)
    update.distribution("Invitație publicată · v1", "Schiță · v2")
    c.click("Vezi modificările")
    w.wait_page("Actualizare", "Modificări nepublicate")
    c.controls("Modificată · Copertă\nSubtitlu · Programul zilei → " + update.UPDATE)
    c.click("Publică modificările")
    w.wait_page("Verificarea invitației", c.TITLE)
    c.click("Publică invitația")
    require(any("Copia diferită de pe telefon se păstrează" in n.get("text", "") for n in c.screen("Publici invitația?")),
            "Lipsește avertizarea despre schița locală.")
    c.dialog_button("Anulează")
    audit(draft)

    c.step("Distribuire · publicarea versiunii 2 păstrează automat copia locală")
    c.click("Publică invitația")
    require(any("Copia diferită de pe telefon se păstrează" in n.get("text", "") for n in c.screen("Publici invitația?")),
            "Lipsește avertizarea despre schița locală.")
    c.dialog_button("Publică")
    conflict("after-publish")
    published = get(SITE)
    require(published["version"] == draft["version"] + 1 and published["published"] == published["draft"]
            and published["published"]["id"] == draft["draft"]["id"]
            and published["published"]["document"] == draft["draft"]["document"]
            and published["published"]["publishedAt"], "Versiunea 2 nu a fost publicată corect.")
    audit(published)

    c.step("Repornire · recuperarea selectivă a poveștii fără salvare sau republicare")
    studio()
    conflict("restored")
    c.click("Compară și combină")
    c.screen("Combină schițele")
    option = "Adaugă „Poveste”"
    require(c.controls(option).get("checked") == "false", "Poveste selectată implicit.")
    c.click(option)
    c.click("Verifică rezultatul")
    c.screen("Rezultatul selecției")
    c.controls(update.UPDATE)
    c.controls(local)
    c.capture("local-story", HEIGHT)
    c.click("Continuă în editor")
    c.dialog_button("Continuă")
    c.screen("Modificări nesalvate")
    c.click("Poveste")
    require(c.controls("Text", editor=True).get("text") == local, "Textul local nu a fost recuperat.")
    audit(published)
    w.restore()
    c.click("Schimbă evenimentul")
    w.wait_page("Evenimentele mele", c.TITLE)
    c.click("Deconectare")
    runner.login.welcome()
    runner.login.qa.no_saved_session()


if __name__ == "__main__":
    if len(sys.argv) != 2:
        sys.exit("Utilizare android-studio-retain.py OUTPUT")
    c.target = Path(sys.argv[1])
    c.target.mkdir(parents=True, exist_ok=False)
    signal.signal(signal.SIGTERM, lambda *_: sys.exit(143))
    try:
        require(HEIGHT == 1056, "Profilul necesar este 500×1056.")
        runner.run(exercise, HEIGHT)
        print("PASS Studio · copia locală a supraviețuit publicării private și repornirii.")
    except (Exception, SystemExit) as exc:
        frames = [f.lineno for f in traceback.extract_tb(exc.__traceback__)]
        c.note("failure", error=type(exc).__name__, lines=frames)
        print("FAIL studio-retain", c.stage, type(exc).__name__, frames)
        sys.exit(1)
    finally:
        (c.target / "audit.json").write_text(json.dumps(c.diagnostics, ensure_ascii=False, indent=2))
