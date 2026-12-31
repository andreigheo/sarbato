#!/usr/bin/env python3
"""M250–252. Private received RFQ and Android offer draft. Never send or publish."""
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
spec = spec_from_file_location("private_vendor", Path(__file__).with_name("android-vendor-profile-flow.py"))
vendor = module_from_spec(spec)
spec.loader.exec_module(vendor)
runner, c, w, qa, require = vendor.runner, vendor.c, vendor.w, vendor.qa, vendor.require
HEIGHT = 1052
ORG = "StudioQA" + secrets.token_hex(4)
TITLE, DESCRIPTION = "Sonorizare Forum", "Cerere privată pentru o conferință de test."
QUESTION, ANSWER = "Ce echipament incluzi?", "Microfoane"
SERVICE, DELIVERY, TERMS = "Sonorizare", "InainteDeProgram", "AnularePrinAcord"
AVAILABLE = "DisponibilLaDataCeruta"

# Only the incoming state is seeded. An actual RFQ send requires a public
# profile and would enqueue a delivery. Never create an outbox event here.
SEED = r"""
const fs = require("node:fs");
const env = require("dotenv").parse(fs.readFileSync("../../.env"));
const url = new URL(env.DATABASE_URL);
const [userId,workspaceId,provider,vendorOrganizationId,workspaceTitle,displayName,title,description,question] =
    JSON.parse(fs.readFileSync(0,"utf8"));
if ((env.NODE_ENV ?? "development") !== "development" ||
    (env.DATABASE_PURPOSE ?? "persistent-runtime") !== "persistent-runtime" ||
    url.protocol !== "postgresql:" || url.hostname !== "127.0.0.1" || url.hash ||
    !["","?schema=public"].includes(url.search) || userId === provider ||
    !/^Forum[0-9a-f]{8}$/.test(workspaceTitle) || !/^StudioQA[0-9a-f]{8}$/.test(displayName)) process.exit(2);
const {DatabaseService} = require("./dist/common/database.service.js");
const db = new DatabaseService({NODE_ENV:"development", DATABASE_PURPOSE:"persistent-runtime",
                                DATABASE_URL:env.DATABASE_URL});
async function seed() {
    await db.onModuleInit();
    try {
        const createdAt = {gte:new Date(Date.now()-300000)};
        await db.withContext({userId:provider,vendorOrganizationId}, async tx => {
            await tx.vendorOrganization.findFirstOrThrow({where:{id:vendorOrganizationId,displayName,
                createdById:provider,createdAt,status:"ACTIVE",deletedAt:null}});
            if (await tx.vendorProfile.count({where:{vendorOrganizationId}}) ||
                await tx.vendorOffer.count({where:{vendorOrganizationId}}) ||
                await tx.rfqRecipient.count({where:{vendorOrganizationId}})) throw Error();
        });
        return await db.withContext({userId,workspaceId}, async tx => {
            await tx.workspace.findFirstOrThrow({where:{id:workspaceId,title:workspaceTitle,createdAt,
                createdById:userId,status:"ACTIVE",currency:"RON",deletedAt:null}});
            if (await tx.vendorBooking.count({where:{workspaceId}}) ||
                await tx.requestForQuote.count({where:{workspaceId}})) throw Error();
            const event = await tx.eventProfile.findUniqueOrThrow({where:{workspaceId}});
            const sentAt = new Date();
            const responseDeadline = new Date(sentAt.getTime()+86400000);
            if (!event.eventDate || event.eventDate <= responseDeadline) throw Error();
            const rfq = await tx.requestForQuote.create({data:{workspaceId,createdById:userId,
                title,description,category:"MUSIC",currency:"RON",locationSnapshot:{name:"Sala Forum"},
                guestCount:80,eventDate:event.eventDate,responseDeadline,sentAt,status:"SENT"}});
            const item = await tx.rfqQuestion.create({data:{workspaceId,rfqId:rfq.id,question,
                responseType:"TEXT",required:true,position:0}});
            const recipient = await tx.rfqRecipient.create({data:{workspaceId,vendorOrganizationId,rfqId:rfq.id,
                status:"SENT",sentAt,expiresAt:responseDeadline}});
            return [rfq.id,recipient.id,item.id];
        });
    } finally { await db.onModuleDestroy(); }
}
seed().then(data=>process.stdout.write(JSON.stringify(data))).catch(()=>process.exit(2));
"""


