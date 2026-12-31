#!/usr/bin/env python3
"""M083. Two unpublished QA organizations, a closed RFQ, no delivery or booking."""
from contextlib import ExitStack
from importlib.util import module_from_spec, spec_from_file_location
import json
import os
from pathlib import Path
import re
import secrets
import signal
import subprocess
import sys
import traceback
from urllib.request import Request
from uuid import UUID, uuid4

sys.dont_write_bytecode = True
spec = spec_from_file_location("comparison_booking", Path(__file__).with_name("android-booking-flow.py"))
booking = module_from_spec(spec)
spec.loader.exec_module(booking)
runner, review = booking.runner, booking.review
c, w, qa, require = runner.c, runner.w, runner.qa, runner.require
HEIGHT = 1055
PAGE = "Compară ofertele"
DETAIL = "Vezi oferta aleasă"
REFRESH = "Actualizează ofertele"
TOTAL = ("4000,00 RON", "4500,00 RON")
DEPOSIT = ("1000,00 RON", "1500,00 RON")
UNLISTED = "Profil indisponibil"
LIGHT = ("Incluse", "Separat")
STATUS = ("Ofertă primită", "În analiză")
DELIVERY = ("Montaj la 14", "Montaj la 15")
CANCEL = ("Cu 14 zile înainte", "Cu 30 de zile înainte")

# As in android-review-flow, the API would require a public vendor and a sent
# request. Insert only isolated prerequisites. Never enqueue delivery or award.
SEED = r"""
const fs = require("node:fs");
const {createHash} = require("node:crypto");
const env = require("dotenv").parse(fs.readFileSync("../../.env"));
const url = new URL(env.DATABASE_URL);
const {userId,workspaceId,title,people} = JSON.parse(fs.readFileSync(0,"utf8"));
if ((env.NODE_ENV ?? "development") !== "development" ||
    (env.DATABASE_PURPOSE ?? "persistent-runtime") !== "persistent-runtime" ||
    url.protocol !== "postgresql:" || url.hostname !== "127.0.0.1" || url.hash ||
    !["","?schema=public"].includes(url.search) || !/^Forum[0-9a-f]{8}$/.test(title) ||
    people.length!==2 || new Set([userId,...people.map(v=>v.provider)]).size!==3 ||
    new Set(people.map(v=>v.vendorOrganizationId)).size!==2 ||
    people.some(v=>!/^AtelierQA[0-9a-f]{10}$/.test(v.displayName))) process.exit(2);
const {DatabaseService}=require("./dist/common/database.service.js");
const db=new DatabaseService({NODE_ENV:"development", DATABASE_PURPOSE:"persistent-runtime",
                              DATABASE_URL:env.DATABASE_URL});
async function seed(){
  await db.onModuleInit();
  try {
    const createdAt={gte:new Date(Date.now()-300000)};
    for(const {provider,vendorOrganizationId,displayName} of people){
      await db.withContext({userId:provider,vendorOrganizationId},async tx=>{
        await tx.vendorOrganization.findFirstOrThrow({where:{id:vendorOrganizationId,displayName,
            createdById:provider,createdAt,status:"ACTIVE",deletedAt:null}});
        if(await tx.vendorProfile.count({where:{vendorOrganizationId}})) throw Error();
      });
    }
    return await db.withContext({userId,workspaceId},async tx=>{
      await tx.workspace.findFirstOrThrow({where:{id:workspaceId,title,createdAt,
        createdById:userId,status:"ACTIVE",currency:"RON",deletedAt:null}});
      if(await tx.requestForQuote.count({where:{workspaceId}}) ||
         await tx.vendorBooking.count({where:{workspaceId}})) throw Error();
      const before=m=>new Date(Date.now()-m*60000);
      const rfq=await tx.requestForQuote.create({data:{workspaceId,createdById:userId,
        title:"DJ",description:"Proba privata QA",category:"MUSIC",currency:"RON",
        eventDate:new Date("2027-09-12T00:00:00Z"),responseDeadline:before(120),
        closedAt:before(119),status:"CLOSED"}});
      const rfqId=rfq.id;
      const questions=[];
      for(const question of ["Durată","Lumini"]){
        questions.push(await tx.rfqQuestion.create({data:{workspaceId,rfqId,question,
          responseType:"TEXT",required:true,position:questions.length}}));
      }
      // Create the higher price first. The comparison must reorder by total.
      for(const i of [1,0]){
        const {provider,vendorOrganizationId}=people[i];
        const party={workspaceId,vendorOrganizationId};
        const recipient=await tx.rfqRecipient.create({data:{...party,rfqId,position:i,
          status:"RESPONDED",respondedAt:before(130+i),expiresAt:rfq.responseDeadline}});
        const amount=i?450000n:400000n;
        const money={currency:"RON",subtotalMinor:amount,discountMinor:0n,taxMinor:0n,
                     totalMinor:amount,depositMinor:i?150000n:100000n};
        const offer=await tx.vendorOffer.create({data:{...party,...money,rfqId,
          rfqRecipientId:recipient.id,createdById:provider,status:i?"UNDER_REVIEW":"SUBMITTED",
          submittedAt:before(130+i)}});
        const terms={availabilityConfirmation:"Confirmată",deliveryTimeline:i?"Montaj la 15":"Montaj la 14",
                     cancellationTerms:i?"Cu 30 de zile înainte":"Cu 14 zile înainte"};
        const version=await tx.vendorOfferVersion.create({data:{...party,...money,...terms,offerId:offer.id,
          versionNumber:1,createdById:provider,taxableBaseMinor:amount,
          contentHash:createHash("sha256").update(offer.id).digest("hex")}});
        const scope={...party,offerVersionId:version.id};
        await tx.vendorOfferLineItem.create({data:{...scope,type:"SERVICE",name:"Program DJ",
          description:"Muzică",quantity:8,unit:"ore",unitPriceMinor:amount/8n,lineTotalMinor:amount}});
        if(i) await tx.vendorOfferLineItem.create({data:{...scope,type:"SERVICE",name:"Iluminare",
          description:"Supliment",quantity:1,unit:"set",position:1,optional:true,selected:false,
          unitPriceMinor:30000n,lineTotalMinor:30000n}});
        for(const [j,value] of ["8 ore",i?"Separat":"Incluse"].entries()){
          await tx.vendorOfferAnswer.create({data:{...scope,questionId:questions[j].id,value}});
        }
      }
      return rfqId;
    });
  } finally {await db.onModuleDestroy();}
}
seed().then(id=>process.stdout.write(id)).catch(()=>process.exit(2));
"""


