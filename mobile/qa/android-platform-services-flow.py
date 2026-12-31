#!/usr/bin/env python3
"""M262/M264 and a separate empty M263 cluster. Only android-isolated-db.sh may start these."""
from importlib.util import module_from_spec, spec_from_file_location
import json
from pathlib import Path
import signal
import sys
import traceback
from urllib.request import Request
from uuid import UUID, uuid4

sys.dont_write_bytecode = True
spec = spec_from_file_location("admin", Path(__file__).with_name("android-platform-flow.py"))
admin = module_from_spec(spec)
spec.loader.exec_module(admin)

SERVICES = "--platform-services-readonly"
QUEUE = "--platform-moderation-empty"
VENDORS, QUEUE_TITLE, CATALOG = "Organizații", "Moderare", "Catalog"
NAME, PRODUCT = "Atelier Local", "Sarbato Furnizori"
VENDOR_PATH = "/vendor-organizations"
GRANTS = {SERVICES: {"platform.vendor.read", "platform.subscription.read"}, QUEUE: {"platform.review_moderate"}}


def setup_vendor(owner):
    # Ordinary account setup only, before Android sign-in. No marketplace profile.
    qa = admin.qa
    admin.require(not qa.api._request(owner, VENDOR_PATH)["items"], "Organizație preexistentă.")
    body = dict(legalName=NAME, displayName=NAME, country="România", contactEmail=admin.local.EMAIL)
    request = Request(qa.api._BASE + VENDOR_PATH, method="POST", data=json.dumps(body).encode(),
                      headers={"Content-Type": "application/json", "Idempotency-Key": str(uuid4()),
                               "X-CSRF-Token": qa.workspace.csrf(owner)})
    with owner.open(request, timeout=16) as response:
        admin.require(response.status == 201, "Creare neconfirmată.")
        org = json.load(response)["data"]
    admin.require(org["role"] == "vendor_owner" and org["status"] == "ACTIVE"
                  and org["displayName"] == NAME, "Organizație diferită.")
    return str(UUID(org["id"]))


def verify(owner, user, org=None):
    def get(path):
        return admin.qa.api._request(owner, path)

    me = get("/me")
    admin.require(me["user"]["id"] == user and me["user"]["email"] == admin.local.EMAIL
                  and me["contexts"] == dict(workspaces=True, vendorOrganizations=bool(org), platform=True)
                  and set(me["globalCapabilities"]) == admin.READ, "Alt profil de acces.")
    if org is None:
        admin.require(admin.READ == GRANTS[QUEUE] and get("/platform/review-moderation")["items"] == [],
                      "Coada de test nu este goală.")
        return
    row, = get("/platform" + VENDOR_PATH)["items"]
    detail = get("/platform" + VENDOR_PATH + "/" + org)
    for record in (row, detail):
        admin.require(record["id"] == org and record["displayName"] == NAME == record["legalName"]
                      and record["country"] == "România" and record["status"] == "ACTIVE"
                      and record["version"] == row["version"], "Date diferite în organizație.")
    admin.require(row["publicationStatus"] is None and row["visibleActiveBookings"] == 0
                  and not get(VENDOR_PATH + "/" + org + "/profile"), "Profil sau rezervare neașteptată.")
    history = get("/platform/operation-history/vendors")
    admin.require(history["userId"] == user and history["environment"] == "test" and history["canAudit"] is False
                  and history["permissions"] == [] and history["items"] == [], "Istoric neașteptat.")
    product, = get("/platform/subscription-products")["items"]
    price, = get("/platform/subscription-prices")["items"]
    plans = get("/vendor-subscription-plans")["items"]
    admin.require(product["name"] == PRODUCT and product["version"] == 2 and product["status"] == "ACTIVE"
                  and price["productId"] == product["id"] and price["active"] is True
                  and price["currency"] == "RON" and int(price["amountMinor"]) == 9900
                  and price["billingInterval"] == "MONTH" and price["billingIntervalCount"] == 1
                  and price["trialDays"] == 14, "Alt produs sau tarif.")
    admin.require([plan["key"] for plan in plans] == ["FREE", "STARTER", "PRO", "BUSINESS"]
                  and all(plan["productId"] == product["id"] and plan["status"] == "ACTIVE" for plan in plans)
                  and plans[2]["name"] == "Pro" and plans[2]["entitlements"]["MAX_ACTIVE_SERVICES"] == 20
                  and plans[2]["entitlements"]["ADVANCED_ANALYTICS"] is True, "Planuri diferite.")
    return row, detail, product, price, plans


def dashboard(*allowed):
    nodes = admin.page("Administrare", "Acces intern", *allowed, admin.REFRESH)
    blocked = {VENDORS, QUEUE_TITLE, CATALOG, admin.USERS, admin.SPACES, "Integrări și servicii",
               "Suport", "Incidente", "Alerte", admin.ENV}.difference(allowed)
    admin.require(not any(n.get("text") in blocked for n in nodes), "Secțiuni neașteptate.")


def enter():
    admin.c.sign_in("Unde vrei să intri?")
    admin.c.click(admin.ENTRY)


def leave():
    admin.stage = "logout"
    admin.c.back()
    admin.logout()


