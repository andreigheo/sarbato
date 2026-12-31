#!/usr/bin/env python3
"""M107. Review a completed local test booking, save drafts only, cancel publication."""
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
spec = spec_from_file_location("closing", Path(__file__).with_name("android-closing-flow.py"))
closing = module_from_spec(spec)
spec.loader.exec_module(closing)
runner, c, w, qa, require = closing.runner, closing.c, closing.w, closing.qa, closing.require
HEIGHT = 1055
BOOKING = "Rezervare QA"
PROVIDER = "AtelierQA" + secrets.token_hex(5)
TITLE = "ProbaLocala"
BODY = "AmTestatFluxulUneiRezervariSintetice"
CONFIRM = "Confirm că relatarea descrie experiența mea reală."
SAVE = "Salvează ciorna"
GRADES = [("Calitate", "QUALITY", 5), ("Comunicare", "COMMUNICATION", 4),
          ("Seriozitate", "RELIABILITY", 5), ("Raport calitate-preț", "VALUE", 4),
          ("Profesionalism", "PROFESSIONALISM", 5), ("Flexibilitate", "FLEXIBILITY", 4)]

# A private booking cannot be created through the commercial API without delivery
# to a published supplier. Seed only its prerequisites in a fresh local workspace.
# The real eligibility and review records are created exclusively by NestJS.
SEED = r"""
const fs = require("node:fs");
const {createHash} = require("node:crypto");
const env = require("dotenv").parse(fs.readFileSync("../../.env"));
const url = new URL(env.DATABASE_URL);
const [userId,workspaceId,provider,vendorOrganizationId,title,displayName,booking] =
    JSON.parse(fs.readFileSync(0,"utf8"));
if ((env.NODE_ENV ?? "development") !== "development" ||
    (env.DATABASE_PURPOSE ?? "persistent-runtime") !== "persistent-runtime" ||
    url.protocol !== "postgresql:" || url.hostname !== "127.0.0.1" || url.hash ||
    !["","?schema=public"].includes(url.search) || userId === provider ||
    !/^Forum[0-9a-f]{8}$/.test(title) || !/^AtelierQA[0-9a-f]{10}$/.test(displayName)) process.exit(2);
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
            if (await tx.vendorProfile.count({where:{vendorOrganizationId}})) throw Error();
        });
        return await db.withContext({userId,workspaceId}, async tx => {
            await tx.workspace.findFirstOrThrow({where:{id:workspaceId,title,createdAt,
                createdById:userId,status:"ACTIVE",currency:"RON",deletedAt:null}});
            if (await tx.vendorBooking.count({where:{workspaceId}}) ||
                await tx.requestForQuote.count({where:{workspaceId}})) throw Error();
            const party = {workspaceId,vendorOrganizationId};
            const before = minutes => new Date(Date.now() - minutes*60000);
            const rfq = await tx.requestForQuote.create({data:{workspaceId,createdById:userId,
                title:booking,description:"Proba privata QA",category:"MUSIC",currency:"RON",
                responseDeadline:before(120),closedAt:before(125),status:"CLOSED"}});
            const recipient = await tx.rfqRecipient.create({data:{...party,rfqId:rfq.id,
                status:"RESPONDED",respondedAt:before(130),expiresAt:rfq.responseDeadline}});
            const amounts = {currency:"RON",subtotalMinor:10000n,discountMinor:0n,taxMinor:0n,totalMinor:10000n};
            const offer = await tx.vendorOffer.create({data:{...party,...amounts,rfqId:rfq.id,
                rfqRecipientId:recipient.id,createdById:provider,status:"ACCEPTED",
                submittedAt:before(130),acceptedAt:before(125)}});
            const version = await tx.vendorOfferVersion.create({data:{...party,...amounts,
                offerId:offer.id,versionNumber:1,createdById:provider,taxableBaseMinor:10000n,
                availabilityConfirmation:"Test",deliveryTimeline:"Test",cancellationTerms:"Test",
                contentHash:createHash("sha256").update(offer.id).digest("hex")}});
            await tx.requestForQuote.update({where:{id:rfq.id},data:{awardedOfferId:offer.id}});
            const row = await tx.vendorBooking.create({data:{...party,rfqId:rfq.id,offerId:offer.id,
                title:booking,status:"COMPLETED",currency:"RON",totalMinor:10000n,createdById:userId,
                acceptedOfferVersionId:version.id,acceptedOfferVersion:1,vendorSnapshot:{displayName},
                serviceStartAt:before(90),serviceEndAt:before(30),confirmedAt:before(100)}});
            return row.id;
        });
    } finally { await db.onModuleDestroy(); }
}
seed().then(id => process.stdout.write(id)).catch(() => process.exit(2));
"""


