#!/usr/bin/env python3
"""M089. Private synthetic contract, local PDF and access checks. Never send or sign."""
from importlib.util import module_from_spec, spec_from_file_location
from pathlib import Path
from datetime import date
from urllib.request import Request
from uuid import UUID
import json
import os
import re
import secrets
import signal
import subprocess
import sys
import traceback

sys.dont_write_bytecode = True


def load(name):
    spec = spec_from_file_location(name, Path(__file__).with_name(name + ".py"))
    module = module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


review = load("android-review-flow")
storage = load("android-documents-flow")
runner, c, w, qa, require = review.runner, review.c, review.w, review.qa, review.require
storage.c = c
HEIGHT = 1055
review.BOOKING = "Contract DJ"
SUMMARY = "Servicii DJ"
PDF = "PDF pentru ambele părți"
OPEN = "Deschide documentul"
PREVIEW = "Previzualizează prima pagină"

# The commercial API creates the initial version only during an offer acceptance.
# Complete this precondition in the newly seeded local booking without delivery.
# All later reads, PDF materialization and access checks go through NestJS.
CONTRACT = r"""
const fs = require("node:fs");
const env = require("dotenv").parse(fs.readFileSync("../../.env"));
const url = new URL(env.DATABASE_URL);
const [userId,workspaceId,provider,vendorOrganizationId,bookingId,title,displayName,booking,summary] =
    JSON.parse(fs.readFileSync(0,"utf8"));
if ((env.NODE_ENV ?? "development") !== "development" ||
    (env.DATABASE_PURPOSE ?? "persistent-runtime") !== "persistent-runtime" ||
    url.protocol !== "postgresql:" || url.hostname !== "127.0.0.1" || url.hash ||
    !["","?schema=public"].includes(url.search) || userId === provider ||
    !/^Forum[0-9a-f]{8}$/.test(title) || !/^AtelierQA[0-9a-f]{10}$/.test(displayName)) process.exit(2);
const {DatabaseService} = require("./dist/common/database.service.js");
const {stableHash} = require("./dist/guests/sensitive.crypto.js");
const db = new DatabaseService({NODE_ENV:"development", DATABASE_PURPOSE:"persistent-runtime",
                                DATABASE_URL:env.DATABASE_URL});
async function create() {
    await db.onModuleInit();
    try {
        const createdAt = {gte:new Date(Date.now()-300000)};
        const vendor = await db.withContext({userId:provider,vendorOrganizationId}, async tx => {
            if (await tx.vendorProfile.count({where:{vendorOrganizationId}})) throw Error();
            return tx.vendorOrganization.findFirstOrThrow({where:{id:vendorOrganizationId,displayName,
                createdById:provider,createdAt,status:"ACTIVE",deletedAt:null}});
        });
        return await db.withContext({userId,workspaceId}, async tx => {
            await tx.workspace.findFirstOrThrow({where:{id:workspaceId,title,createdAt,
                createdById:userId,status:"ACTIVE",currency:"RON",deletedAt:null}});
            if (await tx.vendorContract.count({where:{workspaceId}})) throw Error();
            const party = {workspaceId,vendorOrganizationId};
            const row = await tx.vendorBooking.findFirstOrThrow({where:{...party,id:bookingId,title:booking,
                status:"COMPLETED",createdById:userId,createdAt,currency:"RON",totalMinor:10000n}});
            if (row.vendorSnapshot.displayName !== displayName) throw Error();
            const offer = await tx.vendorOfferVersion.findFirstOrThrow({where:{...party,createdById:provider,
                id:row.acceptedOfferVersionId,offerId:row.offerId,versionNumber:row.acceptedOfferVersion,
                currency:row.currency,totalMinor:row.totalMinor}});
            const record = await tx.vendorContract.create({data:{...party,bookingId,createdById:userId}});
            const totalMinor = Number(row.totalMinor), currency = row.currency, eventDate = row.serviceStartAt.toISOString();
            const cancellationTerms = offer.cancellationTerms;
            const data = {
                summary, cancellationTerms, serviceScope:{lineItemIds:[]},
                paymentTerms:{currency,depositMinor:null,totalMinor,paymentSchedule:[]},
                partySnapshots:{wedding:{workspaceId,title},vendor:{vendorOrganizationId,displayName,
                    legalName:vendor.legalName,country:vendor.country}},
                document:{parties:{weddingWorkspaceId:workspaceId,vendorOrganizationId},
                    event:{rfqId:row.rfqId,title:booking,eventDate},services:[],scope:[],exclusions:[],
                    dates:{serviceDate:eventDate},location:null,total:{amountMinor:totalMinor,currency},deposit:null,
                    paymentSchedule:[],cancellation:cancellationTerms,rescheduling:"Test",responsibilities:[],
                    forceMajeure:"Test",dataPrivacy:"Test",customClauses:[]}
            };
            await tx.vendorContractVersion.create({data:{...party,...data,contractId:record.id,versionNumber:1,
                kind:"INITIAL",createdById:userId,contentHash:stableHash(data)}});
            return record.id;
        });
    } finally { await db.onModuleDestroy(); }
}
create().then(id => process.stdout.write(id)).catch(() => process.exit(2));
"""


