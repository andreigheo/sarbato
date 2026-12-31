#!/usr/bin/env python3
"""M113. Publish only the RSVP form in an isolated wedding without recipients."""
from importlib.util import module_from_spec, spec_from_file_location
from pathlib import Path
from urllib.request import Request
from uuid import UUID, uuid4
import json
import signal
import sys
import traceback

sys.dont_write_bytecode = True
spec = spec_from_file_location("model", Path(__file__).with_name("android-model-flow.py"))
model = module_from_spec(spec)
spec.loader.exec_module(model)
runner, c, w, qa, require = model.runner, model.c, model.w, model.qa, model.require
HEIGHT = 1055
SITE = "/invitation-site"
FORM = "/rsvp-form"
PAGE = "Verificarea invitației"
VERIFY = "Verifică înainte de publicare"
MISSING = "Formular nepublicat"
OPEN = "Deschide formularul"
RETURN = "Înapoi la ciornă"
PUBLISH_FORM = "Publică schița salvată"
PUBLISH_SITE = "Publică invitația"
READY = "Verificarea a trecut. Poți publica invitația."
CHANGE = "Însoțitor, dacă este permis"
DATE = "2027-09-12"


def prepare(owner):
    def write(path, data, method="POST", version=None):
        headers = {"Content-Type": "application/json", "X-CSRF-Token": qa.workspace.csrf(owner)}
        if method == "POST":
            headers["Idempotency-Key"] = str(uuid4())
        if version is not None:
            headers["If-Match"] = str(version)
        request = Request(qa.api._BASE + path, method=method, headers=headers, data=json.dumps(data).encode())
        with owner.open(request, timeout=16) as response:
            require(response.status in (200, 201), "Pregătirea evenimentului a eșuat.")
            return json.load(response)["data"]

    require(not qa.api._request(owner, "/workspaces"), "Alt eveniment în cont.")
    event = write("/workspaces", dict(title=c.TITLE, eventType="wedding", partnerOneName="Ana",
                                     partnerTwoName="Mihai", eventDate=DATE, location="Brașov", timezone="Europe/Bucharest"))
    base = "/workspaces/" + str(UUID(event["id"]))
    require(event["title"] == c.TITLE and event["role"] == "couple_owner"
            and event["status"] == "active" and event["eventType"] == "wedding", "Eveniment neașteptat.")
    route = base + "/onboarding"
    setup = {key: {"confirmed": True} for key in ("couple", "dateEvents", "location", "guests",
                                                 "budget", "style", "existingProgress", "planningPreferences")}
    setup["couple"].update(title=c.TITLE, eventType="wedding", partnerOne="Ana", partnerTwo="Mihai")
    setup["dateEvents"].update(civil=False, religious=False, reception=True, flexibleDate=False, date=DATE)
    setup["location"].update(venue="Brașov", city="Brașov", country="Romania")
    setup["budget"].update(currency="RON")
    saved = write(route, setup, "PATCH", qa.api._request(owner, route)["version"])
    require(write(route + "/complete", {}, version=saved["version"])["completed"], "Configurare incompletă.")
    current, = qa.api._request(owner, "/workspaces")
    require(current["id"] == event["id"] and {"invitation.read", "invitation.write", "invitation.publish",
            "invitation.manage_recipients", "rsvp.configure", "rsvp.read", "campaign.read"} <= set(current["capabilities"]),
            "Drepturi incomplete pentru verificarea invitației.")
    w.assert_empty(owner, base)
    moment, = qa.api._request(owner, base + "/rsvp-dashboard")["events"]
    require(moment["startAt"][:10] == DATE, "Data programului diferă.")
    catalog = Path(__file__).resolve().parents[1] / "android/src/main/assets/catalog.json"
    design, = [item["design"] for item in json.loads(catalog.read_text()) if item["id"] == "bujor"]
    settings = dict(template="bujor", editorStyle=design, spacing=design["spacing"],
                    typography=dict(heading=design["headingFont"]),
                    colors={key: design[key] for key in ("accent", "background", "surface", "text")})
    sections = [
        dict(id="hero", type="hero", title="Copertă", visible=True, content=dict(
            eyebrow="Ne căsătorim", names=c.TITLE, date=DATE, venue="Brașov")),
        dict(id="schedule", type="schedule", title="Program", visible=True, content=dict(items=[
            dict(id=moment["id"], title=moment["title"], time=moment["startAt"][11:16], detail="Brașov")])),
        dict(id="rsvp", type="rsvp", title="Confirmare", visible=True, content=dict(buttonLabel="Confirmă participarea")),
    ]
    write(base + SITE + "/draft", dict(slug="qa-preflight-" + uuid4().hex, accessPolicy="TOKEN_ONLY",
                                      availableLanguages=["ro"], defaultLanguage="ro", settings=settings,
                                      document=dict(sections=sections)), "PUT")
    site = model.draft(owner, base, 1)
    require(site["draft"]["document"]["sections"] == sections and site["draft"]["settings"]["template"] == "bujor",
            "Schița de test nu corespunde.")
    return base, site


def editor():
    w.wait_page("Invitația mea", "Schiță salvată")


def blocked():
    nodes = w.wait_page(PAGE)
    require(not any(n.get("text") in (PUBLISH_SITE, READY) for n in nodes), "Publicare înainte de verificare.")
    c.controls(MISSING)
    c.controls("Invitații nu pot confirma încă.")
    c.controls(OPEN)
    c.controls(RETURN)
    require(not any(n.get("text") in (PUBLISH_SITE, READY) for n in c.rotation.snapshot()),
            "Acțiune de publicare disponibilă fără formular.")


