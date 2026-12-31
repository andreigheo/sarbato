#!/usr/bin/env python3
"""M253–255. Two synthetic accounts, private local NestJS and a read-only Android vendor journey."""
from importlib.util import module_from_spec, spec_from_file_location
from pathlib import Path
from uuid import UUID
import json
import secrets
import signal
import sys
import traceback

sys.dont_write_bytecode = True
spec = spec_from_file_location("private_contract", Path(__file__).with_name("android-contract-flow.py"))
fixture = module_from_spec(spec)
spec.loader.exec_module(fixture)
# Reuse one private API, runner, fixture guard and account pair throughout. Only seed() is used,
# never the organizer PDF/acknowledgement journey or the review draft exercise.
runner, c, w, qa, require = fixture.runner, fixture.c, fixture.w, fixture.qa, fixture.require
login, rotation, local = runner.login, runner.rotation, runner.local
HEIGHT = 1056
NAME, BOOKING, SUMMARY = fixture.review.PROVIDER, fixture.review.BOOKING, fixture.SUMMARY
CONTEXT = "Furnizor · " + NAME
DRAFT = "Schiță · Versiunea 1"
TOTALS = "Preț convenit · 100,00 RON\nÎnregistrat · 0,00 RON\nRest · 100,00 RON"
BALANCE = "Rest de încasat\n" + TOTALS
DIRECT = ("Organizatorul plătește direct furnizorului. Sumele din evidență, inclusiv cele simulate, "
          "nu dovedesc un transfer bancar.")
AGGREGATE = "Înregistrat net · 0,00 RON\nRest de încasat · 100,00 RON"


def enter_provider(address, password):
    c.launch()
    rotation.tap(login.welcome())
    _, nodes = c.intents.wait_for(local, "TextView", login.TITLE)
    fields = rotation.fields(nodes)
    require([n.get("content-desc") for n in fields] == ["Email", "Parolă"]
            and not any(n.get("text") for n in fields) and fields[1].get("password") == "true",
            "Formularul furnizorului trebuie să fie gol și parola mascată.")
    local.type_at(*c.intents.center(fields[0]), address)
    _, field, _ = qa.actions.form(True, address=address)
    local.type_at(*c.intents.center(field), password)
    c.sleep(1.6)
    nodes, field, _ = qa.actions.form(True, address=address)
    require(field.get("text") in {mask * len(password) for mask in "•●*"}, "Parola trebuie mascată.")
    rotation.tap(qa.actions.button(nodes, qa.actions.LOGIN))
    organization()


def organization():
    nodes = c.screen("Unde vrei să intri?")
    require(not any(n.get("text") == "Evenimentele mele" for n in nodes), "Furnizorul are acces la evenimente.")
    c.click("Cont de furnizor")
    w.wait_page("Organizațiile mele", NAME, "Furnizor · Proprietar")


def restore():
    login.stop_localqa()
    c.launch()
    rotation.tap(login.welcome())
    organization()


def logout():
    c.click("Înapoi la spațiile mele")
    c.screen("Unde vrei să intri?")
    c.click("Deconectare")
    login.welcome()
    login.qa.no_saved_session()


def dashboard():
    c.click(NAME)
    w.wait_page("Furnizor", NAME, "Azi")


def verify_card(nodes, details):
    # XML attribute serialization can turn line breaks into spaces.
    require(any(n.get("text", "").split() == details.split() for n in nodes),
            "Detaliile financiare ale cardului nu corespund.")


def booking_page():
    nodes = w.wait_page("Rezervare", CONTEXT, BOOKING, "Finalizată", "Plăți directe")
    verify_card(nodes, BALANCE)


def contract_page():
    w.wait_page("Contract", CONTEXT, DRAFT, SUMMARY, "Valoare", "100,00 RON")


def balances(filtered=False):
    nodes = w.wait_page("Plăți directe", CONTEXT, DIRECT, "Solduri · RON",
                        "Toate rezervările" if filtered else "Doar cu rest de încasat")
    verify_card(nodes, AGGREGATE)
    c.controls(BOOKING)
    verify_card(local.snapshot(), "Finalizată\n" + BALANCE)