def organization(stack, name):
    email = "v" + secrets.token_hex(8) + "@qa.test"
    vendor, uid, messages = stack.enter_context(
        qa.new_account(email, "Test9" + secrets.token_hex(12), "SERVICE_PROVIDER"))
    require(not qa.api._request(vendor, "/vendor-organizations")["items"], "Cont furnizor neizolat.")
    data = dict(displayName=name, legalName=name, country="România", contactEmail=email)
    request = Request(qa.api._BASE + "/vendor-organizations", method="POST", data=json.dumps(data).encode(),
                      headers={"Content-Type": "application/json", "Idempotency-Key": str(uuid4()),
                               "X-CSRF-Token": qa.workspace.csrf(vendor)})
    with vendor.open(request, timeout=16) as response:
        require(response.status == 201, "Organizația sintetică nu a fost creată.")
        org = json.load(response)["data"]
    key = str(UUID(org["id"]))
    require(org["displayName"] == name and org["role"] == "vendor_owner" and org["status"] == "ACTIVE",
            "Organizație neașteptată.")

    def private():
        require(not qa.api._request(vendor, "/vendor-organizations/" + key + "/profile")
                and qa.inbox(email) == messages, "Profil publicat sau mesaj suplimentar.")

    private()
    return dict(provider=str(UUID(uid)), vendorOrganizationId=key, displayName=name), private


def seed(owner, base, people):
    uid, handle, _ = runner.current_fixture
    require(owner is handle and re.fullmatch("Forum[0-9a-f]{8}", c.TITLE), "Eveniment neașteptat.")
    data = dict(userId=str(UUID(uid)), workspaceId=str(UUID(base.split("/")[-1])), title=c.TITLE, people=people)
    result = subprocess.run(["node", "-e", SEED], cwd=Path(__file__).resolve().parents[2] / "apps/api",
                            env={"PATH": os.environ["PATH"]}, timeout=24, input=json.dumps(data).encode(),
                            stdout=subprocess.PIPE, stderr=subprocess.DEVNULL)
    require(result.returncode == 0, "Pregătirea ofertelor sintetice a eșuat.")
    return str(UUID(result.stdout.decode()))


