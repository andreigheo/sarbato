#!/usr/bin/env python3
"""Studio localQa. Two Android draft saves, independent NestJS readback and cold restart."""
from importlib.util import module_from_spec, spec_from_file_location
from pathlib import Path
from urllib.request import Request
from uuid import UUID, uuid4
import hashlib
import json
import os
import re
import secrets
import signal
import sys
import traceback

sys.dont_write_bytecode = True
spec = spec_from_file_location("studio_conference", Path(__file__).with_name("android-conference.py"))
c = module_from_spec(spec)
spec.loader.exec_module(c)
qa, local, rotation, login, require = c.qa, c.local, c.rotation, c.login, c.require
c.TITLE = "Studio" + secrets.token_hex(4)
SUBTITLE = "Agenda" + secrets.token_hex(3)
STORY = "Program" + secrets.token_hex(3)


HEIGHT = 1056 if "extended" in sys.argv[2:] else 1055


def capture(name):
    c.capture(name, HEIGHT)


def step(name):
    c.stage = name
    c.note("step")
    print("Studio · " + name, flush=True)


def create_workspace(owner, *, event_date=None):
    # Only workspace creation uses the fixture session for writes. Both invitation
    # versions must be produced through the actual editor on the device.
    require(qa.api._request(owner, "/workspaces") == [], "Contul QA nu este gol.")
    payload = {"title": c.TITLE, "eventType": "conference"}
    if event_date is not None:
        payload["eventDate"] = event_date
    request = Request(qa.api._BASE + "/workspaces", method="POST",
                      data=json.dumps(payload).encode(),
                      headers={"Content-Type": "application/json", "Idempotency-Key": str(uuid4()),
                               "X-CSRF-Token": qa.workspace.csrf(owner)})
    with owner.open(request, timeout=12) as response:
        require(response.status == 201, "Crearea evenimentului QA a eșuat.")
        event = json.load(response)["data"]
    require(event["title"] == c.TITLE and event["role"] == "couple_owner"
            and event["status"] == "active" and event["eventType"] == "conference",
            "Evenimentul privat nu corespunde.")
    return str(UUID(event["id"]))


def readback(owner, workspace_id, number):
    base = "/workspaces/" + workspace_id

    def get(resource):
        c.note("api", resource=resource)
        return qa.api._request(owner, base + resource)

    events = qa.api._request(owner, "/workspaces")
    require(len(events) == 1 and events[0]["id"] == workspace_id and events[0]["title"] == c.TITLE,
            "Selecția a fost schimbată sau duplicată.")
    site = get("/invitation-site")
    require(not get("/invitation-recipients")["items"] and not get("/campaigns")["items"],
            "Au apărut destinatari sau campanii.")
    if number == 0:
        require(site is None, "A apărut o invitație înainte de salvare.")
        return
    require(site["workspaceId"] == workspace_id and site["status"] == "draft"
            and site["accessPolicy"] == "token_only" and site["published"] is None
            and site["publishedAt"] is None, "Schița nu este privată sau aparține altui eveniment.")
    draft = site["draft"]
    require(draft["versionNumber"] == number and draft["publishedAt"] is None
            and draft["language"] == "ro" and draft["settings"]["template"] == "nocturne",
            "Modelul sau versiunea nu a fost salvată.")
    history = get("/invitation-site/versions")
    versions = history["items"]
    require(not history.get("nextCursor") and len(versions) == number
            and [v["versionNumber"] for v in versions] == list(range(number, 0, -1))
            and len({v["id"] for v in versions}) == number
            and len({v["contentHash"] for v in versions}) == number,
            "Istoricul conține versiuni lipsă, duplicate sau identice.")
    for i, version in enumerate(versions):
        require(version["isCurrentDraft"] is (i == 0) and version["isPublished"] is False
                and version["publishedAt"] is None and version["settings"]["template"] == "nocturne",
                "Starea versiunilor nu corespunde.")
        sections = version["document"]["sections"]
        require(len(sections) == version["versionNumber"] and all(s["visible"] is True for s in sections)
                and sections[0]["type"] == "hero" and sections[0]["content"]["names"] == c.TITLE
                and sections[0]["content"]["subtitle"] == SUBTITLE, "Coperta a fost modificată sau pierdută.")
        if len(sections) == 2:
            require(sections[1]["type"] == "story" and sections[1]["content"]["body"] == STORY,
                    "Secțiunea nouă lipsește din versiunea a doua.")
    require(all(draft[key] == versions[0][key] for key in ("id", "document", "settings", "contentHash")),
            "Schița curentă diferă de istoricul serverului.")
    c.note("draft-verified", number=number, published=False)
    return site


def open_studio():
    login.stop_localqa()
    c.launch()
    rotation.tap(login.welcome())
    c.screen("Evenimentele mele")
    c.click(c.TITLE)
    c.controls("PLANUL TĂU")
    c.click("Mai mult")
    c.screen("Mai mult")
    c.click("Studio de invitații")


