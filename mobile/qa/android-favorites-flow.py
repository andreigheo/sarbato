#!/usr/bin/env python3
"""M080–081, M208. Disposable catalog. Exercise the RFQ form without saving or sending."""
from importlib.util import module_from_spec, spec_from_file_location
from pathlib import Path
from urllib.request import Request
from uuid import UUID, uuid4
import json
import os
import re
import signal
import subprocess
import sys
import traceback

sys.dont_write_bytecode = True
spec = spec_from_file_location("vendors", Path(__file__).with_name("android-vendors-flow.py"))
vendors = module_from_spec(spec)
spec.loader.exec_module(vendors)
runner, c, w, qa, require = vendors.runner, vendors.c, vendors.w, vendors.qa, vendors.require
rotation, local = vendors.rotation, vendors.local
TOKEN = "QA" + uuid4().hex[:12]
FIRST, SECOND = "Aria" + TOKEN, "Ritm" + TOKEN
SERVICE, PACKAGE = "Sonorizare", "Pachet complet"
REGION = "Muzică · Brașov"
LIST = "SunetQA"
HEIGHT = 1057 if sys.argv[2:] == ["profile"] else 1055

# Only the explicitly identified integration DB may host these catalog fixtures.
# No public URL, published picture, real supplier data or publication workflow.
# Each profile has a preassigned random ID so cleanup also works after a timeout.
PROFILE = r"""
const fs = require("node:fs");
const env = require("../../mobile/qa/android-isolated-config.cjs")();
const [mode,userId,workspaceId,title,vendorOrganizationId,id,headline] =
    JSON.parse(fs.readFileSync(0,"utf8"));
if (env.NODE_ENV !== "test" || env.DATABASE_PURPOSE !== "integration" ||
    !/^Forum[0-9a-f]{8}$/.test(title) || !/^(Aria|Ritm)QA[0-9a-f]{12}$/.test(headline) ||
    !["seed","finish"].includes(mode)) process.exit(2);
const {DatabaseService} = require("./dist/common/database.service.js");
const db = new DatabaseService(env);
async function fixture() {
    await db.onModuleInit();
    try {
        await require("../../mobile/qa/android-isolated-config.cjs").verify(db);
        if (mode === "seed") await db.withContext({userId,workspaceId}, async tx => {
            await tx.workspace.findFirstOrThrow({where:{id:workspaceId,title,createdById:userId,
                status:"ACTIVE",deletedAt:null,createdAt:{gte:new Date(Date.now()-300000)}}});
        });
        await db.withContext({userId,vendorOrganizationId}, async tx => {
            const org = await tx.vendorOrganization.findFirstOrThrow({where:{id:vendorOrganizationId,
                displayName:headline,createdById:userId,status:"ACTIVE",deletedAt:null}});
            const exact = {id,vendorOrganizationId,slug:headline.toLowerCase(),headline,updatedById:userId};
            const scope = {vendorOrganizationId,createdById:userId};
            if (mode === "finish") {
                if (headline.startsWith("Aria")) {
                    await tx.vendorPackage.deleteMany({where:{...scope,serviceId:id,name:"Pachet complet"}});
                    await tx.vendorService.deleteMany({where:{...scope,id,name:"Sonorizare"}});
                    await tx.vendorServiceRegion.deleteMany({where:{vendorOrganizationId,id,city:"Brașov"}});
                }
                await tx.vendorProfile.deleteMany({where:exact});
                if (await tx.vendorProfile.count({where:{vendorOrganizationId}})) throw Error();
                return;
            }
            if (org.createdAt.getTime() < Date.now()-300000 ||
                await tx.vendorProfile.count({where:{vendorOrganizationId}})) throw Error();
            await tx.vendorProfile.create({data:{...exact,shortDescription:"Proba privata QA",
                description:"Profil sintetic temporar pentru verificarea listelor.",categories:["MUSIC"],
                languages:["ro"],currency:"RON",pricingVisibility:"STARTING_FROM",
                startingPriceMinor:headline.startsWith("Aria") ? 10000n : 25000n,
                publicationStatus:"PUBLISHED",publishedAt:new Date()}});
            if (headline.startsWith("Aria")) {
                await tx.vendorServiceRegion.create({data:{vendorOrganizationId,id,city:"Brașov",country:"România",radiusKm:20}});
                await tx.vendorService.create({data:{...scope,id,category:"MUSIC",name:"Sonorizare",
                    description:"Serviciu pentru conferință",pricingModel:"FIXED",currency:"RON",startingPriceMinor:10000n}});
                await tx.vendorPackage.create({data:{...scope,serviceId:id,name:"Pachet complet",position:0,
                    description:"Scenă și sunet",includedItems:["Microfon"],excludedItems:["Transport"],
                    durationMinutes:120,guestLimit:50,currency:"RON",basePriceMinor:400000n}});
            }
        });
    } finally { await db.onModuleDestroy(); }
}
fixture().then(()=>process.stdout.write("ok")).catch(()=>process.exit(2));
"""


