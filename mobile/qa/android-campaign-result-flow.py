#!/usr/bin/env python3
"""M176–177, synthetic mixed history. Only via android-isolated-db.sh + android-isolated-storage.py."""
from importlib.util import module_from_spec, spec_from_file_location
import json
import os
from pathlib import Path
import re
import signal
import subprocess
import sys
import traceback
from uuid import UUID, uuid4

sys.dont_write_bytecode = True
spec = spec_from_file_location("links", Path(__file__).with_name("android-recipient-links.py"))
links = module_from_spec(spec)
spec.loader.exec_module(links)
runner, c, w, qa, require = links.runner, links.c, links.w, links.qa, links.require
HEIGHT = 1057
NAME, SUBJECT, BODY = "RezultatLocal", "Program local", "Detaliile conferinței"
GROUPS = (("Grupul Verde", "Ana", "failed"), ("Grupul Alb", "Ioan", "opened"), ("Grupul Mov", "Dana", "delivered"))
GROUP = GROUPS[0][0]
OLD, NEW = "ana@qa.test", "nou@qa.test"
ALL, FAILED, FIX = "Toate", "Eșuate (1)", "Corectează adresa"
CONTACT, FIELD, SAVE = "Livrare eșuată", "Adresa de email", "Salvează adresa"
CONFIRM, NO_SEND = "Actualizezi adresa?", "Nu se trimite niciun mesaj."
CAMPAIGNS = "Campanii prin email"
COPY = "CorectieLocala"


def isolation():
    require(len(qa.private_env()) == 5 and os.getenv("NODE_ENV") == "test"
            and os.getenv("DATABASE_PURPOSE") == "integration" and not os.getenv("DATABASE_OWNER_URL")
            and os.getenv("DATABASE_URL") == os.environ["SARBATO_QA_DATABASE_URL"]
            and re.fullmatch(r"postgresql://weddingos_app:[a-f0-9]{64}@127\.0\.0\.1:[1-9]\d{4}/"
                             r"sarbato_android_integration_[a-f0-9]{16}\?schema=public", os.environ["DATABASE_URL"])
            and str(UUID(os.environ["SARBATO_QA_DATABASE_INSTANCE"])) == os.environ["SARBATO_QA_DATABASE_INSTANCE"],
            "Este necesară instanța locală temporară.")


def history(data, verify=False):
    isolation()
    payload = dict(data, verifyOnly=True) if verify else data
    result = subprocess.run(["node", str(Path(__file__).with_name("android-campaign-seed.cjs"))],
                            env={"PATH": os.environ["PATH"], **qa.database_env()}, timeout=24,
                            input=json.dumps(payload).encode(), stdout=subprocess.PIPE, stderr=subprocess.DEVNULL)
    require(result.returncode == 0 and json.loads(result.stdout) == {"ok": True}, "Istoric izolat neconfirmat.")


