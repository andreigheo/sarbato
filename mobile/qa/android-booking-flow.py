#!/usr/bin/env python3
"""M084 / M209. Read-only navigation of an accepted offer, completed booking and draft contract."""
from datetime import datetime
from importlib.util import module_from_spec, spec_from_file_location
from pathlib import Path
from uuid import UUID
import json
import secrets
import signal
import sys
import traceback

sys.dont_write_bytecode = True
spec = spec_from_file_location("contract", Path(__file__).with_name("android-contract-flow.py"))
contract = module_from_spec(spec)
spec.loader.exec_module(contract)
review, runner = contract.review, contract.runner
c, w, qa, require = runner.c, runner.w, runner.qa, runner.require
OFFER = sys.argv[2:] == ["offer"]
HEIGHT = 1057 if OFFER else 1055
FRAME = "M209" if OFFER else "M084"
TOTAL = "Total · 100,00 RON"


def actions():
    w.restore()
    w.enter_more()
    c.click("Furnizori")
    # Use only the navigation icon. Never capture catalog results or open a public supplier.
    nodes = w.wait_page("Furnizori", "Caută furnizori", "Favorite", "Liste")
    icon, = [node for node in nodes if node.get("content-desc") == "Acțiuni pentru furnizori"
             and node.get("clickable") == node.get("enabled") == "true"]
    c.rotation.tap(icon)
    w.wait_page("Acțiuni", c.TITLE, "Oferte primite", "Rezervări")


def booking(capture=False):
    nodes = w.wait_page("Rezervare", review.PROVIDER, review.BOOKING, "Finalizată", TOTAL)
    require(any(" — " in node.get("text", "") and " · " in node.get("text", "") for node in nodes),
            "Intervalul și fusul orar al serviciului lipsesc.")
    if capture:
        c.capture(FRAME, HEIGHT)
    c.inspect_controls(("Achitat · 0,00 RON", "Rămas · 100,00 RON", "Contract · Schiță", "Vezi contractul"), nodes)


def offer(capture=False):
    nodes = w.wait_page("Ofertă primită", review.PROVIDER, TOTAL, "Acceptată · Versiunea 1")
    if capture:
        c.capture(FRAME, HEIGHT)
    c.inspect_controls(("Disponibilitate", "Livrare", "Anulare", "Vezi rezervarea"), nodes)


def enter(capture=False):
    actions()
    if OFFER:
        c.click("Oferte primite")
        w.wait_page("Oferte primite", "Starea ofertei", review.PROVIDER)
        c.click(review.PROVIDER)
        offer(capture)
        if capture:
            c.click("Negociere")
            w.wait_page("Negociere", review.PROVIDER, "Versiunea 1 · 100,00 RON", "Conversația este goală.")
            c.fill("Mesaj", "TermenTest")
            c.click("Trimite mesajul")
            nodes = c.screen("Trimiți mesajul furnizorului?")
            require(any(all(part in n.get("text", "") for part in
                            (review.PROVIDER, "Versiunea 1 · 100,00 RON", "TermenTest")) for n in nodes),
                    "Confirmarea nu identifică oferta și mesajul.")
            c.capture("M209-cancel", HEIGHT)
            c.dialog_button("Anulează")
            require(c.controls("Mesaj", editor=True).get("text") == "TermenTest",
                    "Text pierdut după anulare.")
            c.back()
            offer()
        c.click("Vezi rezervarea")
        booking()
    else:
        c.click("Rezervări")
        w.wait_page("Rezervări", c.TITLE, review.BOOKING)
        c.click(review.BOOKING)
        booking(capture)
        c.click("Vezi oferta acceptată")
        offer()
        c.click("Vezi rezervarea")
        booking()
    c.click("Vezi contractul")
    contract.overview()
    c.controls("Contractul nu are fișiere atașate.")


