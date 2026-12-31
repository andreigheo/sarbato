#!/usr/bin/env python3
"""G11 on localQa. Create, preview and discard a synthetic email draft. No campaign transitions."""
from importlib.util import module_from_spec, spec_from_file_location
from pathlib import Path
from urllib.request import Request
from uuid import UUID, uuid4
import json
import re
import secrets
import signal
import sys
import traceback

sys.dont_write_bytecode = True
spec = spec_from_file_location("distribution_guest", Path(__file__).with_name("android-guest-flow.py"))
guest = module_from_spec(spec)
spec.loader.exec_module(guest)
w, c = guest.workspace, guest.c
qa, local, rotation, login, require = c.qa, c.local, c.rotation, c.login, c.require
NAME = "Invitatii" + secrets.token_hex(4)
SUBJECT = "ForumulLocal"
BODY = "ProgramulConferintei"
AUDIENCE = "Toți destinatarii invitației"
ADDRESS = "grup" + secrets.token_hex(10) + "@qa.test"


HEIGHT = 1056 if "extended" in sys.argv[2:] else 1055


def capture(name):
    c.capture(name, HEIGHT)


def step(label):
    c.stage = label
    c.note("step")
    print("Distribuire · " + label, flush=True)


def add_addressed_group(owner, base, version):
    # The guest fixture deliberately has no email. Add one local-only group
    # after the first preview to check that the same draft resolves a new audience.
    def create(path, body):
        require(path in ("/households", "/guests", "/invitation-recipients"), "Resursă neașteptată.")
        request = Request(qa.api._BASE + base + path, method="POST",
                          headers={"Content-Type": "application/json", "Idempotency-Key": str(uuid4()),
                                   "X-CSRF-Token": qa.workspace.csrf(owner)},
                          data=json.dumps(body).encode())
        with owner.open(request, timeout=16) as response:
            require(response.status == 201, "Crearea grupului local a eșuat.")
            return json.load(response)["data"]

    household = create("/households", {"name": "Grupul Albastru", "preferredLanguage": "ro", "side": "COMMON"})
    group_id = str(UUID(household["id"]))
    create("/guests", dict(householdId=group_id, firstName="Ioana", lastName="Test",
                           preferredLanguage="ro", side="COMMON", email=ADDRESS, phone=None,
                           isChild=False, isPlusOne=False, plusOneAllowed=False,
                           needsTransport=False, needsAccommodation=False))
    result = create("/invitation-recipients", dict(householdIds=[group_id], guestIds=[], invitationVersionId=version))
    recipient, = result["recipientIds"]
    return str(UUID(recipient)), group_id


def draft(owner, base, version):
    row, = qa.api._request(owner, base + "/campaigns")["items"]
    path = base + "/campaigns/" + str(UUID(row["id"]))
    detail = qa.api._request(owner, path)
    require(row == detail and detail["workspaceId"] == base.split("/")[-1] and detail["status"] == "draft"
            and detail["channel"] == "email" and detail["purpose"] == "invitation"
            and detail["name"] == NAME and detail["invitationVersionId"] == version
            and detail["template"] == dict(subject=SUBJECT, body=BODY)
            and detail["audienceFilter"] == {} and detail["version"] == 1, "Schița nu corespunde.")
    require(all(detail[key] is None for key in ("scheduledAt", "startedAt", "completedAt", "backgroundJobId"))
            and detail["statistics"] == {"total": 0, "byStatus": {}}
            and qa.api._request(owner, path + "/recipients")["items"] == [], "Livrări sau programare neașteptate.")
    c.note("draft-verified", scheduled=False, deliveries=0)
    return detail


def check_recipients(owner, base, version, groups):
    result = qa.api._request(owner, base + "/invitation-recipients")
    require(result["nextCursor"] is None and len(result["items"]) == len(groups)
            and {r["id"]: r["householdId"] for r in result["items"]} == groups
            and all(r["status"] == "ready" and r["invitationVersionId"] == version
                    and r["openedAt"] is None and r["lastAccessedAt"] is None for r in result["items"]),
            "Destinatari modificați sau altă versiune a invitației.")


