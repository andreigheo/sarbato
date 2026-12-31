#!/usr/bin/env python3
"""M257. Private UNDER_REVIEW fixture, Android reply draft only. Never publish."""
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
spec = spec_from_file_location("private_review", Path(__file__).with_name("android-review-flow.py"))
review = module_from_spec(spec)
spec.loader.exec_module(review)
runner, c, w, qa, require = review.runner, review.c, review.w, review.qa, review.require
HEIGHT = 1056
BASE = "/vendor-organizations"
TITLE = "5/5 · " + review.TITLE
PAGE = "Răspuns la recenzie"
REPLY = "MultumimPentruFeedback"
DRAFT = "Răspuns în schiță"

# putReply accepts UNDER_REVIEW with an assigned version. Marketplace and the
# public RLS policy require PUBLISHED. Move only this newly created QA draft
# directly into the private moderation state, without publication or a profile.
PRIVATE_REVIEW = r"""
const fs = require("node:fs");
const env = require("dotenv").parse(fs.readFileSync("../../.env"));
const url = new URL(env.DATABASE_URL);
const [userId,workspaceId,provider,vendorOrganizationId,title,displayName,
       bookingId,reviewId,versionId,eligibilityId,heading,body] = JSON.parse(fs.readFileSync(0,"utf8"));
if ((env.NODE_ENV ?? "development") !== "development" ||
    (env.DATABASE_PURPOSE ?? "persistent-runtime") !== "persistent-runtime" ||
    url.protocol !== "postgresql:" || url.hostname !== "127.0.0.1" || url.hash ||
    !["","?schema=public"].includes(url.search) || userId === provider ||
    !/^Forum[0-9a-f]{8}$/.test(title) || !/^AtelierQA[0-9a-f]{10}$/.test(displayName)) process.exit(2);
const {DatabaseService} = require("./dist/common/database.service.js");
const db = new DatabaseService({NODE_ENV:"development", DATABASE_PURPOSE:"persistent-runtime",
                                DATABASE_URL:env.DATABASE_URL});
async function prepare() {
    await db.onModuleInit();
    try {
        const createdAt = {gte:new Date(Date.now()-300000)};
        await db.withContext({userId:provider,vendorOrganizationId}, async tx => {
            await tx.vendorOrganization.findFirstOrThrow({where:{id:vendorOrganizationId,displayName,
                createdById:provider,createdAt,status:"ACTIVE",deletedAt:null}});
            if (await tx.vendorProfile.count({where:{vendorOrganizationId}}) ||
                await tx.vendorReviewReply.count({where:{vendorOrganizationId}})) throw Error();
        });
        await db.withContext({userId,workspaceId}, async tx => {
            await tx.workspace.findFirstOrThrow({where:{id:workspaceId,title,createdAt,
                createdById:userId,status:"ACTIVE",deletedAt:null}});
            const parties = {workspaceId,vendorOrganizationId,bookingId};
            await tx.vendorBooking.findFirstOrThrow({where:{id:bookingId,workspaceId,vendorOrganizationId,
                status:"COMPLETED",createdById:userId,createdAt}});
            const now = new Date();
            const assigned = await tx.reviewEligibility.updateMany({where:{...parties,id:eligibilityId,
                eligibleUserId:userId,createdAt,status:"ELIGIBLE"},
                data:{status:"CONSUMED",consumedAt:now,version:{increment:1}}});
            const snapshot = await tx.vendorReviewVersion.updateMany({where:{reviewId,id:versionId,createdAt,
                versionNumber:1,immutable:false,createdById:userId,title:heading,body},
                data:{immutable:true,submittedAt:now}});
            const result = await tx.vendorReview.updateMany({where:{...parties,id:reviewId,authorUserId:userId,
                eligibilityId,createdAt,status:"DRAFT",currentDraftVersionId:versionId,publishedVersionId:null,
                publishedAt:null,title:heading},data:{status:"UNDER_REVIEW",currentDraftVersionId:null,
                publishedVersionId:versionId,version:{increment:1}}});
            if (assigned.count !== 1 || snapshot.count !== 1 || result.count !== 1) throw Error();
        });
    } finally { await db.onModuleDestroy(); }
}
prepare().then(()=>process.stdout.write("ok")).catch(()=>process.exit(2));
"""