def exercise(owner):
    c.sign_in()
    base, _ = w.prepare(owner)
    grants = runner.test_plan(owner, base, "PRO")
    require({"marketplace.read", "offer.read", "booking.read", "contract.read", "document.read",
             "payment.read"} <= grants, "Drepturi incomplete pentru verificare.")
    workspace = base.split("/")[-1]
    address = "v" + secrets.token_hex(8) + "@qa.test"
    with qa.new_account(address, "Test9" + secrets.token_hex(12), "SERVICE_PROVIDER") as (vendor, uid, messages):
        c.step(FRAME + " · rezervare sintetică existentă cu ofertă acceptată și contract în schiță")
        booking_id, organization, contract_id = contract.seed(owner, base, vendor, uid, address)

        def get(suffix):
            return qa.api._request(owner, base + suffix)

        def audit():
            reservation, = get("/bookings")["items"]
            row = get("/bookings/" + booking_id)
            submitted, = get("/offers")["items"]
            accepted = get("/offers/" + str(UUID(row["offerId"])))
            document = get("/contracts/" + contract_id)
            terms = document["currentVersion"]
            offer_version = accepted["currentVersion"]
            require(reservation == row and submitted == accepted and row["id"] == booking_id and
                    row["title"] == review.BOOKING and row["status"] == "COMPLETED" and
                    row["vendorSnapshot"]["displayName"] == review.PROVIDER and
                    all(item["workspaceId"] == workspace and item["vendorOrganizationId"] == organization
                        for item in (row, accepted, document, terms, offer_version)),
                    "Altă rezervare, organizație, versiune sau spațiu.")
            require(accepted["vendor"] is None and accepted["status"] == "ACCEPTED" and accepted["acceptedAt"]
                    and not accepted["negotiationThreadId"] and row["rfqId"] == accepted["rfqId"]
                    and accepted["id"] == row["offerId"] == offer_version["offerId"]
                    and row["acceptedOfferVersionId"] == offer_version["id"]
                    and row["acceptedOfferVersion"] == accepted["currentVersionNumber"] == offer_version["versionNumber"] == 1
                    and datetime.fromisoformat(row["serviceStartAt"].replace("Z", "+00:00")) <
                    datetime.fromisoformat(row["serviceEndAt"].replace("Z", "+00:00")),
                    "Versiunea acceptată sau intervalul diferă.")
            require(document["id"] == row["contract"]["id"] == terms["contractId"] == contract_id
                    and document["bookingId"] == booking_id and document["status"] == "DRAFT"
                    and document["currentVersionNumber"] == terms["versionNumber"] == 1
                    and terms["summary"] == contract.SUMMARY and not document["acknowledgements"]
                    and not document["signatureEnvelopeId"] and not document["electronicallySignedAt"]
                    and not document["agreedVersionId"] and not document["acknowledgedAt"],
                    "Contract diferit ori schimbat.")
            amount = terms["document"]["total"]
            require(row["currency"] == accepted["currency"] == offer_version["currency"] == amount["currency"] == "RON"
                    and int(amount["amountMinor"]) == int(accepted["totalMinor"]) == int(offer_version["totalMinor"])
                    == int(row["totalMinor"]) == int(row["outstandingTotalMinor"]) == 10000
                    and int(row["paidTotalMinor"]) == 0 and not get("/payments")["items"]
                    and not get("/contracts/" + contract_id + "/documents")["items"],
                    "Total, monedă, plăți sau documente neașteptate.")
            c.note("verified", offer=accepted["status"], booking=row["status"], contract=document["status"],
                   acceptedVersion=1, totalMinor=10000, paidMinor=0, published=False)
            return accepted, row, document

        initial = audit()
        enter(capture=True)
        if OFFER:
            messages_view = get("/offers/" + initial[0]["id"] + "/negotiation/messages")
            require(messages_view["thread"] is None and not messages_view["items"],
                    "Anularea a inițiat o conversație.")
        c.capture(FRAME + "-contract", HEIGHT)
        c.click("Vezi conținutul integral")
        w.wait_page("Versiunea 1", contract.SUMMARY, "Părțile contractului")
        c.controls("Condiții de anulare")
        c.back()
        contract.overview()
        require(audit() == initial, "Navigarea a modificat datele comerciale.")
        c.step(FRAME + " · recitire în aplicație și API după repornire")
        enter()
        require(audit() == initial and not qa.api._request(vendor, "/vendor-organizations/" + organization + "/profile")
                and qa.inbox(address) == messages, "Date schimbate, profil publicat ori mesaj trimis.")
        w.assert_empty(owner, base)
    w.restore()
    c.click("Schimbă evenimentul")
    w.wait_page("Evenimentele mele", c.TITLE)
    c.click("Deconectare")
    runner.login.welcome()
    runner.login.qa.no_saved_session()


if __name__ == "__main__":
    if len(sys.argv) not in (2, 3) or sys.argv[2:] not in ([], ["offer"]):
        sys.exit("Utilizare: android-booking-flow.py DIRECTOR_NOU [offer]")
    c.target = Path(sys.argv[1])
    c.target.mkdir(parents=True, exist_ok=False)
    signal.signal(signal.SIGTERM, lambda *_: sys.exit(143))
    try:
        runner.run(exercise, HEIGHT)
        print("PASS", FRAME, "· ofertă acceptată, rezervare, contract și repornire fără modificări.")
    except (Exception, SystemExit) as exc:
        frames = [f.lineno for f in traceback.extract_tb(exc.__traceback__)]
        c.note("failure", error=type(exc).__name__, lines=frames)
        print("FAIL", FRAME, c.stage, type(exc).__name__, frames)
        sys.exit(1)
    finally:
        (c.target / "audit.json").write_text(json.dumps(c.diagnostics, ensure_ascii=False, indent=2))