def post(owner, path, payload):
    req = Request(qa.api._BASE + path, method="POST", data=json.dumps(payload).encode(),
                  headers={"Content-Type": "application/json", "Idempotency-Key": str(uuid4()),
                           "X-CSRF-Token": qa.workspace.csrf(owner)})
    with owner.open(req, timeout=16) as response:
        require(response.status == 201, "Crearea datelor locale a eșuat.")
        return json.load(response)["data"]


def profile(mode, record):
    process = subprocess.run(["node", "-e", PROFILE], cwd=Path(__file__).resolve().parents[2] / "apps/api",
                             env={key: os.environ[key] for key in ("PATH", "SARBATO_QA_DATABASE_URL",
                                                                   "SARBATO_QA_DATABASE_INSTANCE")}, timeout=18,
                             input=json.dumps([mode] + record).encode(), stdout=subprocess.PIPE,
                             stderr=subprocess.DEVNULL)
    require(process.returncode == 0 and process.stdout == b"ok", "Profilul sintetic nu a fost verificat.")


def seed(owner, base):
    user, handle, stack = runner.current_fixture
    require(handle is owner and re.fullmatch("Forum[0-9a-f]{8}", c.TITLE)
            and not qa.api._request(owner, "/vendor-organizations")["items"], "Cont QA neașteptat.")
    ids = {}
    for name in (FIRST, SECOND):
        org = post(owner, "/vendor-organizations", dict(legalName=name, displayName=name, country="România",
                                                       contactEmail=local.EMAIL))
        org_id = str(UUID(org["id"]))
        require(org["role"] == "vendor_owner" and org["status"] == "ACTIVE" and org["displayName"] == name
                and not qa.api._request(owner, "/vendor-organizations/" + org_id + "/profile"), "Organizație greșită.")
        ids[name] = org_id
        record = [str(UUID(user)), str(UUID(base.split("/")[-1])), c.TITLE, org_id, str(uuid4()), name]
        journal = c.target.parent / ("fixture-" + name + ".json")
        with journal.open("x", encoding="utf-8") as file:
            json.dump(record, file)

        def finish(record=record, journal=journal):
            profile("finish", record)
            journal.unlink()
            c.note("fixture-removed")

        stack.callback(finish)
        profile("seed", record)
    catalog = qa.api._request(owner, "/marketplace/vendors?search=" + TOKEN)
    require(len(catalog["items"]) == 2 and not catalog.get("nextCursor")
            and {r["headline"]: r["vendorOrganizationId"] for r in catalog["items"]} == ids,
            "Rezultatele nu sunt limitate la cele două profiluri sintetice.")
    return ids


def restore_catalog():
    runner.login.stop_localqa()
    c.launch()
    rotation.tap(runner.login.welcome())
    c.screen("Unde vrei să intri?")
    c.click("Evenimentele mele")
    w.wait_page("Evenimentele mele", c.TITLE)
    c.click(c.TITLE)
    w.home()
    return vendors.catalog()