def preview(name):
    c.click("Previzualizează")
    c.screen("Previzualizare")
    c.controls(SUBTITLE)
    c.controls(STORY)
    capture(name)
    c.back()
    c.screen("Invitația mea")


def conflict(owner, workspace_id, second):
    step("copie locală după închiderea editorului")
    c.click("Adaugă o secțiune")
    c.screen("Adaugă o secțiune")
    c.click("Poveste")
    c.controls("Numele secțiunii", editor=True)
    extra = "Local" + secrets.token_hex(4)
    c.fill("Text", extra)
    c.click("Aplică modificările")
    c.screen("Modificări nesalvate")
    c.back()
    c.click("Păstrează pe acest dispozitiv")
    c.controls("PLANUL TĂU")
    require(readback(owner, workspace_id, 2) == second, "Schița locală a fost publicată sau salvată.")
    step("modificare concurentă prin API, repornire și recuperare selectivă")
    route = "/workspaces/" + str(UUID(workspace_id)) + "/invitation-site"
    draft = json.loads(json.dumps(second["draft"]))
    remote = "Server" + secrets.token_hex(4)
    hero, story = draft["document"]["sections"]
    hero["content"]["subtitle"] = remote
    remote_only = dict(story, id="server" + secrets.token_hex(4), title="Notă nouă",
                       content=dict(story["content"], body="Nota" + secrets.token_hex(4)))
    draft["document"]["sections"] = [story, remote_only, hero]
    data = dict(slug=second["slug"], accessPolicy="TOKEN_ONLY", availableLanguages=["ro"],
                defaultLanguage="ro", document=draft["document"], settings=draft["settings"])
    req = Request(qa.api._BASE + route + "/draft", method="PUT", data=json.dumps(data).encode(),
                  headers={"Content-Type": "application/json", "If-Match": str(second["version"]),
                           "X-CSRF-Token": qa.workspace.csrf(owner)})
    with owner.open(req, timeout=16) as response:
        require(response.status == 200 and json.load(response)["data"]["version"] == second["version"] + 1,
                "Modificarea concurentă a eșuat.")
    open_studio()
    c.screen("Două versiuni")
    capture("09-conflict")
    c.click("Compară și combină")
    c.screen("Combină schițele")
    c.click("Adaugă „Poveste”")
    order_label = "Preia ordinea locală pentru secțiunile comune și cele adăugate"
    require(c.controls(order_label).get("checked") == "false", "Reordonare implicită.")
    c.click(order_label)
    c.click("Verifică rezultatul")
    c.screen("Rezultatul selecției")
    c.controls(remote)
    c.controls(remote_only["content"]["body"])
    c.controls(extra)
    require(qa.api._request(owner, route)["version"] == second["version"] + 1, "Scriere înainte de acord.")
    c.click("Continuă în editor")
    c.dialog_button("Continuă")
    c.screen("Modificări nesalvate")
    c.click("Salvează schița")
    c.screen("Schiță salvată")
    saved = qa.api._request(owner, route)
    rows = saved["draft"]["document"]["sections"]
    require(saved["version"] == second["version"] + 2 and saved["published"] is None
            and len(rows) == 4 and rows[0]["content"]["subtitle"] == remote
            and rows[1]["id"] == remote_only["id"] and rows[1]["content"]["body"] == remote_only["content"]["body"]
            and rows[2]["content"]["body"] == STORY and rows[3]["content"]["body"] == extra,
            "Combinarea a pierdut modificări sau a publicat invitația.")
    open_studio()
    c.screen("Schiță salvată")
    c.note("merged", private=True, sections=4, remote_only_preserved=True)
    print("PASS Studio · modificări concurente păstrate după repornire.", flush=True)