def moderation(owner, user, workspace):
    # Nest uses the same capability for listing and transitions. There are
    # no cases or vendors in this cluster, and no detail or transition calls.
    admin.stage = "M263"
    verify(owner, user)
    enter()
    dashboard(QUEUE_TITLE)
    admin.c.click(QUEUE_TITLE)

    def empty(toggle):
        nodes = admin.page(QUEUE_TITLE, admin.NONE, toggle, admin.REFRESH)
        admin.require(not any(n.get("text", "").startswith(("Sesizare ·", "Rezultate ·"))
                              or n.get("text") == admin.SEARCH for n in nodes), "Listă neașteptată.")

    empty("Doar deschise")
    admin.c.click("Doar deschise")
    empty("Toate")
    admin.c.click(admin.REFRESH)
    empty("Toate")
    admin.c.click("Toate")
    empty("Doar deschise")
    admin.c.back()
    dashboard(QUEUE_TITLE)
    verify(owner, user)
    admin.completed.append("M263")
    leave()


def vendor():
    admin.search(VENDORS, NAME, "atelier")

    def detail():
        nodes = admin.page(VENDORS, NAME, "Denumire legală · " + NAME, "Țară · România")
        admin.c.inspect_controls(("Profil · Fără profil", "Rezervări active vizibile · 0", "Vezi istoricul"), nodes)

    detail()
    admin.history(VENDORS, "Vezi istoricul")
    detail()
    admin.c.back()
    admin.listing(VENDORS, NAME, "atelier")
    admin.c.click(admin.CLEAR)
    admin.listing(VENDORS, NAME)
    admin.c.back()
    dashboard(VENDORS, CATALOG)


def catalog():
    c = admin.c
    c.click(CATALOG)
    admin.page(CATALOG, PRODUCT, "Activ", admin.SEARCH, "Rezultate · 1")
    c.fill(admin.SEARCH, "LipsaQA")
    c.click("Caută")
    admin.page(CATALOG, admin.NONE, admin.CLEAR)
    c.click(admin.CLEAR)
    admin.page(CATALOG, PRODUCT, "Rezultate · 1")
    c.fill(admin.SEARCH, "furnizori")
    c.click("Caută")
    admin.page(CATALOG, PRODUCT, "Rezultate · 1", admin.CLEAR)
    c.click(PRODUCT)
    admin.page(CATALOG, PRODUCT, "Versiune · 2")
    c.click("Vezi tarifele")
    admin.page("Tarife", PRODUCT, "99 RON", "1 lună · Activ", "Perioadă de probă · 14 zile", "Tarif de test")
    c.back()
    admin.page(CATALOG, PRODUCT, "Versiune · 2")
    c.click("Planuri active")
    admin.page("Planuri active", PRODUCT, "Gratuit", "Starter", "Pro", "Business")
    c.click("Pro")
    nodes = admin.page("Inclus în pachet", "Pro", "Servicii active · 20", "Statistici avansate · Da")
    admin.require(not any("99 RON" in n.get("text", "") for n in nodes), "Tarif atribuit planului.")
    c.back()
    admin.page("Planuri active", PRODUCT, "Pro")
    c.back()
    admin.page(CATALOG, PRODUCT, "Versiune · 2")
    c.back()
    nodes = admin.page(CATALOG, PRODUCT, admin.CLEAR, "Rezultate · 1")
    field, = admin.rotation.fields(nodes)
    admin.require(field.get("text") == "furnizori", "Filtru pierdut.")
    c.click(admin.REFRESH)
    admin.page(CATALOG, PRODUCT, admin.CLEAR, "Rezultate · 1")
    c.back()
    dashboard(VENDORS, CATALOG)


def services(owner, user, workspace):
    admin.stage = "M262"
    org = setup_vendor(owner)
    before = verify(owner, user, org)
    enter()
    dashboard(VENDORS, CATALOG)
    vendor()
    admin.completed.append("M262")
    admin.stage = "M264"
    catalog()
    admin.require(verify(owner, user, org) == before, "Date schimbate după consultare.")
    admin.completed.append("M264")
    leave()


if __name__ == "__main__":
    if len(sys.argv) != 3 or sys.argv[1] not in GRANTS:
        sys.exit(2)
    mode = sys.argv.pop(1)
    # Private module instance. The original M259–261 entry point is unchanged.
    admin.READ = GRANTS[mode]
    admin.HEIGHT = 1054
    admin.exercise = services if mode == SERVICES else moderation
    signal.signal(signal.SIGTERM, lambda *_: sys.exit(143))
    target = Path(sys.argv[1])
    target.mkdir(mode=0o700, parents=True, exist_ok=False)
    report = dict(visual="UNVERIFIED_FLAG_SECURE", captures=0, completed=admin.completed,
                  scope="empty-queue-only" if mode == QUEUE else "read-only")
    try:
        admin.run()
        report.update(functional="PASS", adminActions=0)
        print("PASS", mode, "funcțional, fără capturi sau verdict vizual.")
    except (Exception, SystemExit) as exc:
        frames = [f.lineno for f in traceback.extract_tb(exc.__traceback__) if f.filename == __file__]
        report.update(functional="FAIL", stage=admin.stage, error=type(exc).__name__, lines=frames)
        print("FAIL administrare", admin.stage, type(exc).__name__, frames)
        sys.exit(1)
    finally:
        (target / "audit.json").write_text(json.dumps(report, indent=2))