def audit(owner, base, people, rfq):
    def get(path):
        return qa.api._request(owner, base + path)

    path = "/rfqs/" + rfq
    request = get(path)
    preview = get(path + "/recipient-preview")
    compared = get(path + "/offer-comparison")
    require(request["id"] == compared["rfqId"] == rfq and request["workspaceId"] == base.split("/")[-1]
            and request["status"] == "CLOSED" and not request["awardedOfferId"] and not request["sentAt"]
            and request["offerCount"] == request["progress"]["responded"] == 2
            and not preview["canSend"] and len(preview["items"]) == 2
            and all(row["vendor"] is None and not row["deliverable"] for row in preview["items"])
            and compared["currency"] == "RON" and compared["recommendation"] is None,
            "Cerere, comparație sau destinație neașteptată.")
    questions = {q["id"]: q["question"] for q in request["questions"]}
    require(len(questions) == 2 and len(compared["items"]) == 2, "Oferta sau întrebările lipsesc.")
    for i, row in enumerate(compared["items"]):
        standalone = get("/offers/" + str(UUID(row["id"])))
        version, recipient = row["currentVersion"], request["recipients"][i]
        require(standalone == {k: v for k, v in row.items() if k != "score"}
                and row["score"]["total"] == (100, 89)[i]
                and row["workspaceId"] == request["workspaceId"] == version["workspaceId"]
                and row["vendorOrganizationId"] == version["vendorOrganizationId"] ==
                recipient["vendorOrganizationId"] == people[i]["vendorOrganizationId"]
                and recipient["sentAt"] is None and row["rfqRecipientId"] == recipient["id"]
                and row["rfqId"] == rfq and row["id"] == version["offerId"]
                and row["vendor"] is None and row["negotiationThreadId"] is None
                and row["acceptedAt"] is None and row["status"] == ("SUBMITTED", "UNDER_REVIEW")[i],
                "Identitatea, ordinea sau starea ofertei diferă.")
        require(row["currency"] == version["currency"] == "RON"
                and row["currentVersionNumber"] == version["versionNumber"] == 1
                and row["totalMinor"] == version["totalMinor"] == (400000, 450000)[i]
                and row["depositMinor"] == version["depositMinor"] == (100000, 150000)[i]
                and version["deliveryTimeline"] == DELIVERY[i] and version["cancellationTerms"] == CANCEL[i]
                and {questions[a["questionId"]]: a["value"] for a in row["answers"]} ==
                {"Durată": "8 ore", "Lumini": LIGHT[i]}, "Sume sau răspunsuri neașteptate.")
        lines = row["lineItems"]
        require(sum(line["lineTotalMinor"] for line in lines if line["selected"]) == row["totalMinor"]
                and all(line["offerVersionId"] == version["id"] for line in lines)
                and [line["name"] for line in lines if line["optional"] and not line["selected"]]
                == (["Iluminare"] if i else []), "Serviciile opționale au fost incluse în preț.")
    require(all(not get(route)["items"] for route in ("/bookings", "/contracts", "/payments")),
            "Rezervări, contracte sau plăți neașteptate.")
    c.note("verified", offers=2, bookings=0, payments=0, deliverable=0)
    return request, compared


def center_x(node):
    left, top, right, bottom = map(int, re.findall(r"-?\d+", node.get("bounds", "")))
    require(0 <= left < right <= 500 and 0 <= top < bottom <= HEIGHT, "Coloană în afara ecranului.")
    return (left + right) // 2