def fixture(source, data):
    process = subprocess.run(["node", "-e", source], cwd=Path(__file__).resolve().parents[2] / "apps/api",
                             env={"PATH": os.environ["PATH"]}, timeout=22, input=json.dumps(data).encode(),
                             stdout=subprocess.PIPE, stderr=subprocess.DEVNULL)
    require(process.returncode == 0, "Pregătirea datelor sintetice a eșuat.")
    return process.stdout.decode()


def create(account, path, body):
    require(path == BASE or re.fullmatch(r"/workspaces/[a-f0-9-]{36}/reviews", path), "Rută neașteptată.")
    request = Request(qa.api._BASE + path, method="POST", data=json.dumps(body).encode(),
                      headers={"Content-Type": "application/json", "Idempotency-Key": str(uuid4()),
                               "X-CSRF-Token": qa.workspace.csrf(account)})
    with account.open(request, timeout=16) as response:
        require(response.status == 201, "Crearea datelor private a eșuat.")
        return json.load(response)["data"]


def setup(provider, owner, user, base):
    provider_id, handle, _ = runner.current_fixture
    require(handle is provider and user != provider_id and re.fullmatch("Forum[0-9a-f]{8}", c.TITLE)
            and not qa.api._request(provider, BASE)["items"]
            and not qa.api._request(owner, base + "/review-eligibilities")["items"], "Conturi de test incorecte.")
    org = create(provider, BASE, dict(displayName=review.PROVIDER, legalName=review.PROVIDER,
                                     country="România", contactEmail=runner.local.EMAIL))
    org_id = str(UUID(org["id"]))
    route = BASE + "/" + org_id
    row, = qa.api._request(provider, BASE)["items"]
    require(row["id"] == org_id and row["role"] == "vendor_owner" and row["status"] == "ACTIVE"
            and {"vendor.review.read", "vendor.review.reply"} <= set(row["capabilities"])
            and not qa.api._request(provider, route + "/profile")
            and not qa.api._request(provider, route + "/reviews")["items"], "Organizație nelistată neconfirmată.")
    context = [str(UUID(v)) for v in (user, base.split("/")[-1], provider_id, org_id)] + [c.TITLE, review.PROVIDER]
    booking = str(UUID(fixture(review.SEED, context + [review.BOOKING])))
    eligible, = qa.api._request(owner, base + "/review-eligibilities")["items"]
    require(eligible["bookingId"] == booking and eligible["vendorOrganizationId"] == org_id
            and eligible["eligibleUserId"] == user and eligible["status"] == "ELIGIBLE"
            and eligible["review"] is None, "Rezervare sintetică neeligibilă.")
    eligibility = str(UUID(eligible["id"]))
    record = create(owner, base + "/reviews", dict(eligibilityId=eligibility, authenticityConfirmed=True,
                    title=review.TITLE, body=review.BODY, publicDisplayName="Organizator QA", overallRating=5,
                    criteria={key: score for _, key, score in review.GRADES}))
    rid = str(UUID(record["id"]))
    vid = str(UUID(record["currentDraftVersionId"]))
    require(record["status"] == "DRAFT" and record["authorUserId"] == user and record["bookingId"] == booking
            and record["publishedVersionId"] is None and record["publishedAt"] is None,
            "Recenzia inițială nu este privată.")
    require(fixture(PRIVATE_REVIEW, context + [booking, rid, vid, eligibility, review.TITLE, review.BODY]) == "ok",
            "Versiunea privată nu a fost confirmată.")
    return org_id, rid, vid