def seed(owner, base, vendor, provider, address):
    booking, organization = review.seed(owner, base, vendor, provider, address)
    require(not qa.api._request(owner, base + "/contracts")["items"], "Contract preexistent.")
    ids = [str(UUID(v)) for v in (runner.current_fixture[0], base.split("/")[-1], provider, organization, booking)]
    result = subprocess.run(["node", "-e", CONTRACT], cwd=Path(__file__).resolve().parents[2] / "apps/api",
                            env={"PATH": os.environ["PATH"]}, timeout=22,
                            input=json.dumps(ids + [c.TITLE, review.PROVIDER, review.BOOKING, SUMMARY]).encode(),
                            stdout=subprocess.PIPE, stderr=subprocess.DEVNULL)
    require(result.returncode == 0, "Contractul sintetic nu a putut fi pregătit.")
    return booking, organization, str(UUID(result.stdout.decode()))


def overview(pdf=None, version=1):
    nodes = w.wait_page(review.BOOKING, SUMMARY, "Schiță", "Valoare", "100 RON")
    if pdf is not None:
        expected = f"{review.PROVIDER} · Versiunea {version}" + (" · PDF" if pdf else "")
        require(sum(n.get("content-desc") == expected for n in nodes) == 1,
                "Starea PDF nu corespunde versiunii contractului.")
        c.note("contract-cover", currentPdf=pdf)


def visible_label(text):
    # Read a caption as text. It need not be tall enough to serve as a button.
    for step in range(10):
        nodes = c.rotation.snapshot()
        for node in nodes:
            if node.get("class") != "android.widget.TextView" or node.get("text") != text:
                continue
            left, top, right, bottom = map(int, re.findall(r"-?\d+", node.get("bounds")))
            if 0 <= left < right <= 500 and 0 < top < bottom < HEIGHT - 30:
                c.note("contract-caption", bounds=[left, top, right, bottom])
                return
        if step < 9:
            c.local.shell("input", "swipe", "482", "800", "482", "480", "550")
            c.sleep(.45)
    raise c.rotation.Failure("Text contractual absent sau tăiat.")