def seed(owner, base, provider, provider_id, address):
    require(not qa.api._request(provider, "/vendor-organizations")["items"]
            and not qa.api._request(owner, base + "/bookings")["items"]
            and not qa.api._request(owner, base + "/review-eligibilities")["items"],
            "Conturile de test nu sunt goale.")
    data = dict(displayName=PROVIDER, legalName=PROVIDER, country="România", contactEmail=address)
    request = Request(qa.api._BASE + "/vendor-organizations", method="POST", data=json.dumps(data).encode(),
                      headers={"Content-Type": "application/json", "Idempotency-Key": str(uuid4()),
                               "X-CSRF-Token": qa.workspace.csrf(provider)})
    with provider.open(request, timeout=16) as response:
        require(response.status == 201, "Organizația de test nu a fost creată.")
        org = json.load(response)["data"]
    vendor_id = str(UUID(org["id"]))
    require(org["displayName"] == PROVIDER and org["role"] == "vendor_owner" and org["status"] == "ACTIVE"
            and not qa.api._request(provider, "/vendor-organizations/" + vendor_id + "/profile"),
            "Organizația de test nu este privată.")
    owner_id, handle, _ = runner.current_fixture
    require(owner is handle and re.fullmatch("Forum[0-9a-f]{8}", c.TITLE), "Eveniment neașteptat.")
    ids = [str(UUID(v)) for v in (owner_id, base.split("/")[-1], provider_id, vendor_id)]
    result = subprocess.run(["node", "-e", SEED], cwd=Path(__file__).resolve().parents[2] / "apps/api",
                            env={"PATH": os.environ["PATH"]}, timeout=22, input=json.dumps(ids + [c.TITLE, PROVIDER, BOOKING]).encode(),
                            stdout=subprocess.PIPE, stderr=subprocess.DEVNULL)
    require(result.returncode == 0, "Pregătirea rezervării sintetice a eșuat.")
    booking_id = str(UUID(result.stdout.decode()))
    row, = qa.api._request(owner, base + "/bookings")["items"]
    require(row["id"] == booking_id and row["status"] == "COMPLETED" and row["title"] == BOOKING
            and row["vendorOrganizationId"] == vendor_id, "Rezervarea locală nu este eligibilă.")
    return booking_id, vendor_id


def select_grade(label, grade):
    # A compact caption is smaller than the spinner it labels. Only tap a fully visible selector.
    for _ in range(10):
        nodes = c.rotation.snapshot()
        start = next((i for i, n in enumerate(nodes) if n.get("text") == label), None)
        if start is not None:
            field = next((n for n in nodes[start + 1:] if n.get("class") in
                          ("android.widget.Spinner", "android.widget.TextView")), None)
            if field is not None and field.get("class") == "android.widget.Spinner":
                left, top, right, bottom = map(int, re.findall(r"-?\d+", field.get("bounds")))
                if 0 <= left < right <= 500 and 0 <= top < bottom <= HEIGHT - 30 and bottom - top >= 60:
                    require(field.get("clickable") == field.get("enabled") == "true", "Selector inactiv.")
                    c.rotation.tap(field)
                    c.click(str(grade))
                    return
        visible = [i for i, (name, _, _) in enumerate(GRADES) if any(n.get("text") == name for n in nodes)]
        target = next(i for i, row in enumerate(GRADES) if row[0] == label)
        up = (visible and min(visible) > target) or (not visible and any(n.get("text") == SAVE for n in nodes))
        y1, y2 = ("512", "735") if up else ("735", "512")
        c.local.shell("input", "swipe", "482", y1, "482", y2, "480")
        c.sleep(.35)
    raise c.rotation.Failure("Selectorul pentru notă nu este disponibil.")