def bookmark(name, saved):
    c.controls(name)
    label = ("Elimină din favorite" if saved else "Adaugă la favorite") + " · " + name
    for _ in range(5):
        nodes = rotation.snapshot()
        icon = next((n for n in nodes if n.get("content-desc") == label), None)
        if icon is not None:
            _, top, _, bottom = map(int, re.findall(r"-?\d+", icon.get("bounds")))
            if bottom - top >= 30 and 45 <= (top + bottom) // 2 <= HEIGHT - 50:
                vendors.icon(nodes, label)
                return
        local.shell("input", "swipe", "482", "450", "482", "660", "450")
    raise rotation.Failure("Marcajul profilului sintetic nu este vizibil.")


def check_profile(owner, ids, audit):
    """Open the only remaining comparison column. No contact or RFQ write."""
    c.step("M208 · profil publicat, pachet și portofoliu gol")
    org = ids[FIRST]
    route = "/marketplace/vendors/" + FIRST.lower()
    initial = qa.api._request(owner, route)
    service, = initial["services"]
    package, = initial["packages"]
    region, = initial["serviceRegions"]
    require(initial["vendorOrganizationId"] == org and initial["headline"] == FIRST
            and initial["publicationStatus"] == "PUBLISHED" and initial["categories"] == ["MUSIC"]
            and region["city"] == "Brașov" and initial["pricingVisibility"] == "STARTING_FROM"
            and all(item["vendorOrganizationId"] == org for item in (service, package, region))
            and service["name"] == SERVICE and package["name"] == PACKAGE
            and package["serviceId"] == service["id"] and package["basePriceMinor"] == 400000
            and package["currency"] == "RON", "Profil sau pachet neașteptat.")
    # This database has no media worker. Do not mark a synthetic source as scanned
    # or simulate a derivative. Only the real empty-portfolio branch is covered.
    require(not initial.get("logoUrl") and not initial.get("coverImageUrl") and initial["portfolio"] == []
            and qa.api._request(owner, "/vendor-organizations/" + org + "/portfolio-assets")["items"] == [],
            "Portofoliul organizației de test nu este gol.")
    require(qa.api._request(owner, route + "/reviews?limit=50&sort=newest")["items"] == [],
            "Recenzii străine în profilul izolat.")
    c.click("Vezi profilul ales")

    def opened():
        nodes = w.wait_page("Furnizor", FIRST, REGION, "Cere ofertă")
        require(not any(n.get("text") in ("Portofoliu", SECOND)
                        or n.get("content-desc", "").startswith("Fotografia ") for n in nodes),
                "Imagini ori date din alt profil.")
        require(any(n.get("content-desc") == "Elimină din favorite · " + FIRST for n in nodes),
                "Profilul nu corespunde favoritelor.")
        return nodes

    nodes = opened()
    c.capture("M208", HEIGHT)
    line, = [n.get("content-desc", "") for n in nodes
             if n.get("content-desc", "").startswith(PACKAGE + " · ")]
    price = line.removeprefix(PACKAGE + " · ")
    require(price in ("4.000 lei", "4000 lei"), "Altă monedă sau alt preț pentru pachet.")
    vendors.icon(nodes, line)
    nodes = w.wait_page("Pachet", FIRST, PACKAGE, price, "Cere ofertă pentru " + SERVICE)
    details = "\n".join(n.get("text", "") for n in nodes)
    require(all(line in details for line in ("Scenă și sunet", "cel mult 50", "120 min",
                                              "Inclus · Microfon", "Neinclus · Transport")),
            "Prețul sau conținutul pachetului este incomplet.")
    c.capture("M208-package", HEIGHT)
    c.step("M208 · serviciu preselectat, completare și abandon local")
    c.click("Cere ofertă pentru " + SERVICE)
    w.wait_page("Cerere de ofertă", "Schiță · " + c.TITLE, FIRST, "Titlu", "Ce ai nevoie")
    require(c.controls("Titlu", editor=True).get("text") == SERVICE, "Serviciu pierdut la ofertare.")
    c.fill("Ce ai nevoie", "ConferintaQA")
    c.capture("M208-service-rfq", HEIGHT)
    require(c.controls("Păstrează cerința · " + SERVICE).get("checked") == "true",
            "Cerința serviciului lipsește din formular.")
    c.back()
    nodes = opened()
    audit((FIRST, SECOND), (FIRST, SECOND))
    vendors.icon(nodes, "Recenzii")
    w.wait_page("Recenzii", "Nu există încă recenzii publicate.")
    c.capture("M208-reviews", HEIGHT)
    c.back()
    opened()
    c.click("Cere ofertă")
    w.wait_page("Cerere de ofertă", "Schiță · " + c.TITLE, FIRST, "Titlu", "Ce ai nevoie")
    for label in ("Titlu", "Ce ai nevoie"):
        field = c.controls(label, editor=True)
        require(not field.get("text") or field.get("text") == field.get("hint"),
                "O ofertare nouă conține datele formularului abandonat.")
    c.back()
    opened()
    c.back()
    w.wait_page("Compară furnizori", FIRST, "De la 100,00 RON")
    require(qa.api._request(owner, route) == initial, "Profilul furnizorului s-a schimbat după abandon.")
    audit((FIRST, SECOND), (FIRST, SECOND))
    c.note("verified", empty_portfolio=True, portfolio_images_tested=False, saved_rfqs=0)