def organization(provider):
    require(not qa.api._request(provider, vendor.BASE)["items"], "Organizație preexistentă.")
    body = dict(displayName=ORG, legalName=ORG, country="România", contactEmail=runner.local.EMAIL)
    request = Request(qa.api._BASE + vendor.BASE, method="POST", data=json.dumps(body).encode(),
                      headers={"Content-Type": "application/json", "Idempotency-Key": str(uuid4()),
                               "X-CSRF-Token": qa.workspace.csrf(provider)})
    with provider.open(request, timeout=16) as response:
        require(response.status == 201, "Organizația de test nu a fost creată.")
        created = json.load(response)["data"]
    row, = qa.api._request(provider, vendor.BASE)["items"]
    org_id = str(UUID(row["id"]))
    require(created["id"] == org_id and row["role"] == "vendor_owner" and row["displayName"] == ORG
            and row["status"] == "ACTIVE" and {"vendor.rfq.read", "vendor.offer.read",
            "vendor.offer.write", "vendor.offer.submit"} <= set(row["capabilities"]),
            "Organizație sau permisiuni incorecte.")
    return org_id


def seed(owner_id, base, provider, org_id):
    uid, handle, _ = runner.current_fixture
    require(handle is provider and re.fullmatch("Forum[0-9a-f]{8}", c.TITLE), "Alt cont de test.")
    ids = [str(UUID(v)) for v in (owner_id, base.split("/")[-1], uid, org_id)]
    data = ids + [c.TITLE, ORG, TITLE, DESCRIPTION, QUESTION]
    process = subprocess.run(["node", "-e", SEED], cwd=Path(__file__).resolve().parents[2] / "apps/api",
                             env={"PATH": os.environ["PATH"]}, timeout=22, input=json.dumps(data).encode(),
                             stdout=subprocess.PIPE, stderr=subprocess.DEVNULL)
    require(process.returncode == 0, "Pregătirea cererii sintetice a eșuat.")
    return tuple(str(UUID(v)) for v in json.loads(process.stdout))


def restore():
    runner.login.stop_localqa()
    c.launch()
    runner.rotation.tap(runner.login.welcome())
    c.screen("Unde vrei să intri?")
    c.click("Cont de furnizor")
    w.wait_page("Organizațiile mele", ORG)
    c.click(ORG)
    w.wait_page("Furnizor", ORG, "Azi")