def exercise(owner):
    base, _ = w.prepare(owner)
    grants = runner.test_plan(owner, base, "PRO")
    require({"booking.read", "contract.read", "payment.read", "document.read"} <= grants,
            "Drepturi incomplete pentru recitirea organizatorului.")
    address, password = "v" + secrets.token_hex(8) + "@qa.test", "Test9" + secrets.token_hex(12)
    with qa.new_account(address, password, "SERVICE_PROVIDER") as (vendor, uid, messages):
        c.step("M253 · pregătire locală fără profil public sau trimitere")
        booking, org_id, contract = fixture.seed(owner, base, vendor, uid, address)
        (c.target.parent / "vendor-contract-flow.organization").write_text(NAME + "\n")
        root = "/vendor-organizations/" + str(UUID(org_id))
        workspace = base.split("/")[-1]
        booking_path = "/bookings/" + str(UUID(booking))
        contract_path = "/contracts/" + str(UUID(contract))

        def audit():
            def provider(route):
                return qa.api._request(vendor, root + route)

            def organizer(route):
                return qa.api._request(owner, base + route)

            org = provider("")
            require(org["id"] == org_id and org["status"] == "ACTIVE" and org["role"] == "vendor_owner"
                    and org["displayName"] == NAME and not org["profile"] and not provider("/profile")
                    and {"vendor.booking.read", "vendor.contract.read"} <= set(org["capabilities"])
                    and not qa.api._request(vendor, "/workspaces")
                    and not qa.api._request(owner, "/vendor-organizations")["items"],
                    "Conturi, roluri sau acces la organizație diferite.")
            row, = provider("/bookings")["items"]
            agreement, = provider("/contracts")["items"]
            reservation, detail = provider(booking_path), provider(contract_path)
            require(row == reservation and agreement == detail, "Listele și detaliile furnizorului diferă.")
            for b, d in ((reservation, detail), (organizer(booking_path), organizer(contract_path))):
                current = d["currentVersion"]
                revision, = d["versions"]
                require(b["workspaceId"] == d["workspaceId"] == current["workspaceId"] == workspace
                        and b["vendorOrganizationId"] == d["vendorOrganizationId"] == current["vendorOrganizationId"] == org_id
                        and b["id"] == d["bookingId"] == booking and b["title"] == BOOKING
                        and b["contract"]["id"] == d["id"] == current["contractId"] == contract
                        and b["status"] == "COMPLETED" and b["acceptedOfferVersion"] == 1
                        and b["currency"] == current["document"]["total"]["currency"] == "RON"
                        and int(b["totalMinor"]) == int(b["outstandingTotalMinor"])
                        == int(current["document"]["total"]["amountMinor"]) == 10000
                        and int(b["paidTotalMinor"]) == 0 and b["depositMinor"] is None
                        and current["document"]["deposit"] is None and current["summary"] == SUMMARY
                        and current["id"] == revision["id"] == detail["currentVersion"]["id"]
                        and current["contentHash"] == revision["contentHash"] == detail["currentVersion"]["contentHash"]
                        and current["versionNumber"] == d["currentVersionNumber"] == 1
                        and d["status"] == "DRAFT" and not d["acknowledgements"] and not revision["acknowledgements"]
                        and not d["agreedVersionId"] and not d["signatureEnvelopeId"] and not d["electronicallySignedAt"],
                        "Legătura rezervare–contract, soldul sau versiunea nu corespund.")
            require(not organizer("/payments")["items"] and not organizer(contract_path + "/documents")["items"]
                    and qa.inbox(address) == messages, "Plată, document sau mesaj suplimentar.")
            w.assert_empty(owner, base)
            return reservation, detail

        original = audit()
        try:
            enter_provider(address, password)
            dashboard()
            c.click("Rezervări")
            verify_card(w.wait_page("Rezervări", CONTEXT, BOOKING), "Finalizată\n100,00 RON")
            c.click(BOOKING)
            booking_page()
            c.capture("M253", HEIGHT)
            c.controls(DIRECT)
            c.controls("Servicii · Oferta acceptată, versiunea 1")
            c.click("Compară sumele")
            w.wait_page("Compară sumele", CONTEXT, BOOKING, "Contract · " + DRAFT,
                        "Versiunea curentă nu este confirmată de ambele părți.")
            c.controls("Preț convenit")
            verify_card(local.snapshot(), "Rezervare · 100,00 RON\nContract · 100,00 RON\nSumele coincid")
            c.controls(DIRECT)
            verify_card(local.snapshot(), "Rezervare · Nespecificat\nContract · Nespecificat\nDate insuficiente pentru comparație")
            c.capture("M253-comparatie", HEIGHT)
            c.back()
            booking_page()
            c.step("M254 · contractul rezervării, conținut și istoric")
            c.click("Vezi contractul")
            contract_page()
            c.capture("M254", HEIGHT)
            c.click("Vezi conținutul integral")
            w.wait_page("Versiunea 1", CONTEXT, "Rezumat", SUMMARY)
            c.controls("Valoarea contractului")
            c.back()
            contract_page()
            c.click("Istoricul versiunilor (1)")
            w.wait_page("Istoricul contractului", CONTEXT, "Versiunea 1 · curentă")
            c.back()
            contract_page()
            c.click("Verifică rezervarea și plățile directe")
            booking_page()
            c.click("Actualizează soldul")
            booking_page()
            c.back()
            c.step("M255 · sume directe, filtrare și recitire")
            balances()
            c.capture("M255", HEIGHT)
            c.click("Doar cu rest de încasat")
            balances(True)
            c.click("Actualizează soldurile")
            balances(True)
            c.click("Toate rezervările")
            balances()
            require(audit() == original, "Date schimbate după consultare.")
            c.step("M253–255 · repornire și revenire prin meniul furnizorului")
            restore()
            dashboard()
            c.click("Mai mult")
            w.wait_page("Meniu furnizor", CONTEXT)
            c.click("Plăți directe")
            balances()
            c.click(BOOKING)
            booking_page()
            c.click("Vezi contractul")
            contract_page()
            c.capture("M254-restaurat", HEIGHT)
            require(audit() == original, "Versiune sau sold schimbat după repornire.")
            c.note("verified", parties=2, bookings=1, contracts=1, payments=0, signed=False, published=False)
            restore()
            logout()
        except (Exception, SystemExit):
            try:
                login.qa.no_saved_session()
            except Exception:
                restore()
                logout()
            raise


if __name__ == "__main__":
    c.target = Path(sys.argv[1])
    c.target.mkdir(parents=True, exist_ok=False)
    signal.signal(signal.SIGTERM, lambda *_: sys.exit(143))
    try:
        runner.run(exercise, HEIGHT)
        print("PASS M253–255, contract în schiță și sold recitit fără plată, semnare sau trimitere.")
    except (Exception, SystemExit) as exc:
        frames = [f.lineno for f in traceback.extract_tb(exc.__traceback__)]
        c.note("failure", error=type(exc).__name__, lines=frames)
        print("FAIL M253–255", c.stage, type(exc).__name__, frames)
        sys.exit(1)
    finally:
        (c.target / "audit.json").write_text(json.dumps(c.diagnostics, ensure_ascii=False, indent=2))