def exercise(owner):
    c.sign_in()
    base, grants = w.prepare(owner)
    require({"review.read", "review.write", "review.publish", "booking.read"} <= grants,
            "Drepturi incomplete pentru recenzie.")
    c.step("M107 rezervare sintetică între două conturi locale")
    address = "v" + secrets.token_hex(8) + "@qa.test"
    with qa.new_account(address, "Test9" + secrets.token_hex(12), "SERVICE_PROVIDER") as (vendor, uid, messages):
        booking, organization = seed(owner, base, vendor, uid, address)

        def get(route):
            return qa.api._request(owner, base + route)

        def eligible():
            row, = get("/review-eligibilities")["items"]
            require(row["bookingId"] == booking and row["booking"]["status"] == "COMPLETED"
                    and row["vendorOrganizationId"] == organization and row["status"] == "ELIGIBLE"
                    and row["eligibleUserId"] == str(runner.current_fixture[0]), "Eligibilitate incorectă.")
            return row

        def open_reviews():
            closing.open_row(c, closing.enter(), "Recenzii")
            w.wait_page("Recenzii", BOOKING)

        open_reviews()
        w.wait_page("Recenzii", BOOKING, prefix=PROVIDER + " · Poți scrie o recenzie")
        initial = eligible()
        require(initial["review"] is None, "Recenzie deja existentă.")
        c.click(BOOKING)
        nodes = w.wait_page("Recenzie", BOOKING, PROVIDER, "Cum a fost colaborarea?", "Titlu")
        stars, = [n for n in nodes if n.get("class") == "android.widget.RatingBar"
                  and n.get("content-desc") == "Nota generală din 5 stele" and n.get("enabled") == "true"]
        x, y, right, bottom = map(int, re.findall(r"\d+", stars.get("bounds")))
        require(0 <= x < right <= 500 and 0 <= y < bottom <= HEIGHT
                and right - x >= 5 * 60 and bottom - y >= 60, "Control de evaluare inaccesibil.")
        c.capture("M107-empty", HEIGHT)
        c.note("rating", bounds=[x, y, right, bottom])
        c.local.tap(x + (right - x) * 9 // 10, (y + bottom) // 2)
        w.wait_page("Recenzie", BOOKING, PROVIDER, "Cum a fost colaborarea?", "Titlu")
        c.capture("M107-rated", HEIGHT)
        c.fill("Titlu", TITLE)
        field = c.controls("Experiența ta", editor=True)
        require(field.get("text", "") in ("", "Ce le-ai spune altor organizatori?"), "Câmp precompletat.")
        c.local.type_at(*c.intents.center(field), BODY)
        require(c.controls("Experiența ta", editor=True).get("text") == BODY, "Text nereținut.")
        c.capture("M107", HEIGHT)
        c.click(SAVE)
        c.screen("Completează toate notele.")
        c.dialog_button("Am înțeles")
        require(eligible() == initial, "Ciornă fără note complete.")
        c.step("M107 completarea criteriilor și confirmarea explicită")
        for label, _, score in GRADES:
            select_grade(label, score)
        c.click(SAVE)
        c.screen("Confirmă autenticitatea recenziei.")
        c.dialog_button("Am înțeles")
        require(eligible() == initial, "Ciornă fără confirmare.")
        c.click(CONFIRM)
        c.capture("M107-grades", HEIGHT)
        c.click(SAVE)
        w.wait_page(TITLE, "Ciornă", BODY, "Nota generală · 5/5")
        first = eligible()
        review_id = str(UUID(first["review"]["id"]))

        def audit(count):
            row = eligible()
            review = get("/reviews/" + review_id)
            review["criteria"].sort(key=lambda item: (item["versionId"], item["criterion"]))
            require(row["id"] == initial["id"] and row["review"]["id"] == review_id
                    and review["eligibilityId"] == row["id"] and review["bookingId"] == booking
                    and review["authorUserId"] == row["eligibleUserId"] and review["status"] == "DRAFT"
                    and review["publishedAt"] is None and review["publishedVersionId"] is None
                    and len(review["versions"]) == count and len(review["criteria"]) == 6 * count
                    and review["currentDraftVersionId"] == review["versions"][-1]["id"],
                    "Ciornă sau versiune incorectă.")
            for i, version in enumerate(review["versions"], 1):
                expected = {key: rating for _, key, rating in GRADES}
                actual = {item["criterion"]: item["rating"] for item in review["criteria"]
                          if item["versionId"] == version["id"]}
                require(version["versionNumber"] == i and version["submittedAt"] is None
                        and version["title"] == TITLE and version["body"] == BODY + ("Edit" if i == 2 else "")
                        and version["overallRating"] == 5 and actual == version["criterionSnapshot"] == expected,
                        "S-au schimbat notele sau textul evaluării.")
            c.note("verified", versions=count, criteria=6, published=False)
            return review

        original = audit(1)
        c.capture("M107-draft", HEIGHT)
        c.step("M107 editarea ciornei și anularea publicării")
        c.click("Editează ciorna")
        w.wait_page("Recenzie", TITLE, BODY)
        field = c.controls("Experiența ta", editor=True)
        c.rotation.tap(field)
        c.local.shell("input", "keyevent", "KEYCODE_MOVE_END")
        c.local.shell("input", "text", "Edit")
        require(c.controls("Experiența ta", editor=True).get("text") == BODY + "Edit", "Text neactualizat.")
        require(c.controls(CONFIRM).get("checked") == "false", "Confirmare preselectată.")
        c.click(CONFIRM)
        c.click(SAVE)
        w.wait_page(TITLE, "Ciornă", BODY + "Edit")
        saved = audit(2)
        require(saved["version"] == original["version"] + 1 and saved["versions"][0] == original["versions"][0],
                "Istoric sau versiune neașteptată.")
        c.click("Trimite pentru publicare")
        c.screen("Trimiți recenzia?")
        c.dialog_button("Anulează")
        require(audit(2) == saved, "Recenzie modificată după anularea trimiterii.")
        c.click("Publică")
        c.screen("Publici recenzia?")
        c.capture("M107-confirm", HEIGHT)
        c.dialog_button("Anulează")
        require(audit(2) == saved, "Recenzie modificată după anulare.")
        open_reviews()
        c.controls(PROVIDER + " · Ciornă")
        c.click(BOOKING)
        w.wait_page(TITLE, "Ciornă", BODY + "Edit", "Nota generală · 5/5")
        require(audit(2) == saved and not get("/payments")["items"]
                and not qa.api._request(vendor, "/vendor-organizations/" + organization + "/profile")
                and qa.inbox(address) == messages, "Efecte neașteptate în conturile QA.")
    w.assert_empty(owner, base)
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
        print("PASS recenzie pe rezervare sintetică, validări, două versiuni și anularea publicării.")
    except (Exception, SystemExit) as exc:
        frames = [f.lineno for f in traceback.extract_tb(exc.__traceback__)]
        c.note("failure", error=type(exc).__name__, lines=frames)
        print("FAIL recenzie", c.stage, type(exc).__name__, frames)
        sys.exit(1)
    finally:
        (c.target / "audit.json").write_text(json.dumps(c.diagnostics, ensure_ascii=False, indent=2))