def exercise(owner):
    step("autentificare și spațiu nou")
    c.sign_in()
    workspace_id = create_workspace(owner)
    readback(owner, workspace_id, 0)
    open_studio()
    step("catalog și alegerea modelului Nocturne")
    c.screen("Biblioteca de modele")
    c.fill("Caută un model", "nocturne")
    c.click("Aplică filtrele")
    c.controls("Nocturne")
    capture("01-catalog")
    c.click("Nocturne")
    c.screen("Nocturne")
    c.click("Folosește acest model")
    c.screen("Modificări nesalvate")
    step("editarea copertei fără publicare")
    c.click("Copertă")
    c.controls("Numele secțiunii", editor=True)
    c.fill("Subtitlu", SUBTITLE)
    capture("02-cover")
    c.click("Aplică modificările")
    c.screen("Modificări nesalvate")
    readback(owner, workspace_id, 0)
    c.click("Salvează schița")
    c.screen("Schiță salvată")
    capture("03-first-draft")
    first = readback(owner, workspace_id, 1)
    step("adăugare secțiune și salvarea celei de-a doua versiuni")
    c.click("Adaugă o secțiune")
    c.screen("Adaugă o secțiune")
    c.click("Poveste")
    c.controls("Numele secțiunii", editor=True)
    c.fill("Text", STORY)
    capture("04-new-section")
    c.click("Aplică modificările")
    c.screen("Modificări nesalvate")
    preview("05-preview")
    require(readback(owner, workspace_id, 1) == first, "Previzualizarea a modificat serverul.")
    c.click("Salvează schița")
    c.screen("Schiță salvată")
    second = readback(owner, workspace_id, 2)
    require(second["id"] == first["id"] and second["version"] == first["version"] + 1
            and second["draft"]["id"] != first["draft"]["id"], "Actualizarea nu a creat o versiune distinctă.")
    step("repornire la rece, recitire în editor și prin GET")
    open_studio()
    c.screen("Schiță salvată")
    capture("06-restored")
    c.click("Copertă")
    require(c.controls("Subtitlu", editor=True).get("text") == SUBTITLE, "Subtitlul nu a persistat.")
    c.back()
    c.screen("Schiță salvată")
    c.click("Poveste")
    require(c.controls("Text", editor=True).get("text") == STORY, "Textul nu a persistat.")
    c.back()
    c.screen("Schiță salvată")
    preview("07-restored-preview")
    c.click("Istoricul versiunilor")
    c.screen("Istoric")
    c.controls("Versiunea 2")
    c.controls("Versiunea 1")
    capture("08-history")
    require(readback(owner, workspace_id, 2) == second, "Datele de pe server s-au schimbat după repornire.")
    c.back()
    c.screen("Schiță salvată")
    if "conflict" in sys.argv[2:]:
        conflict(owner, workspace_id, second)
    step("deconectare")
    c.back()
    c.controls("PLANUL TĂU")
    c.click("Schimbă evenimentul")
    c.screen("Evenimentele mele")
    c.click("Deconectare")
    login.welcome()
    login.qa.no_saved_session()


def run():
    require(not os.getenv("ADB_TRACE") and local.PKG == "ro.sarbato.mobile.localqa"
            and local.SERIAL == "emulator-5580" and re.fullmatch(r"a[0-9a-f]{6}@qa\.test", local.EMAIL)
            and login.ADDRESS == local.EMAIL == qa.actions.ADDRESS, "Profil localQa incorect.")
    apk = Path("mobile/android/build/outputs/apk/localQa/Sarbato-localQa.apk")
    package = local.shell("pm", "path", local.PKG).strip().removeprefix(b"package:")
    digest = hashlib.sha256(apk.read_bytes()).hexdigest()
    require(package.endswith(b"/base.apk") and local.shell("sha256sum", package.decode()).split()[0] == digest.encode(),
            "APK instalat diferit.")
    print("Studio localQa SHA-256", digest, flush=True)
    c.target.mkdir(parents=True, exist_ok=False)
    with qa.private_api(journey=True):
        rotation.preflight(HEIGHT)
        login.qa.no_saved_session()
        host, port = rotation.API
        require(host == "127.0.0.1" and port != 4000 and qa.api._BASE == f"http://{host}:{port}/api/v1",
                "Instanța NestJS privată nu a fost identificată.")
        step("cont sintetic și verificare prin Mailpit")
        with qa.new_account(local.EMAIL, local.PASSWORD) as (owner, _, messages), rotation.reverse(port):
            try:
                exercise(owner)
                require(qa.inbox(local.EMAIL) == messages, "Email suplimentar în Mailpit.")
            except (Exception, SystemExit):
                try:
                    c.failure_logout()
                except (Exception, SystemExit):
                    print("Curățarea localQa după întrerupere nu a fost confirmată.", flush=True)
                raise
            finally:
                login.stop_localqa()
    print("PASS Studio — două versiuni private, copertă, secțiune, previzualizare, repornire și GET independent.")


if __name__ == "__main__":
    c.target = Path(sys.argv[1])
    signal.signal(signal.SIGTERM, lambda *_: sys.exit(143))
    try:
        run()
    except (Exception, SystemExit) as exc:
        # Keep diagnostics free of credentials, raw UI trees, API responses and failure screenshots.
        lines = [f.lineno for f in traceback.extract_tb(exc.__traceback__) if f.filename == __file__]
        c.note("failure", error=type(exc).__name__, lines=lines)
        print("FAIL Studio ·", c.stage, type(exc).__name__, "→".join(map(str, lines)), flush=True)
        if c.target.is_dir() and not (c.target / "diagnostic.json").exists():
            with (c.target / "diagnostic.json").open("x", encoding="utf-8") as file:
                json.dump(c.diagnostics, file, ensure_ascii=False, indent=2)
        sys.exit(1)