def comparison(selected, capture=None):
    nodes = w.wait_page(PAGE, *TOTAL, prefix="DJ · 12 septembrie")
    radios = sorted((n for n in nodes if n.get("class") == "android.widget.RadioButton"),
                    key=center_x)
    require(len(radios) == 2, "Comparația nu are două opțiuni distincte.")
    for index, node in enumerate(radios):
        desc = f"Oferta {index+1} din 2 · {UNLISTED} · {TOTAL[index]}"
        require(node.get("text") == f"Oferta {index+1}", "Ofertele fără profil au etichete vizuale ambigue.")
        require(node.get("checked") == str(index == selected).lower() and node.get("content-desc") == desc
                and node.get("clickable") == node.get("enabled") == "true",
                "Selecția sau identificarea accesibilă a ofertei diferă.")
        price, = [n for n in nodes if n.get("text") == TOTAL[index]]
        require(abs(center_x(node) - center_x(price)) < 8,
                "Prețul nu corespunde coloanei selectabile.")
    if capture:
        c.capture(capture, HEIGHT)
    return nodes, radios


def detail(index):
    c.click(DETAIL)
    nodes = w.wait_page("Ofertă primită", UNLISTED, "Total · " + TOTAL[index], STATUS[index] + " · Versiunea 1")
    c.capture("M083-offer-" + str(index+1), HEIGHT)
    controls = ["Program DJ"]
    if index:
        controls.append("Iluminare")
    controls.extend(["Avans", DEPOSIT[index], DELIVERY[index], CANCEL[index], "Lumini", LIGHT[index]])
    c.inspect_controls(controls, nodes)
    c.back()
    comparison(index)


def enter():
    booking.actions()
    c.click("Cereri de ofertă")
    nodes = w.wait_page("Cereri de ofertă", c.TITLE)
    c.inspect_controls(("DJ", "Închisă · Oferte 2"), nodes)
    c.click("DJ")
    w.wait_page("DJ", "Închisă", "Proba privata QA")
    c.click(PAGE)


def exercise(owner):
    c.sign_in()
    base, _ = w.prepare(owner)
    grants = runner.test_plan(owner, base, "PRO")
    require({"marketplace.read", "rfq.read", "offer.read", "booking.read", "contract.read", "payment.read"} <= grants,
            "Acces comercial incomplet.")
    with ExitStack() as stack:
        c.step("M083 · două organizații fără profil și două oferte sintetice")
        people, checks = zip(*(organization(stack, name) for name in
                              (review.PROVIDER, "AtelierQA" + secrets.token_hex(5))), strict=True)
        rfq = seed(owner, base, people)
        initial = audit(owner, base, people, rfq)
        c.step("M083 · coloane ordonate după preț și selecție accesibilă")
        enter()
        _, buttons = comparison(0, "M083")
        c.rotation.tap(buttons[1])
        nodes, _ = comparison(1, "M083-selected")
        values = c.inspect_controls(("Durată", "8 ore", "Lumini", *LIGHT, "Avans", *DEPOSIT,
                                     "Disponibilitate", "Livrare", *DELIVERY, "Servicii incluse",
                                     "Program DJ · 8 ore", "Opționale neincluse", "Iluminare",
                                     "Anulare", *CANCEL, DETAIL, REFRESH), nodes)
        for pair in (LIGHT, DEPOSIT, DELIVERY, CANCEL):
            left, right = [center_x(values[key]) for key in pair]
            require(left < 250 < right, "Comparația a inversat valorile între coloane.")
        c.capture("M083-terms", HEIGHT)
        c.step("M083 · actualizarea păstrează selecția, detalii și revenire")
        c.click(REFRESH)
        comparison(1)
        detail(1)
        _, buttons = comparison(1)
        c.rotation.tap(buttons[0])
        comparison(0)
        detail(0)
        c.back()
        w.wait_page("DJ", "Închisă", "Proba privata QA")
        require(audit(owner, base, people, rfq) == initial, "Selectarea ofertelor a modificat datele.")
        c.step("M083 · repornire și recitire fără atribuire")
        enter()
        comparison(0, "M083-restored")
        require(audit(owner, base, people, rfq) == initial, "Oferta a fost modificată la repornire.")
        for check in checks:
            check()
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
        print("PASS M083 · comparație privată cu două oferte, actualizare, detalii și repornire.")
    except (Exception, SystemExit) as exc:
        frames = [f.lineno for f in traceback.extract_tb(exc.__traceback__)]
        c.note("failure", error=type(exc).__name__, lines=frames)
        print("FAIL M083", c.stage, type(exc).__name__, frames)
        sys.exit(1)
    finally:
        (c.target / "audit.json").write_text(json.dumps(c.diagnostics, ensure_ascii=False, indent=2))