def exercise(owner):
    c.sign_in()
    base, _ = w.prepare(owner)
    required = {"marketplace.read", "marketplace.favorite", "marketplace.shortlist",
                "rfq.read", "offer.read", "booking.read"}
    free = qa.api._request(owner, base + "/bootstrap")
    require(free["subscription"]["plan"] == "FREE" and required <= set(free["membership"]["capabilities"])
            and "rfq.write" not in free["membership"]["capabilities"], "Drepturi FREE neașteptate.")
    # The profile, favorites and comparison are readable on FREE. Only opening
    # the unsaved RFQ form additionally requires VENDOR_COORDINATION.
    grants = runner.test_plan(owner, base, "PLUS")
    require((required | {"rfq.write"}) <= grants, "Acces comercial incomplet.")
    vendors.audit(owner, base)
    c.step("M080 · catalog privat cu două profiluri sintetice")
    ids = seed(owner, base)
    created = post(owner, base + "/vendor-shortlists", {"name": LIST, "category": "MUSIC"})
    list_id = str(UUID(created["id"]))

    def audit(saved, members):
        favorites = qa.api._request(owner, base + "/vendor-favorites")["items"]
        require(len(favorites) == len(saved) and {r["headline"]: r["vendorOrganizationId"] for r in favorites}
                == {name: ids[name] for name in saved}, "Favorite incorecte.")
        row, = qa.api._request(owner, base + "/vendor-shortlists")["items"]
        require(row["workspaceId"] == base.split("/")[-1] and row["id"] == list_id and row["name"] == LIST
                and row["category"] == "MUSIC" and row["version"] == created["version"]
                and [item["vendorOrganizationId"] for item in row["vendors"]] == [ids[name] for name in members]
                and all(item["shortlistId"] == list_id and item["workspaceId"] == row["workspaceId"]
                        for item in row["vendors"]), "Lista nu corespunde selecției.")
        for path in ("/rfqs", "/offers", "/bookings"):
            require(not qa.api._request(owner, base + path)["items"], "Scriere comercială neașteptată.")
        c.note("verified", favorites=len(saved), members=len(members))

    search, = rotation.fields(restore_catalog())
    local.type_at(*c.intents.center(search), TOKEN)
    vendors.icon(w.wait_page("Furnizori", TOKEN), "Caută")
    w.wait_page("Furnizori", TOKEN, prefix=(FIRST, SECOND))
    for index, name in enumerate((FIRST, SECOND)):
        bookmark(name, False)
        c.controls(name)
        audit((FIRST, SECOND)[:index+1], ())
    c.click("Favorite")
    w.wait_page("Favorite", FIRST, SECOND, "Listele mele")
    c.capture("M080", HEIGHT)
    c.click(LIST)
    w.wait_page("Lista mea", LIST, "Adaugă din favorite")
    c.step("M081 · adăugare din favorite și anulare fără scriere")
    for index, name in enumerate((FIRST, SECOND)):
        c.click("Adaugă din favorite")
        w.wait_page("Adaugă din favorite", LIST, name)
        c.click(name)
        if not index:
            c.dialog_button("Anulează")
            audit((FIRST, SECOND), ())
            c.click(name)
        c.dialog_button("Adaugă")
        w.wait_page("Lista mea", LIST, name)
        audit((FIRST, SECOND), (FIRST, SECOND)[:index+1])
    c.controls("Selectați · 2 din 2")
    c.capture("M081", HEIGHT)
    c.step("M081 · comparația nu elimină furnizori din listă")
    c.click("Compară selecția")
    nodes = w.wait_page("Compară furnizori", FIRST, SECOND, "De la 100,00 RON", "De la 250,00 RON")
    c.capture("M081-comparison", HEIGHT)
    vendors.icon(nodes, "Elimină din selecție · " + SECOND)
    nodes = w.wait_page("Compară furnizori", FIRST, "De la 100,00 RON")
    require(not any(n.get("text") == SECOND for n in nodes), "Furnizor rămas în comparație.")
    c.capture("M081-selected", HEIGHT)
    check_profile(owner, ids, audit)
    c.back()
    w.wait_page("Lista mea", LIST, FIRST)
    c.controls("Selectați · 1 din 2")
    selectors = [n for n in rotation.snapshot() if n.get("class") == "android.widget.CheckBox"]
    require(len(selectors) == 2 and
            {n.get("content-desc"): n.get("checked") for n in selectors} ==
            {"Selectează " + FIRST: "true", "Selectează " + SECOND: "false"},
            "Selecția s-a resetat sau etichetele de accesibilitate sunt ambigue.")
    c.back()
    w.wait_page("Favorite", FIRST, SECOND)
    c.click(LIST)
    w.wait_page("Lista mea", LIST, FIRST)
    c.controls("Selectați · 1 din 2")
    audit((FIRST, SECOND), (FIRST, SECOND))

    c.step("M080–081 · persistență și eliminări independente")
    restore_catalog()
    c.click("Favorite")
    w.wait_page("Favorite", FIRST, SECOND)
    audit((FIRST, SECOND), (FIRST, SECOND))
    bookmark(SECOND, True)
    w.wait_page("Favorite", FIRST, "2 furnizori")
    audit((FIRST,), (FIRST, SECOND))
    c.click(LIST)
    w.wait_page("Lista mea", LIST, SECOND)
    c.click("Editează lista")
    w.wait_page("Editează lista", "Numele listei", LIST)
    c.click("Elimină din listă · " + FIRST)
    c.dialog_button("Anulează")
    audit((FIRST,), (FIRST, SECOND))
    c.click("Elimină din listă · " + FIRST)
    c.dialog_button("Elimină")
    w.wait_page("Lista mea", LIST, SECOND)
    audit((FIRST,), (SECOND,))
    restore_catalog()
    c.click("Favorite")
    w.wait_page("Favorite", FIRST, "1 furnizor")
    c.capture("M080-restored", HEIGHT)
    audit((FIRST,), (SECOND,))
    w.assert_empty(owner, base)
    c.back()
    w.wait_page("Furnizori", "Caută furnizori")
    c.back()
    w.more()
    c.click("Schimbă evenimentul")
    c.screen("Unde vrei să intri?")
    c.click("Deconectare")
    runner.login.welcome()
    runner.login.qa.no_saved_session()


if __name__ == "__main__":
    c.target = Path(sys.argv[1])
    c.target.mkdir(parents=True, exist_ok=False)
    signal.signal(signal.SIGTERM, lambda *_: sys.exit(143))
    try:
        require(all(os.environ.get(key) for key in ("SARBATO_QA_DATABASE_URL", "SARBATO_QA_DATABASE_INSTANCE")),
                "Lipsește configurația bazei izolate.")
        runner.run(exercise, HEIGHT)
        print("PASS favorite, comparație, listă, profil fără fotografii și abandon ofertare.")
    except (Exception, SystemExit) as exc:
        frames = [f.lineno for f in traceback.extract_tb(exc.__traceback__)]
        c.note("failure", error=type(exc).__name__, lines=frames)
        print("FAIL favorite", c.stage, type(exc).__name__, frames)
        sys.exit(1)
    finally:
        (c.target / "audit.json").write_text(json.dumps(c.diagnostics, ensure_ascii=False, indent=2))
