#!/usr/bin/env python3
"""M247–M249 on the private localQa runner. Vendor writes use only Android controls."""
from importlib.util import module_from_spec, spec_from_file_location
from pathlib import Path
from uuid import UUID
import json
import signal
import sys
import traceback

sys.dont_write_bytecode = True
spec = spec_from_file_location("private_vendor", Path(__file__).with_name("android-vendor-profile-flow.py"))
vendor = module_from_spec(spec)
spec.loader.exec_module(vendor)
runner, c, w, qa, require = vendor.runner, vendor.c, vendor.w, vendor.qa, vendor.require
BASE, NAME = vendor.BASE, vendor.NAME
SLUG = NAME.lower()
SUMMARY, DESCRIPTION = "SpatiiForum", "OrganizareConferinte"
SERVICE, PACKAGE = "SalaForum", "PachetConferinta"
INCLUDED, EXCLUDED = "Proiector", "Catering"
ACTIVE = "Servicii active · 1 din 1"


def exercise(owner):
    c.sign_in()
    workspace, _ = w.prepare(owner)
    require(not qa.api._request(owner, BASE)["items"], "Contul are deja o organizație.")
    c.step("M247 · organizație separată de conferința organizatorului")
    c.click("Spațiile mele")
    c.click("Adaugă un profil profesional")
    w.wait_page("Profil profesional", "Email de contact")
    c.fill("Nume legal", NAME + "SRL")
    c.fill("Nume public", NAME)
    c.click("Creează profilul")
    w.wait_page("Profil public", "Completează profilul")
    org, = qa.api._request(owner, BASE)["items"]
    org_id = str(UUID(org["id"]))
    path = BASE + "/" + org_id
    require(org["displayName"] == NAME and org["status"] == "ACTIVE" and org["role"] == "vendor_owner"
            and {"vendor.profile.read", "vendor.profile.write", "vendor.services.read", "vendor.services.write"}
            <= set(org["capabilities"]), "Organizație sau permisiuni incorecte.")

    def get(suffix):
        return qa.api._request(owner, path + suffix)

    def services():
        return get("/services")["items"]

    def profile():
        row = get("/profile")
        require(row["vendorOrganizationId"] == org_id and row["headline"] == NAME and row["slug"] == SLUG
                and row["shortDescription"] == SUMMARY and row["description"] == DESCRIPTION
                and row["categories"] == ["VENUE"] and row["languages"] == ["ro"] and row["currency"] == "RON"
                and row["pricingVisibility"] == "REQUEST_QUOTE" and row["publicationStatus"] == "DRAFT"
                and row["publishedAt"] is None and not row["publicEmail"] and not row["publicPhone"],
                "Profil greșit, publicat sau cu date de contact.")
        return row

    require(not get("/profile") and not services(), "Catalog preexistent.")
    c.step("M248 · salvare privată a profilului")
    c.click("Completează profilul")
    w.wait_page("Editează profilul", "Titlu")
    require(c.controls("Titlu", editor=True).get("text") == NAME, "Titlu necorespunzător.")
    c.fill("Adresă în catalog", SLUG)
    c.fill("Pe scurt", SUMMARY)
    c.fill("Descriere", DESCRIPTION)
    c.click("Locație")
    require(c.controls("Locație").get("checked") == "true", "Categoria nu a fost selectată.")
    c.click("Salvează profilul")
    w.wait_page("Profil public", NAME, "Nepublicat")
    c.capture("M248", 1056)
    saved_profile = profile()
    UUID(saved_profile["id"])

    c.step("M249 · serviciu activ și tarif fix")
    c.click("Servicii și pachete")
    w.wait_page("Servicii", "Nu ai servicii în catalog.")
    c.click("Adaugă serviciu")
    w.wait_page("Serviciu", "Nume")
    c.fill("Nume", SERVICE)
    c.fill("Descriere", "SalaPrincipala")
    c.fill("Preț de pornire", "250")
    c.click("Salvează")
    w.wait_page("Servicii", ACTIVE, SERVICE)
    service, = services()
    UUID(service["id"])
    require(service["vendorOrganizationId"] == org_id and service["category"] == "VENUE"
            and service["name"] == SERVICE and service["description"] == "SalaPrincipala"
            and service["startingPriceMinor"] == 25000 and service["pricingModel"] == "FIXED"
            and service["currency"] == "RON" and service["active"] and not service["packages"],
            "Serviciu sau preț greșit.")
    c.capture("M249", 1056)

    c.step("pachet cu includeri, excluderi, capacitate și durată")
    c.click("Adaugă pachet")
    w.wait_page("Pachet · " + SERVICE, "Nume")
    c.fill("Nume", PACKAGE)
    c.fill("Descriere", "SalaSiProiectie")
    c.fill("Preț de bază", "425")
    c.fill("Inclus · un element pe rând", INCLUDED)
    c.fill("Exclus · un element pe rând", EXCLUDED)
    c.fill("Număr maxim de participanți", "80")
    c.fill("Durată în minute", "180")
    c.capture("package-form", 1056)
    c.click("Salvează")
    w.wait_page("Servicii", ACTIVE, SERVICE)
    c.controls(PACKAGE)

    def audit(active):
        parent, = services()
        item, = parent.pop("packages")
        require(parent == {key: value for key, value in service.items() if key != "packages"}
                and item["vendorOrganizationId"] == org_id and item["serviceId"] == service["id"]
                and item["name"] == PACKAGE and item["description"] == "SalaSiProiectie"
                and item["basePriceMinor"] == 42500 and item["currency"] == "RON" and item["active"] is active
                and item["includedItems"] == [INCLUDED] and item["excludedItems"] == [EXCLUDED]
                and item["position"] == 0 and item["guestLimit"] == 80 and item["durationMinutes"] == 180,
                "Pachetul sau serviciul părinte diferă.")
        c.note("package", active=active, version=item["version"], amount=42500)
        return item

    package = audit(True)
    UUID(package["id"])
    c.step("anulare ștergere și recitire fără schimbare de versiune")
    c.click("Editează pachetul")
    w.wait_page("Pachet · " + SERVICE, PACKAGE)
    c.click("Șterge")
    c.screen("Ștergi această înregistrare?")
    c.capture("cancel-delete", 1056)
    c.dialog_button("Anulează")
    c.controls("Salvează")
    require(audit(True) == package, "Anularea a schimbat pachetul.")
    c.back()
    w.wait_page("Servicii", ACTIVE, SERVICE)
    c.step("dezactivare și reactivare confirmate")
    for action, active in (("Dezactivează pachetul", False), ("Activează pachetul", True)):
        c.click(action)
        c.dialog_button("Confirmă")
        w.wait_page("Servicii", ACTIVE, SERVICE)
        c.controls("Dezactivează pachetul" if active else "Activează pachetul")
        saved = audit(active)
        require(saved["id"] == package["id"] and saved["version"] == package["version"] + 1,
                "Tranziție duplicată sau pachet înlocuit.")
        package = saved
    c.capture("package-saved", 1056)
    require(profile() == saved_profile, "Serviciile au modificat profilul.")

    c.step("M247 · repornire și verificarea organizației active")
    runner.login.stop_localqa()
    c.launch()
    runner.rotation.tap(runner.login.welcome())
    c.screen("Unde vrei să intri?")
    c.click("Cont de furnizor")
    w.wait_page("Organizațiile mele", NAME)
    c.click(NAME)
    w.wait_page("Furnizor", NAME, "Azi")
    c.capture("M247", 1056)
    c.step("M256 și M258 · abonamentul organizației și întoarcere fără checkout")
    sub = get("/subscription")
    require(sub["vendorOrganizationId"] == org_id and "vendor.subscription.read" in org["capabilities"],
            "Planul nu aparține organizației.")
    c.click("Mai mult")
    w.wait_page("Meniu furnizor", "Profil public", "Servicii", "Disponibilitate")
    c.capture("M256", 1056)
    c.click("Abonamentul organizației")
    detail = "Abonamentul aparține organizației " + NAME + " și se facturează separat de serviciile evenimentelor."
    w.wait_page("Abonament furnizor", detail)
    c.capture("M258", 1056)
    c.click("Date de facturare")
    w.wait_page("Date de facturare", NAME)
    c.back()
    w.wait_page("Abonament furnizor", detail)
    c.click("Actualizează starea")
    w.wait_page("Abonament furnizor", detail)
    again = get("/subscription")
    require(all(sub.get(k) == again.get(k) for k in ("vendorOrganizationId", "planId", "priceId", "status", "version"))
            and qa.api._request(owner, workspace + "/bootstrap")["subscription"]["plan"] == "FREE",
            "Schimbare neașteptată de plan.")
    c.back()
    w.wait_page("Meniu furnizor", "Profil public")
    c.back()
    w.wait_page("Furnizor", NAME, "Azi")
    c.click("Profil public")
    w.wait_page("Profil public", "Nepublicat", NAME)
    c.click("Previzualizează profilul")
    w.wait_page("Previzualizare profil", NAME, SUMMARY)
    c.controls(SERVICE)
    c.controls(PACKAGE)
    c.capture("private-preview", 1056)
    c.back()
    w.wait_page("Profil public", "Nepublicat")
    c.click("Servicii și pachete")
    w.wait_page("Servicii", ACTIVE, SERVICE)
    c.controls(PACKAGE)
    c.capture("restored-catalog", 1056)
    again, = qa.api._request(owner, BASE)["items"]
    event, = qa.api._request(owner, "/workspaces")
    require(again["id"] == org_id and profile() == saved_profile and audit(True) == package
            and workspace == "/workspaces/" + event["id"] and event["title"] == c.TITLE
            and event["role"] == "couple_owner", "Date sau context diferit după repornire.")
    w.assert_empty(owner, workspace)
    c.back()
    w.wait_page("Furnizor", NAME, "Azi")
    c.back()
    w.wait_page("Organizațiile mele", NAME)
    c.click("Înapoi la spațiile mele")
    c.screen("Unde vrei să intri?")
    c.click("Deconectare")
    runner.login.welcome()
    runner.login.qa.no_saved_session()


if __name__ == "__main__":
    c.target = Path(sys.argv[1])
    c.target.mkdir(parents=True, exist_ok=False)
    signal.signal(signal.SIGTERM, lambda *_: sys.exit(143))
    try:
        runner.run(exercise, 1056)
        print("PASS profil nepublicat, serviciu, pachet, anulare, tranziții și recitire.")
    except (Exception, SystemExit) as exc:
        frames = [f.lineno for f in traceback.extract_tb(exc.__traceback__)]
        c.note("failure", error=type(exc).__name__, lines=frames)
        print("FAIL servicii furnizor", c.stage, type(exc).__name__, frames)
        sys.exit(1)
    finally:
        (c.target / "audit.json").write_text(json.dumps(c.diagnostics, ensure_ascii=False, indent=2))