def preview(owner, base, saved, invalid_id, valid):
    path = base + "/campaigns/" + saved["id"] + "/audience-preview"
    api = qa.api._request(owner, path)
    require(api["valid"] == valid and api["invalid"] == 1 and api["total"] == valid + 1
            and api["invalidRecipients"] == [{"recipientId": invalid_id, "reason": "missing_email"}]
            and re.fullmatch(r"[a-f0-9]{64}", api["audienceRevision"]), "Audiență diferită în NestJS.")
    c.click("Verifică destinatarii")
    w.wait_page("Verifică destinatarii", NAME, f"Adrese valide · {valid} din {valid + 1}")
    c.controls(AUDIENCE)
    c.controls(SUBJECT)
    c.controls(BODY)
    c.controls("Fără adresă de email · 1. Acești destinatari vor fi excluși.")
    capture("03-missing-email" if valid == 0 else "04-mixed-audience")
    if valid and HEIGHT == 1055:
        step("M069 · anulare înainte de trimitere")
        c.click("Trimite acum")
        c.screen("Anulează", "Button")
        capture("M069")
        c.dialog_button("Anulează")
        w.wait_page("Verifică destinatarii", NAME)
    c.back()
    w.wait_page(NAME, "Schiță", SUBJECT)
    require(qa.api._request(owner, path) == api
            and draft(owner, base, saved["invitationVersionId"]) == saved, "Previzualizarea a modificat campania.")
    c.note("preview-verified", valid=valid, invalid=1)
    return api["audienceRevision"]


def publish_private(owner, base, draft):
    step("M067 · verificare, anulare și publicare numai prin link privat")
    require(draft["accessPolicy"] == "token_only" and not draft.get("published"),
            "Este permisă doar o schiță privată nouă.")
    w.restore()
    w.enter_more()
    c.click("Studio de invitații")
    c.screen("Invitația mea")
    c.click("Verifică înainte de publicare")
    w.wait_page("Verificarea invitației", c.TITLE, "Publică invitația")
    capture("M067")
    c.click("Publică invitația")
    c.screen("Publici invitația?")
    c.dialog_button("Anulează")
    before = qa.api._request(owner, base + "/invitation-site")
    require(before["version"] == draft["version"] and not before.get("published"),
            "Anularea a schimbat schița.")
    c.click("Publică invitația")
    c.screen("Publici invitația?")
    c.dialog_button("Publică")
    c.screen("Invitația mea")
    after = qa.api._request(owner, base + "/invitation-site")
    require(after["status"] == "published" and after["version"] == draft["version"] + 1
            and after["accessPolicy"] == "token_only" and after["published"]["id"] == draft["draft"]["id"]
            and not qa.api._request(owner, base + "/invitation-recipients")["items"]
            and not qa.api._request(owner, base + "/campaigns")["items"],
            "Publicarea nu corespunde schiței sau a creat destinatari.")
    return after