def exercise(provider):
    c.sign_in()
    personal, _ = w.prepare(provider)
    org_id = organization(provider)
    org = vendor.BASE + "/" + org_id
    address = "forum" + secrets.token_hex(8) + "@qa.test"
    with qa.new_account(address, "Test9" + secrets.token_hex(12)) as (owner, owner_id, messages):
        base, grants = w.prepare(owner, dated=True)
        require(base != personal and {"rfq.read", "offer.read", "booking.read"} <= grants,
                "Spațiul conferinței nu este izolat sau lipsesc drepturi.")

        def get(route):
            return qa.api._request(provider, org + route)

        def organizer(route):
            return qa.api._request(owner, base + route)

        require(not get("/profile") and not get("/rfqs")["items"] and not get("/offers")["items"]
                and not get("/services")["items"] and not organizer("/rfqs")["items"],
                "Date comerciale preexistente.")
        c.step("M250 · o singură cerere sintetică primită, fără livrare")
        rfq_id, recipient_id, question_id = seed(owner_id, base, provider, org_id)

        def audit(state, saved=False):
            pair, = get("/rfqs")["items"]
            rfq, recipient = pair["rfq"], pair["recipient"]
            require(rfq["id"] == rfq_id and rfq["title"] == TITLE and rfq["status"] == "SENT"
                    and recipient["id"] == recipient_id and recipient["vendorOrganizationId"] == org_id
                    and recipient["workspaceId"] == base.split("/")[-1] and recipient["status"] == state
                    and bool(recipient["openedAt"]) == (state == "OPENED") and recipient["respondedAt"] is None
                    and recipient["declinedAt"] is None, "Starea cererii nu corespunde.")
            source = organizer("/rfqs/" + rfq_id)
            original, = source["recipients"]
            require(source["status"] == "SENT" and source["awardedOfferId"] is None
                    and original["id"] == recipient_id and original["status"] == state
                    and not organizer("/offers")["items"] and not organizer("/bookings")["items"]
                    and not organizer("/rfqs/" + rfq_id + "/offer-comparison")["items"]
                    and not get("/profile"), "Ofertă vizibilă organizatorului, rezervare sau publicare.")
            rows = get("/offers")["items"]
            if not saved:
                require(not rows and not rfq["existingOfferId"], "Ofertă apărută înainte de salvare.")
                return None
            row, = rows
            offer_id = str(UUID(row["id"]))
            detail = get("/offers/" + offer_id)
            version = detail["currentVersion"]
            line, = detail["lineItems"]
            answer, = detail["answers"]
            require(rfq["existingOfferId"] == detail["id"] == offer_id and detail["rfqId"] == rfq_id
                    and detail["rfqRecipientId"] == recipient_id and detail["vendorOrganizationId"] == org_id
                    and detail["workspaceId"] == source["workspaceId"] and detail["createdById"] == runner.current_fixture[0]
                    and row["status"] == detail["status"] == "DRAFT" and detail["submittedAt"] is None
                    and row["currentVersionNumber"] == detail["currentVersionNumber"] == version["versionNumber"] == 1
                    and version["offerId"] == offer_id and version["currency"] == "RON"
                    and version["availabilityConfirmation"] == AVAILABLE and version["deliveryTimeline"] == DELIVERY
                    and version["cancellationTerms"] == TERMS and line["name"] == SERVICE and line["quantity"] == 1
                    and line["unitPriceMinor"] == line["lineTotalMinor"] == detail["totalMinor"] == version["totalMinor"] == 400000
                    and detail["depositMinor"] == version["depositMinor"] == 100000
                    and answer["offerVersionId"] == line["offerVersionId"] == version["id"]
                    and answer["questionId"] == question_id and answer["value"] == ANSWER, "Schița diferă.")
            c.note("verified", version=1, total=400000, deposit=100000, submitted=False)
            return detail

        audit("SENT")
        restore()
        c.click("Cereri primite")
        w.wait_page("Cereri primite", TITLE, "Doar cereri noi")
        c.capture("M250-inbox", HEIGHT)
        c.click(TITLE)
        w.wait_page("Cereri primite", TITLE, "Mesaj", DESCRIPTION, "Muzică")
        c.capture("M250", HEIGHT)
        audit("OPENED")
        c.controls(QUESTION + " · Răspuns obligatoriu")
        c.step("M251 · servicii, avans și răspuns în schiță")
        c.click("Creează ofertă")
        w.wait_page("Ofertă nouă", TITLE, DESCRIPTION)
        c.capture("M251-request", HEIGHT)
        c.fill(QUESTION + " *", ANSWER)
        c.fill("Disponibilitate", AVAILABLE)
        c.fill("Termen de livrare", DELIVERY)
        c.fill("Condiții de anulare", TERMS)
        c.fill("Avans (RON)", "1000")
        c.fill("Denumire serviciu", SERVICE)
        c.fill("Preț unitar (RON)", "4000")
        c.controls("Salvează schița")
        c.capture("M251", HEIGHT)
        c.click("Salvează schița")
        c.screen("Salvezi schița?")
        c.dialog_button("Anulează")
        audit("OPENED")
        c.click("Salvează schița")
        c.screen("Salvezi schița?")
        c.dialog_button("Salvează")
        w.wait_page("Urmărire ofertă", "Schiță", "Versiunea 1 · 4000,00 RON")
        saved = audit("OPENED", True)
        c.capture("M252", HEIGHT)
        c.step("M252 · anularea trimiterii și retragerii")
        for label, dialog in (("Trimite oferta", "Trimiți oferta organizatorului?"),
                              ("Retrage oferta", "Retragi oferta?")):
            c.click(label)
            c.screen(dialog)
            c.dialog_button("Anulează")
            require(audit("OPENED", True) == saved, "Anularea a modificat oferta.")
        c.step("M252 · repornire și urmărirea versiunii private")
        restore()
        c.click("Ofertele mele")
        w.wait_page("Ofertele mele", TITLE)
        c.click(TITLE)
        w.wait_page("Urmărire ofertă", "Schiță", "Versiunea 1 · 4000,00 RON")
        c.click("Răspunsurile ofertei")
        w.wait_page("Răspunsurile ofertei", TITLE, QUESTION, ANSWER)
        c.capture("M252-restored", HEIGHT)
        require(audit("OPENED", True) == saved and qa.inbox(address) == messages,
                "Versiune schimbată sau mesaj suplimentar.")
        w.assert_empty(owner, base)
        w.assert_empty(provider, personal)
        restore()
        c.click("Mai mult")
        w.wait_page("Meniu furnizor")
        c.click("Deconectare")
        runner.login.welcome()
        runner.login.qa.no_saved_session()


if __name__ == "__main__":
    c.target = Path(sys.argv[1])
    c.target.mkdir(parents=True, exist_ok=False)
    signal.signal(signal.SIGTERM, lambda *_: sys.exit(143))
    try:
        runner.run(exercise, HEIGHT)
        print("PASS M250–252 · cerere, ofertă privată, anulări și repornire.")
    except (Exception, SystemExit) as exc:
        frames = [f.lineno for f in traceback.extract_tb(exc.__traceback__)]
        c.note("failure", error=type(exc).__name__, lines=frames)
        print("FAIL ofertă furnizor", c.stage, type(exc).__name__, frames)
        sys.exit(1)
    finally:
        (c.target / "audit.json").write_text(json.dumps(c.diagnostics, ensure_ascii=False, indent=2))