def ready():
    nodes = w.wait_page(PAGE)
    require(not any(n.get("text") in (MISSING, OPEN) for n in nodes), "Eroare RSVP după publicare.")
    c.controls(READY)
    # Inspect the invitation action only. Never tap it.
    require(c.controls(PUBLISH_SITE).get("enabled") == "true", "Invitația nu este pregătită.")


def open_form():
    c.click(OPEN)
    w.wait_page("Formular RSVP", c.TITLE, "Alege termenul")


def check_option(checked):
    node = c.controls(CHANGE)
    require(node.get("class") in {"android.widget.CheckBox","android.widget.Switch"} and node.get("checkable") == "true" and node.get("checked") == str(checked).lower(),
            "Opțiunea de însoțitor nu corespunde.")


def exercise(owner):
    c.TITLE = "Ana & Mihai"
    c.sign_in()
    c.step("M113 pregătire schiță privată cu formular lipsă")
    base, initial = prepare(owner)

    def form():
        return qa.api._request(owner, base + FORM)

    def inspect(published):
        require(model.draft(owner, base, 1) == initial and initial["publishedAt"] is None
                and initial["draft"]["publishedAt"] is None
                and not qa.api._request(owner, base + "/invitation-recipients")["items"]
                and not qa.api._request(owner, base + "/campaigns")["items"]
                and not qa.api._request(owner, base + "/rsvp-dashboard")["items"],
                "Schița, destinatarii sau răspunsurile s-au schimbat.")
        request = Request(qa.api._BASE + base + SITE + "/preflight", method="POST", data=b"{}",
                          headers={"Content-Type": "application/json", "X-CSRF-Token": qa.workspace.csrf(owner)})
        with owner.open(request, timeout=16) as response:
            require(response.status in (200, 201), "Verificarea invitației nu a reușit.")
            result = json.load(response)["data"]
        require(result["baseVersionId"] == initial["draft"]["id"] and result["ready"] is published
                and result["assignedRecipients"] == result["activeVariants"] == 0
                and [item["code"] for item in result["warnings"]] == ["NO_RECIPIENTS"]
                and [item["code"] for item in result["errors"]] == ([] if published else ["RSVP_FORM_NOT_PUBLISHED"]),
                "Verdictul API nu corespunde formularului.")
        c.note("verified", form_published=published, invitation_published=False, recipients=0, versions=1)

    require(form() is None, "Formular preexistent.")
    inspect(False)
    model.enter_studio()
    editor()
    c.click(VERIFY)
    w.wait_page(PAGE)
    c.sleep(.45)
    c.capture("M113", HEIGHT)
    blocked()
    c.capture("M113-actions", HEIGHT)
    c.click(RETURN)
    editor()
    c.click(VERIFY)
    blocked()
    open_form()
    c.back()
    blocked()
    require(form() is None, "Formular creat prin simpla deschidere.")
    inspect(False)

    c.step("M113 salvare în schiță și reverificare după întoarcere")
    open_form()
    check_option(True)
    c.click(CHANGE)
    check_option(False)
    c.click("Salvează schița")
    c.screen("Schița a fost salvată.")
    c.dialog_button("Am înțeles")
    w.wait_page("Formular RSVP", c.TITLE)
    saved = form()
    draft = saved["draft"]
    require(saved["workspaceId"] == base.split("/")[-1] and saved["status"] == "draft" and saved["published"] is None
            and draft["versionNumber"] == 1 and not draft["immutable"] and draft["publishedAt"] is None
            and draft["config"]["attendanceEnabled"] and not draft["config"]["plusOneQuestion"],
            "Formularul nu a rămas în schiță.")
    c.controls(PUBLISH_FORM)
    c.capture("M113-form", HEIGHT)
    c.back()
    blocked()
    inspect(False)
    open_form()
    check_option(False)
    c.click(PUBLISH_FORM)
    c.screen("Publici formularul?")
    c.dialog_button("Anulează")
    require(form() == saved, "Formular publicat după anulare.")
    inspect(False)

    c.step("M113 publicare exclusiv a formularului și recitire")
    c.click(PUBLISH_FORM)
    c.screen("Publici formularul?")
    c.dialog_button("Publică")
    ready()
    c.capture("M113-ready", HEIGHT)
    live = form()
    version = live["published"]
    require(live["id"] == saved["id"] and live["status"] == "published" and live["version"] == saved["version"] + 1
            and version == live["draft"] and version["immutable"] and version["publishedAt"]
            and all(version[key] == draft[key] for key in ("id", "config", "versionNumber", "contentHash")),
            "A fost publicată altă versiune a formularului.")
    inspect(True)
    model.enter_studio()
    editor()
    c.click(VERIFY)
    ready()
    require(form() == live, "Versiune schimbată după repornire.")
    inspect(True)
    c.back()
    editor()
    c.back()
    c.controls("PLANUL TĂU")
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
        print("PASS formular RSVP, revenire, verificare și recitire fără publicarea invitației.")
    except (Exception, SystemExit) as exc:
        frames = [f.lineno for f in traceback.extract_tb(exc.__traceback__)]
        c.note("failure", error=type(exc).__name__, lines=frames)
        print("FAIL verificarea invitației", c.stage, type(exc).__name__, frames)
        sys.exit(1)
    finally:
        (c.target / "audit.json").write_text(json.dumps(c.diagnostics, ensure_ascii=False, indent=2))