def prepare(owner):
    user, handle, _ = runner.current_fixture
    require(handle is owner and not qa.api._request(owner, "/workspaces"), "Alt cont de test.")
    base, grants = w.prepare(owner, dated=True)
    require({"guest.read", "guest.read_pii", "guest.write", "campaign.read", "campaign.write",
             "campaign.view_delivery", "invitation.manage_recipients"} <= grants, "Drepturi incomplete.")
    w.assert_empty(owner, base)

    def write(path, body, method="POST", version=None):
        return links.write(owner, base, path, body, method, version)

    form = write("/rsvp-form", dict(config=dict(deadline=None, languages=["ro"], attendanceEnabled=True,
                 perEventAttendance=True, allowEdits=True, plusOneQuestion=False, menuSelection=False,
                 allergyCollection=False, accessibilityCollection=False, transportQuestion=False,
                 accommodationQuestion=False, guestMessage=False)), "PUT")
    write("/rsvp-form/publish", {}, version=form["version"])
    hero = dict(id="hero", type="hero", title="Copertă", visible=True, content=dict(names=c.TITLE))
    draft = write("/invitation-site/draft", dict(slug="qa-result-" + uuid4().hex,
                  accessPolicy="TOKEN_ONLY", defaultLanguage="ro", availableLanguages=["ro"],
                  document=dict(sections=[hero]), settings=dict(template="bujor")), "PUT")
    require(draft["accessPolicy"] == "token_only" and draft["workspaceId"] == base.split("/")[-1]
            and draft["published"] is None, "Invitația pregătită nu este privată.")
    site = write("/invitation-site/publish", {}, version=draft["version"])
    version = str(UUID(site["published"]["id"]))
    require(site["publication"]["recipientCount"] == 0 and site["accessPolicy"] == "token_only"
            and version == draft["draft"]["id"], "Altă versiune sau destinatari existenți.")
    recipients = []
    for group, person, _ in GROUPS:
        household = write("/households", dict(name=group, preferredLanguage="ro", side="COMMON"))
        group_id = str(UUID(household["id"]))
        address = person.lower() + "@qa.test"
        guest = write("/guests", dict(householdId=group_id, firstName=person, lastName="Test",
                       preferredLanguage="ro", side="COMMON", email=address, phone=None, isChild=False,
                       isPlusOne=False, plusOneAllowed=False, needsTransport=False, needsAccommodation=False))
        result = write("/invitation-recipients", dict(householdIds=[group_id], guestIds=[], invitationVersionId=version))
        recipient, = result["recipientIds"]
        recipients.append(dict(id=str(UUID(recipient)), householdId=group_id,
                               guestId=str(UUID(guest["id"])), address=address))
    saved = write("/campaigns", dict(name=NAME, channel="EMAIL", purpose="INVITATION",
                  template=dict(subject=SUBJECT, body=BODY), invitationVersionId=version, audienceFilter={}))
    require(saved["status"] == "draft" and saved["version"] == 1 and not saved["backgroundJobId"]
            and saved["statistics"]["total"] == 0, "Campania inițială nu este o schiță.")
    data = dict(userId=str(UUID(user)), workspaceId=str(UUID(base.split("/")[-1])),
                campaignId=str(UUID(saved["id"])), versionId=version, recipients=recipients)
    history(data)
    other = links.write(owner, "", "/workspaces", dict(title="ControlLocal", eventType="conference"))
    control = "/workspaces/" + str(UUID(other["id"]))
    require(control != base and other["title"] == "ControlLocal", "Lipsește spațiul de control.")
    return base, data, control


def audit_copy(owner, base, data):
    def read(path):
        return qa.api._request(owner, base + "/campaigns" + path)

    campaigns = read("")
    require(campaigns["nextCursor"] is None and len(campaigns["items"]) == 2, "Număr incorect de campanii.")
    row, = [item for item in campaigns["items"] if item["id"] != data["campaignId"]]
    key = str(UUID(row["id"]))
    route = "/" + key
    selected = data["recipients"][0]
    empty = dict(total=0, byStatus={})
    require(row == read(route) and row["workspaceId"] == data["workspaceId"]
            and row["invitationVersionId"] == data["versionId"] and row["name"] == COPY
            and row["audienceFilter"] == {"householdIds": [selected["householdId"]]}
            and row["status"] == "draft" and row["version"] == 1
            and row["purpose"] == "invitation" and row["channel"] == "email"
            and row["template"] == dict(subject=SUBJECT, body=BODY)
            and all(row[k] is None for k in ("scheduledAt", "startedAt", "completedAt", "backgroundJobId"))
            and row["statistics"] == empty and read(route + "/statistics") == dict(campaignId=key, **empty)
            and read(route + "/recipients") == dict(items=[], nextCursor=None),
            "Schița nu este limitată la grupul corectat sau are livrări.")
    audience = read(route + "/audience-preview")
    require(audience["total"] == audience["valid"] == 1 and audience["invalid"] == 0
            and audience["invalidRecipients"] == [] and re.fullmatch("[a-f0-9]{64}", audience["audienceRevision"]),
            "Schița nu are exact un singur contact eligibil.")
    return row, audience