def enter(pdf=False, version=1):
    w.restore()
    w.enter_more()
    c.click("Contracte")
    nodes = w.wait_page("Contracte", review.PROVIDER)
    search, = [n for n in nodes if n.get("content-desc") == "Caută" and n.get("clickable") == "true"]
    field, = c.rotation.fields(nodes)
    require("Caută un contract" in (field.get("text"), field.get("hint")), "Căutare contractuală absentă.")
    row, = [n for n in nodes if n.get("clickable") == "true" and
            any(child.get("text") == review.PROVIDER for child in n.iter("node"))]
    for node in (search, field, row):
        left, top, right, bottom = map(int, re.findall(r"-?\d+", node.get("bounds")))
        require(node.get("enabled") == node.get("clickable") == "true" and min(right-left, bottom-top) >= 60
                and 0 <= left < right <= 500 and 0 <= top < bottom <= HEIGHT - 30, "Control contractual decupat.")
    if not (c.target / "M088.png").exists():
        c.capture("M088", HEIGHT)
    c.rotation.tap(row)
    overview(pdf=pdf, version=version)
    if not pdf and not (c.target / "M089-empty.png").exists():
        c.capture("M089-empty", HEIGHT)


def exercise(owner):
    c.sign_in()
    base, _ = w.prepare(owner)
    grants = runner.test_plan(owner, base, "PRO")
    require({"booking.read", "contract.read", "contract.review", "contract.write", "contract.export",
             "document.read", "document.download", "signature.read", "signature.create"} <= grants,
            "Drepturi incomplete pentru contract.")
    address = "v" + secrets.token_hex(8) + "@qa.test"
    with qa.new_account(address, "Test9" + secrets.token_hex(12), "SERVICE_PROVIDER") as (vendor, uid, messages):
        c.step("M089 contract inițial între două conturi sintetice")
        booking, organization, contract = seed(owner, base, vendor, uid, address)
        workspace = base.split("/")[-1]
        path = "/contracts/" + contract
        scope = "?workspaceId=" + workspace

        def get(route):
            return qa.api._request(owner, base + route)

        def audit():
            row, = get("/contracts")["items"]
            detail = get(path)
            reservation = get("/bookings/" + booking)
            version = detail["currentVersion"]
            history, = detail["versions"]
            require(row["id"] == detail["id"] == reservation["contract"]["id"] == contract
                    and detail["bookingId"] == reservation["id"] == booking
                    and detail["workspaceId"] == reservation["workspaceId"] == version["workspaceId"] == workspace
                    and detail["vendorOrganizationId"] == reservation["vendorOrganizationId"] == organization
                    and reservation["vendorSnapshot"]["displayName"] == review.PROVIDER
                    and detail["status"] == "DRAFT" and not detail["acknowledgements"]
                    and not detail["signatureEnvelopeId"] and not detail["electronicallySignedAt"]
                    and not detail["agreedVersionId"] and not detail["acknowledgedAt"]
                    and version["contractId"] == contract and version["summary"] == SUMMARY
                    and version["id"] == history["id"] and version["contentHash"] == history["contentHash"]
                    and re.fullmatch("[a-f0-9]{64}", history["contentHash"])
                    and version["versionNumber"] == history["versionNumber"] == detail["currentVersionNumber"] == 1
                    and version["kind"] == history["kind"] == "INITIAL"
                    and version["createdAt"] == history["createdAt"] and not history["supersededAt"]
                    and not history["acknowledgements"] and not history["baseVersionId"]
                    and int(version["document"]["total"]["amountMinor"]) == int(reservation["totalMinor"]) == 10000
                    and version["document"]["total"]["currency"] == reservation["currency"] == "RON",
                    "Contract diferit de rezervarea sintetică sau stare modificată.")
            return detail

        original = audit()
        version_id = original["currentVersion"]["id"]
        require(not get(path + "/documents")["items"] and get(path + "/signature-envelopes") == [],
                "Document sau cerere de semnare preexistentă.")

        def check_service_date():
            raw = original["currentVersion"]["document"]["dates"]["serviceDate"]
            day = date.fromisoformat(raw[:10])
            months = "ianuarie februarie martie aprilie mai iunie iulie august septembrie octombrie noiembrie decembrie".split()
            visible_label(f"Data serviciului · {day.day} {months[day.month - 1]} {day.year}")

        def cancel(title, positive, detail):
            # Only tap Android's negative action, even when the underlying
            # transition button and the dialog have the same title.
            button, nodes = c.intents.wait_for(c.local, "Button", "Anulează", timeout=16)
            require(button.get("resource-id") == "android:id/button2" and button.get("clickable") == "true"
                    and any(n.get("text") == title for n in nodes)
                    and any(n.get("resource-id") == "android:id/message" and detail in n.get("text", "")
                            for n in nodes)
                    and any(n.get("resource-id") == "android:id/button1" and
                            n.get("text", "").casefold() == positive.casefold() for n in nodes),
                    "Dialog contractual neașteptat.")
            c.rotation.tap(button)
            require(get(path) == original, "Renunțarea a modificat contractul sau istoricul.")

        def history(capture=False):
            c.click("Istoricul contractului")
            nodes = w.wait_page("Istoricul contractului", "Contract · versiunea 1", "Exportă versiunea 1 PDF")
            labels = [n.get("text", "") for n in nodes]
            require(sum("Versiune curentă" in text.splitlines() for text in labels) == 1
                    and not any("Agreată de ambele părți" in text or "Înlocuită · " in text for text in labels),
                    "Versiunea inițială nu este singura versiune curentă neconfirmată.")
            if capture:
                c.capture("M089-history", HEIGHT)
            c.back()
            overview()

        def document():
            row, = get(path + "/documents")["items"]
            key = "/documents/" + str(UUID(row["id"]))
            doc = qa.api._request(owner, key + scope)
            link, = doc["links"]
            file, = doc["versions"]
            permissions = {(p["granteeType"], p["granteeId"], p["permission"]) for p in doc["grants"]}
            require(row["id"] == doc["id"] and doc["workspaceId"] == workspace and doc["status"] == "AVAILABLE"
                    and doc["documentType"] == "CONTRACT" and doc["classification"] == "SHARED_PARTIES"
                    and doc["title"] == "Contract " + SUMMARY and doc["createdById"] == runner.current_fixture[0]
                    and len(doc["grants"]) == 2 and permissions == {("WORKSPACE", workspace, "DOWNLOAD"),
                                                                  ("VENDOR_ORGANIZATION", organization, "DOWNLOAD")}
                    and link["resourceType"] == "CONTRACT_VERSION" and link["resourceId"] == version_id
                    and link["workspaceId"] == workspace and doc["currentVersionId"] == file["id"]
                    and file["contentType"] == "application/pdf" and int(file["sizeBytes"]) > 0
                    and re.fullmatch("[a-f0-9]{64}", file["contentHash"])
                    and file["fileNameSnapshot"] == "contract-" + contract + "-v1.pdf", "PDF sau acces neașteptat.")
            shared = qa.api._request(vendor, key + "?vendorOrganizationId=" + organization)
            require(shared["id"] == row["id"] and shared["currentVersionId"] == file["id"],
                    "Furnizorul sintetic nu are aceeași versiune.")
            # Sharing a PDF does not make the vendor a workspace member.
            with vendor.open(Request(qa.api._BASE + key + scope, headers={"Accept":"application/json"}), timeout=12) as response:
                c.note("vendor-workspace-access", status=response.status)
                require(response.status == 403, "Accesul în contextul greșit nu a fost refuzat explicit.")
            c.note("verified", version=1, grantees=2, signed=False, bytes=int(file["sizeBytes"]))
            return row["id"], file["id"], file["contentHash"]

        if sys.argv[2:] == ["revision"]:
            c.step("M089 clauză nouă pe schiță fără adresă, fără trimitere")
            enter()
            c.click("Editează contractul")
            w.wait_page("Editează contractul", SUMMARY, "Rezumat")
            c.fill("Clauză suplimentară", "ClauzaLocala")
            c.click("Salvează versiunea")
            context = f"{c.TITLE} · {review.PROVIDER} · Versiunea 2"
            cancel("Creezi o versiune nouă?", "Salvează", context)
            require(c.controls("Clauză suplimentară", editor=True).get("text") == "ClauzaLocala",
                    "Clauza nesalvată s-a pierdut.")
            c.click("Salvează versiunea")
            nodes = c.screen("Creezi o versiune nouă?")
            require(any(context in n.get("text", "") for n in nodes), "Alt contract în dialog.")
            c.capture("M089-revision", HEIGHT)
            c.dialog_button("Salvează")
            overview()
            changed = get(path)
            before, after = original["currentVersion"], changed["currentVersion"]
            expected = dict(before["document"], location={}, customClauses=["ClauzaLocala"])
            require(changed["id"] == contract and changed["bookingId"] == booking and
                    changed["status"] == "DRAFT" and changed["version"] == original["version"] + 1 and
                    changed["currentVersionNumber"] == after["versionNumber"] == 2 and
                    after["document"] == expected and after["contentHash"] != before["contentHash"] and
                    all(after[k] == before[k] for k in ("summary","serviceScope","partySnapshots","paymentTerms",
                                                         "contractId","workspaceId","vendorOrganizationId","cancellationTerms")) and
                    len(changed["versions"]) == 2 and
                    {v["id"]: v["contentHash"] for v in changed["versions"]} ==
                    {before["id"]:before["contentHash"], after["id"]:after["contentHash"]},
                    "Clauză, versiune sau conținut anterior incorect.")
            c.step("M089 două versiuni după repornire")
            enter(version=2)
            c.click("Istoricul contractului")
            nodes = w.wait_page("Istoricul contractului", "Contract · versiunea 2", "Contract · versiunea 1")
            require(sum("Versiune curentă" in n.get("text","").splitlines() for n in nodes) == 1,
                    "Versiune curentă ambiguă.")
            c.capture("M089-two-versions", HEIGHT)
            c.back()
            overview()
            c.click("Vezi conținutul integral")
            w.wait_page("Versiunea 2", SUMMARY, "Părțile contractului")
            check_service_date()
            visible_label("ClauzaLocala")
            c.capture("M089-clause", HEIGHT)
            require(get(path) == changed and not changed["acknowledgements"] and
                    get(path + "/signature-envelopes") == [] and not get(path + "/documents")["items"] and
                    not get("/payments")["items"] and qa.inbox(address) == messages,
                    "Stare modificată sau efect comercial neașteptat.")
            w.assert_empty(owner, base)
            w.restore()
            c.click("Schimbă evenimentul")
            w.wait_page("Evenimentele mele", c.TITLE)
            c.click("Deconectare")
            runner.login.welcome()
            runner.login.qa.no_saved_session()
            return

        if sys.argv[2:] == ["pdf"]:
            c.step("M089 verificare separată a PDF-ului și a permisiunilor")
            enter()
            visible_label("Contractul nu are fișiere atașate.")
        else:
            c.step("M089 conținutul versiunii curente și istoricul neconfirmat")
            enter()
            visible_label("Contractul nu are fișiere atașate.")
            c.click("Vezi conținutul integral")
            terms = w.wait_page("Versiunea 1", SUMMARY, "Părțile contractului")
            parties = original["currentVersion"]["partySnapshots"]
            require(any(parties["wedding"]["title"] in n.get("text", "") and
                        parties["vendor"]["displayName"] in n.get("text", "") for n in terms),
                    "Părțile versiunii nu corespund contractului citit.")
            c.capture("M089-version", HEIGHT)
            check_service_date()
            visible_label("Condiții de plată")
            visible_label("Condiții de anulare")
            visible_label(original["currentVersion"]["cancellationTerms"])
            c.back()
            overview()
            history(capture=True)
            c.click("Semnături electronice")
            w.wait_page("Semnături electronice", "Nu există cereri de semnare electronică.", "Reîncarcă")
            c.back()
            overview()
            c.step("M089 renunțare la o versiune nouă înainte de salvare")
            c.click("Editează contractul")
            w.wait_page("Editează contractul", "Rezumat", SUMMARY, "Condiții de anulare")
            c.fill("Clauză suplimentară", "ClauzaLocala")
            c.click("Salvează versiunea")
            cancel("Creezi o versiune nouă?", "Salvează", "Contractul revine la starea de schiță.")
            require(c.controls("Clauză suplimentară", editor=True).get("text") == "ClauzaLocala",
                    "Anularea a șters editarea locală.")
            c.back()
            overview()
            c.step("M089 anularea schimbărilor de stare fără trimitere")
            c.fill("Motiv pentru modificări sau anulare", "MotivLocal")
            for action in ("Trimite la verificare", "Pregătește pentru confirmare", "Anulează contractul"):
                effect = ("Contractul va fi anulat. Rezervarea se gestionează separat."
                          if action == "Anulează contractul" else "Schimbarea stării va fi vizibilă și furnizorului.")
                c.click(action)
                reason = "\nMotivLocal" if action == "Anulează contractul" else ""
                cancel(action, "Confirmă", f"Versiunea 1 · {c.TITLE}\n{effect}\n{review.PROVIDER}{reason}")
            require(get(path + "/signature-envelopes") == [] and qa.inbox(address) == messages,
                    "A apărut o cerere de semnare sau o notificare după renunțare.")
        c.step("M089 anulare înaintea generării PDF")
        c.click(PDF)
        cancel("Pregătești PDF-ul versiunii 1?", "Continuă", "Acest pas nu semnează contractul.")
        require(not get(path + "/documents")["items"] and audit() == original, "PDF generat înaintea acordului.")
        with storage.local_storage():
            c.step("M089 generare locală, versiune și acces la PDF")
            c.click(PDF)
            c.dialog_button("Continuă")
            w.wait_page("Document contractual", "Contract " + SUMMARY, "Versiunea 1 a contractului", "Disponibil")
            saved = document()
            c.click(PREVIEW)
            deadline = c.monotonic() + 30
            while c.monotonic() < deadline:
                nodes = c.rotation.snapshot()
                require(not any(n.get("text") == "Am înțeles" for n in nodes), "Previzualizare eșuată.")
                if any(n.get("content-desc") == "Previzualizarea documentului"
                       and n.get("class") == "android.widget.ImageView" for n in nodes):
                    break
                c.sleep(.35)
            else:
                raise c.rotation.Failure("Prima pagină a PDF-ului nu a apărut.")
            c.capture("M089-preview", HEIGHT)
            c.back()
            overview(pdf=True)
            c.controls(OPEN)
            c.capture("M089", HEIGHT)

        c.step("M089 recitire după repornire și verificare a versiunii")
        enter(pdf=True)
        history()
        c.click(OPEN)
        w.wait_page("Document contractual", "Contract " + SUMMARY, "Versiunea 1 a contractului", PREVIEW)
        require(saved == document() and original == audit() and get(path + "/signature-envelopes") == []
                and not get("/payments")["items"]
                and not qa.api._request(vendor, "/vendor-organizations/" + organization + "/profile")
                and qa.inbox(address) == messages, "Versiune schimbată sau efecte neașteptate.")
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
        print("PASS contract privat, clauză și două versiuni după repornire." if sys.argv[2:] == ["revision"]
              else "PASS contract privat, PDF, acces, previzualizare și repornire fără semnare.")
    except (Exception, SystemExit) as exc:
        frames = [f.lineno for f in traceback.extract_tb(exc.__traceback__)]
        c.note("failure", error=type(exc).__name__, lines=frames)
        print("FAIL contract", c.stage, type(exc).__name__, frames)
        sys.exit(1)
    finally:
        (c.target / "audit.json").write_text(json.dumps(c.diagnostics, ensure_ascii=False, indent=2))