def exercise(owner):
    step("autentificare și invitație sintetică")
    c.sign_in()
    base, group_id, _, invalid_id, version, _ = guest.fixture(owner, publish_private if HEIGHT == 1055 else None)
    groups = {invalid_id: group_id}
    event, = qa.api._request(owner, "/workspaces")
    require(base == "/workspaces/" + event["id"] and event["title"] == c.TITLE
            and {"campaign.read", "campaign.write", "campaign.view_delivery"} <= set(event["capabilities"]),
            "Spațiu sau drepturi greșite.")
    require(not qa.inbox(ADDRESS) and not qa.api._request(owner, base + "/campaigns")["items"],
            "Contul de test nu este gol.")
    check_recipients(owner, base, version, groups)
    w.restore()
    w.enter_more()
    c.click("Destinatari și răspunsuri")
    w.wait_page("Distribuire", "Invitație publicată · v1", "Formular publicat · v1")
    capture("01-distribution")
    if HEIGHT == 1055:
        step("M068 · alegere de grup și anulare fără duplicarea destinatarului")
        c.click("Destinatari și linkuri")
        w.wait_page("Destinatari", guest.GROUP, "Adaugă destinatari")
        capture("M068")
        c.click("Adaugă destinatari")
        w.wait_page("Alege grupuri", guest.GROUP + " · 2")
        c.click(guest.GROUP + " · 2")
        c.controls("Grupuri selectate · 1")
        capture("M068-selected")
        c.click("Continuă")
        c.screen("Creezi destinatarii?")
        c.dialog_button("Anulează")
        check_recipients(owner, base, version, groups)
        c.back()
        w.wait_page("Destinatari", guest.GROUP)
        c.back()
        w.wait_page("Distribuire", "Invitație publicată · v1")
    else:
        c.click("Oprește accesul")
        c.screen("Retragi invitația?")
        capture("M171")
        c.dialog_button("Anulează")
        require(qa.api._request(owner, base + "/invitation-site")["status"] == "published",
                "Accesul a fost oprit după anulare.")
    c.click("Campanii prin email")
    w.wait_page("Campanii prin email", "Nu există campanii.")
    step("crearea schiței numai în interfața Android")
    c.click("Campanie nouă")
    c.screen("Cine primește mesajul?")
    c.click(AUDIENCE)
    w.wait_page("Campanie nouă", AUDIENCE)
    c.fill("Nume campanie", NAME)
    c.fill("Subiect", SUBJECT)
    c.fill("Mesaj", BODY)
    require(not qa.api._request(owner, base + "/campaigns")["items"], "Schiță apărută înainte de salvare.")
    c.click("Salvează schița")
    w.wait_page(NAME, "Schiță", SUBJECT, BODY)
    c.controls(AUDIENCE)
    capture("02-draft")
    saved = draft(owner, base, version)
    step("previzualizare fără adresă disponibilă")
    first = preview(owner, base, saved, invalid_id, 0)
    step("actualizarea audienței fără modificarea schiței")
    recipient, household = add_addressed_group(owner, base, version)
    groups[recipient] = household
    check_recipients(owner, base, version, groups)
    second = preview(owner, base, saved, invalid_id, 1)
    require(first != second, "Revizia audienței a rămas neschimbată.")
    step("anulare, recitire și ștergerea exclusiv a schiței create")
    c.click("Șterge schița")
    c.screen("Ștergi campania?")
    c.dialog_button("Anulează")
    w.wait_page(NAME, "Schiță", SUBJECT)
    require(draft(owner, base, version) == saved, "Campania diferă după anulare.")
    c.click("Șterge schița")
    c.screen("Ștergi campania?")
    c.dialog_button("Șterge")
    w.wait_page("Campanii prin email", "Nu există campanii.")
    capture("05-discarded")
    require(qa.api._request(owner, base + "/campaigns")["items"] == [], "Campania este încă prezentă.")
    with owner.open(Request(qa.api._BASE + base + "/campaigns/" + saved["id"]), timeout=12) as response:
        require(response.status == 404, "Schița ștearsă poate fi încă citită.")
    check_recipients(owner, base, version, groups)
    site = qa.api._request(owner, base + "/invitation-site")
    require(site["status"] == "published" and site["published"]["id"] == version
            and not qa.inbox(ADDRESS), "Invitația sau căsuța destinatarului s-a schimbat.")
    step("repornire și deconectare")
    w.restore()
    c.click("Schimbă evenimentul")
    c.screen("Evenimentele mele")
    c.click("Deconectare")
    login.welcome()
    login.qa.no_saved_session()


def run():
    w.installed_apk()
    c.target.mkdir(parents=True, exist_ok=False)
    with qa.private_api(journey=True):
        rotation.preflight(HEIGHT)
        login.qa.no_saved_session()
        host, port = rotation.API
        require(host == "127.0.0.1" and port != 4000 and qa.api._BASE == f"http://{host}:{port}/api/v1",
                "API privată neidentificată.")
        with qa.new_account(local.EMAIL, local.PASSWORD) as (owner, _, messages), rotation.reverse(port):
            try:
                exercise(owner)
                require(qa.inbox(local.EMAIL) == messages and not qa.inbox(ADDRESS), "Mesaj suplimentar în Mailpit.")
            except (Exception, SystemExit):
                try:
                    c.failure_logout()
                except (Exception, SystemExit):
                    print("Curățarea localQa după întrerupere nu a fost confirmată.", flush=True)
                raise
            finally:
                login.stop_localqa()
    print("PASS distribuire · schiță, audiență actualizată, ștergere, fără livrări sau programare.", flush=True)


if __name__ == "__main__":
    c.target = Path(sys.argv[1])
    signal.signal(signal.SIGTERM, lambda *_: sys.exit(143))
    try:
        run()
    except (Exception, SystemExit) as exc:
        frames = [str(x.lineno) for x in traceback.extract_tb(exc.__traceback__) if x.filename == __file__]
        print("FAIL distribuire", c.stage, type(exc).__name__, "→".join(frames), flush=True)
        sys.exit(1)