def readback(owner, base, data, control, corrected=False, copy=None):
    def read(path):
        return qa.api._request(owner, base + path)

    campaigns = read("/campaigns")
    expected = {data["campaignId"]}
    if copy is not None:
        require(corrected and audit_copy(owner, base, data) == copy, "Schiță sau audiență modificată.")
        expected.add(copy[0]["id"])
    require(campaigns["nextCursor"] is None and len(campaigns["items"]) == len(expected)
            and {r["id"] for r in campaigns["items"]} == expected, "Campanie suplimentară sau absentă.")
    row, = [r for r in campaigns["items"] if r["id"] == data["campaignId"]]
    path = "/campaigns/" + data["campaignId"]
    stats = dict(total=3, byStatus=dict(failed=1, opened=1, delivered=1))
    require(row == read(path) and row["workspaceId"] == data["workspaceId"]
            and row["name"] == NAME and row["invitationVersionId"] == data["versionId"]
            and row["status"] == "partial" and row["version"] == 2 and row["scheduledAt"] is None
            and row["backgroundJobId"] is None and row["statistics"] == stats
            and read(path + "/statistics") == dict(campaignId=data["campaignId"], **stats),
            "Campania s-a schimbat sau a fost programată.")
    page = read(path + "/recipients")
    deliveries = page["items"]
    require(page["nextCursor"] is None and len(deliveries) == 3, "Livrări lipsă.")
    contacts = []
    for index, (recipient, item) in enumerate(zip(data["recipients"], deliveries)):
        group, person, status = GROUPS[index]
        require(item["invitationRecipientId"] == recipient["id"] and item["status"] == status
                and item["householdId"] == recipient["householdId"] and item["guestId"] is None
                and item["address"] == recipient["address"][:2] + "***@qa.test"
                and item[status + "At"] and item["failureCode"] == ("QA_ADDRESS_REFUSED" if index == 0 else None),
                "Istoricul nu corespunde contactului sau stării.")
        house = read("/households/" + recipient["householdId"])
        contact, = house["guests"]
        require(house["name"] == group and contact["id"] == recipient["guestId"]
                and contact["workspaceId"] == data["workspaceId"] and contact["firstName"] == person
                and contact["email"] == (NEW if index == 0 and corrected else recipient["address"]),
                "Fișa contactului diferă.")
        contacts.append(contact)
    recipients = read("/invitation-recipients")["items"]
    require(len(recipients) == 3 and all(not r["activeLinks"] and r["status"] == "ready" for r in recipients)
            and not qa.api._request(owner, control + "/campaigns")["items"]
            and not qa.api._request(owner, control + "/invitation-recipients")["items"],
            "Acces generat sau campanie în alt eveniment.")
    site = read("/invitation-site")
    require(site["accessPolicy"] == "token_only" and site["published"]["id"] == data["versionId"],
            "Versiune schimbată.")
    return (row, deliveries, site, contacts[1:]), contacts[0]


def enter(with_copy=False):
    w.restore()
    w.enter_more()
    c.click("Destinatari și răspunsuri")
    w.wait_page("Distribuire", "Invitație publicată · v1")
    c.click(CAMPAIGNS)
    w.wait_page(CAMPAIGNS, NAME, "Parțială")
    if with_copy:
        c.click(COPY)
        w.wait_page(COPY, "Schiță", SUBJECT, "Grupuri · 1")
        c.back()
        w.wait_page(CAMPAIGNS, NAME, "Parțială")
    c.click(NAME)
    w.wait_page(NAME, "Parțială", SUBJECT)
    c.inspect_controls(("Rezultate · 3", "Detalii livrare"))
    c.click("Detalii livrare")


def deliveries(failed=False):
    nodes = w.wait_page("Livrări", "2 din 3", "Livrate sau deschise", ALL, FAILED)
    links.safe(nodes)
    for label, selected in ((ALL, not failed), (FAILED, failed)):
        button, = [n for n in nodes if n.get("text") == label]
        require(button.get("selected") == str(selected).lower(), "Filtrul nu corespunde.")
    require(any(n.get("content-desc") == "Livrate sau deschise · 2 din 3. Eșuate · 1" for n in nodes),
            "Progres inaccesibil.")
    require(not any("@qa.test" in n.get("text", "") and "***@" not in n.get("text", "") for n in nodes),
            "Adresă nemascată în istoric.")
    if failed:
        require(not any(n.get("text") in {GROUPS[1][0], GROUPS[2][0]} for n in nodes), "Filtrare incorectă.")
    return nodes


def contact(address):
    nodes = w.wait_page(CONTACT, GROUP, "an***@qa.test", FIELD)
    links.safe(nodes)
    field, = c.rotation.fields(nodes)
    require(field.get("text") == address, "Adresă de contact incorectă.")
    return field


def confirmation():
    c.click(SAVE)
    nodes = c.screen("Anulează", "Button")
    links.safe(nodes)
    texts = [n.get("text", "") for n in nodes]
    require(CONFIRM in texts and any(all(s in text for s in ("Ana Test", GROUP, NEW, NO_SEND)) for text in texts)
            and any(n.get("resource-id") == "android:id/button1" and n.get("text", "").casefold() == "salvează"
                    for n in nodes), "Confirmare neașteptată.")