def open_review(saved=False):
    runner.login.stop_localqa()
    c.launch()
    runner.rotation.tap(runner.login.welcome())
    c.screen("Unde vrei să intri?")
    c.click("Cont de furnizor")
    w.wait_page("Organizațiile mele", review.PROVIDER)
    c.click(review.PROVIDER)
    w.wait_page("Furnizor", review.PROVIDER, "Azi")
    c.click("Mai mult")
    w.wait_page("Meniu furnizor")
    c.click("Recenzii")
    w.wait_page("Recenzii", TITLE, "De răspuns (1)")
    c.click("De răspuns (1)")
    w.wait_page("Recenzii", "Toate recenziile", TITLE)
    c.click(TITLE)
    w.wait_page(PAGE, TITLE, review.BODY)
    if saved:
        c.controls(DRAFT)
        require(c.controls("Răspuns", editor=True).get("text") == REPLY, "Schița nu a revenit.")


def exercise(provider):
    c.sign_in()
    personal, _ = w.prepare(provider)
    address = "review" + secrets.token_hex(8) + "@qa.test"
    with qa.new_account(address, "Test9" + secrets.token_hex(12)) as (owner, user, messages):
        base, grants = w.prepare(owner)
        require(base != personal and {"review.read", "review.write"} <= grants, "Spații sau drepturi greșite.")
        c.step("M257 · recenzie în verificare, organizație fără profil public")
        org_id, rid, vid = setup(provider, owner, user, base)
        org = BASE + "/" + org_id
        suffix = "/reviews/" + rid

        def audit(saved):
            require(not qa.api._request(provider, org + "/profile"), "Profil furnizor neașteptat.")
            private = qa.api._request(provider, org + suffix)
            author = qa.api._request(owner, base + suffix)
            for item in (private, author):
                version, = item["versions"]
                require(item["id"] == rid and item["status"] == "UNDER_REVIEW" and item["publishedAt"] is None
                        and item["vendorOrganizationId"] == org_id and item["workspaceId"] == base.split("/")[-1]
                        and item["authorUserId"] == user and item["publishedVersionId"] == version["id"] == vid
                        and version["immutable"] and version["body"] == review.BODY, "Recenzia inițială s-a modificat.")
            require(author["reply"] is None and private["dispute"] is None, "Răspuns expus sau contestație creată.")
            reply = private["reply"]
            if not saved:
                require(reply is None, "Răspuns creat înainte de salvare.")
                return None
            require(reply["reviewId"] == rid and reply["reviewVersionId"] == vid
                    and reply["vendorOrganizationId"] == org_id and reply["authorUserId"] == runner.current_fixture[0]
                    and reply["version"] == 1 and reply["status"] == "DRAFT" and reply["body"] == REPLY
                    and reply["publishedAt"] is None and reply["editedAt"] is None, "Schița este incorectă.")
            c.note("verified", version=1, published=False, authorVisible=False)
            return reply

        audit(False)
        open_review()
        c.fill("Răspuns", REPLY)
        c.capture("M257", HEIGHT)
        audit(False)
        c.click("Salvează schița")
        w.wait_page(PAGE, DRAFT, REPLY)
        saved = audit(True)
        c.step("M257 · anularea publicării păstrează răspunsul în schiță")
        c.click("Publică răspunsul")
        c.screen("Publici răspunsul?")
        c.capture("M257-confirm", HEIGHT)
        c.dialog_button("Anulează")
        require(audit(True) == saved, "Anularea a schimbat schița.")
        c.step("M257 · recitire după repornire din ambele conturi")
        open_review(True)
        c.capture("M257-restored", HEIGHT)
        require(audit(True) == saved and qa.inbox(address) == messages, "Versiune schimbată sau mesaj suplimentar.")
        w.assert_empty(owner, base)
        w.assert_empty(provider, personal)
        c.back()
        w.wait_page("Recenzii", TITLE)
        c.back()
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
        print("PASS M257 · schiță privată, anulare publicare și recitire.")
    except (Exception, SystemExit) as exc:
        frames = [f.lineno for f in traceback.extract_tb(exc.__traceback__)]
        c.note("failure", error=type(exc).__name__, lines=frames)
        print("FAIL răspuns furnizor", c.stage, type(exc).__name__, frames)
        sys.exit(1)
    finally:
        (c.target / "audit.json").write_text(json.dumps(c.diagnostics, ensure_ascii=False, indent=2))