def exercise(owner):
    c.sign_in()
    c.step("M176 · istoric sintetic mixt în baza temporară")
    base, data, control = prepare(owner)
    initial, original = readback(owner, base, data, control)
    enter()
    nodes = deliveries()
    c.capture("M176", HEIGHT)
    c.inspect_controls((GROUP, "an***@qa.test", "Eșuat", GROUPS[1][0], "io***@qa.test", "Deschis",
                        GROUPS[2][0], "da***@qa.test", "Livrat"), nodes)
    c.click(FAILED)
    nodes = deliveries(True)
    c.capture("M176-failed", HEIGHT)
    c.inspect_controls((GROUP, FIX), nodes)
    c.click(FIX)
    c.step("M177 · corectarea contactului și anularea confirmării")
    contact(OLD)
    c.capture("M177", HEIGHT)
    c.inspect_controls(("Contactul actual · Ana Test", "Previzualizare mesaj", SUBJECT, BODY, SAVE))
    c.controls(FIELD, editor=True)
    clear, = [n for n in c.rotation.snapshot() if n.get("content-desc") == "Șterge adresa din câmp"]
    c.rotation.tap(clear)
    require(not c.controls(FIELD, editor=True).get("text"), "Adresa nu a fost golită.")
    c.fill(FIELD, NEW)
    confirmation()
    c.dialog_button("Anulează")
    require(c.controls(FIELD, editor=True).get("text") == NEW, "Anularea a șters editarea locală.")
    require(readback(owner, base, data, control) == (initial, original), "Anularea a modificat date.")
    c.step("M177 · salvare doar pe fișa persoanei")
    confirmation()
    c.dialog_button("Salvează")
    w.wait_page("Adresă actualizată", GROUP, "Ana Test")
    c.inspect_controls(("Schiță pentru acest destinatar", "Înapoi la livrări"))
    current, changed = readback(owner, base, data, control, True)
    def stable(person):
        return {key: value for key, value in person.items() if key not in {"email", "version", "updatedAt"}}

    require(current == initial and changed["version"] == original["version"] + 1 and stable(changed) == stable(original),
            "Salvare repetată sau modificarea altui destinatar.")
    c.click("Schiță pentru acest destinatar")
    w.wait_page("Campanie nouă", GROUP)
    c.inspect_controls((NAME, SUBJECT, BODY))
    c.step("M177 · salvare și verificarea audienței pentru un singur grup")
    field = c.controls("Nume campanie", editor=True)
    require(field.get("text") == NAME, "Sursă de copiere neașteptată.")
    c.rotation.tap(field)
    c.local.shell("input", "keyevent", "KEYCODE_MOVE_END", *(["KEYCODE_DEL"] * len(NAME)))
    c.fill("Nume campanie", COPY)
    c.click("Salvează schița")
    w.wait_page(COPY, "Schiță", SUBJECT, "Grupuri · 1")
    copy = audit_copy(owner, base, data)
    require(readback(owner, base, data, control, True, copy) == (initial, changed),
            "Salvarea schiței a afectat istoricul sau contactele.")
    # Preview is read-only. Never invoke a delivery, retry or scheduling control.
    c.click("Verifică destinatarii")
    nodes = w.wait_page("Verifică destinatarii", COPY, "Adrese valide · 1 din 1", GROUP)
    links.safe(nodes)
    require(not any(n.get("text") in (GROUPS[1][0], GROUPS[2][0]) for n in nodes), "Alt grup în previzualizare.")
    c.capture("M177-draft-preview", HEIGHT)
    c.back()
    w.wait_page(COPY, "Schiță", SUBJECT)
    c.step("M176–177 · repornire, adresă nouă și istoric neschimbat")
    enter(with_copy=True)
    deliveries()
    c.click(GROUP)
    contact(NEW)
    c.back()
    deliveries()
    require(readback(owner, base, data, control, True, copy) == (initial, changed), "Persistență incorectă.")
    c.note("single-household-draft", valid=1, deliveries=0, scheduled=False)
    history(data, verify=True)
    links.restart()
    c.click("Deconectare")
    runner.login.welcome()
    runner.login.qa.no_saved_session()


if __name__ == "__main__":
    if len(sys.argv) != 2:
        sys.exit(2)
    isolation()
    c.target = Path(sys.argv[1])
    c.target.mkdir(mode=0o700, parents=True, exist_ok=False)
    signal.signal(signal.SIGTERM, lambda *_: sys.exit(143))
    try:
        runner.run(exercise, HEIGHT)
        print("PASS M176–177, istoric sintetic neschimbat, fără trimitere.")
    except (Exception, SystemExit) as exc:
        frames = [f.lineno for f in traceback.extract_tb(exc.__traceback__)]
        c.note("failure", error=type(exc).__name__, lines=frames)
        print("FAIL M176–177", c.stage, type(exc).__name__, frames)
        sys.exit(1)
    finally:
        (c.target / "audit.json").write_text(json.dumps(c.diagnostics, ensure_ascii=False, indent=2))
