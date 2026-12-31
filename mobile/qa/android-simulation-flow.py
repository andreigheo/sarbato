#!/usr/bin/env python3
"""M214–216. Private localQa only. No signing/checkout creation, send or hosted URL."""
from datetime import datetime, timedelta, timezone
from importlib.util import module_from_spec, spec_from_file_location
from pathlib import Path
from urllib.request import Request
from uuid import UUID, uuid4
import json
import re
import os
import secrets
import signal
import subprocess
import sys
import traceback

sys.dont_write_bytecode = True
spec = spec_from_file_location("simulation_contract", Path(__file__).with_name("android-contract-flow.py"))
contract = module_from_spec(spec)
spec.loader.exec_module(contract)
runner, c, w, qa, require = contract.runner, contract.c, contract.w, contract.qa, contract.require
HEIGHT = 1056
MODE = sys.argv[2] if len(sys.argv) > 2 else "payment"
ENTRY = "AvansSunet"


def fixture(owner, base, **data):
    uid, handle, _ = runner.current_fixture
    host, port = c.rotation.API
    require(owner is handle and host == "127.0.0.1" and port != 4000 and
            qa.api._BASE == f"http://127.0.0.1:{port}/api/v1", "Instanță neautorizată.")
    event, = qa.api._request(owner, "/workspaces")
    require(base == "/workspaces/" + str(UUID(event["id"])) and event["title"] == c.TITLE
            and event["role"] == "couple_owner" and event["eventType"] == "conference", "Alt eveniment.")
    data.update(userId=str(UUID(uid)), workspaceId=event["id"], title=c.TITLE, ownerEmail=c.local.EMAIL, mode=MODE)
    result = subprocess.run(["node", str(Path(__file__).with_name("android-simulation-fixture.cjs"))],
                            env={"PATH": os.environ["PATH"]}, timeout=18, input=json.dumps(data).encode(),
                            stdout=subprocess.PIPE, stderr=subprocess.DEVNULL)
    if result.returncode != 0 and re.fullmatch(rb"fixture-(P[0-9]{4}|check)-[0-9]+", result.stdout):
        c.note("fixture-error", diagnostic=result.stdout.decode())
    require(result.returncode == 0, "Datele de simulare nu au fost pregătite.")
    return str(UUID(result.stdout.decode()))


def post(owner, base, suffix, payload):
    require(suffix == "/payment-schedules" or suffix.startswith("/contracts/") and
            suffix.endswith("/documents/materializations"), "Rută de pregătire nepermisă.")
    request = Request(qa.api._BASE + base + suffix, method="POST", data=json.dumps(payload).encode(),
                      headers={"Content-Type": "application/json", "Idempotency-Key": str(uuid4()),
                               "X-CSRF-Token": qa.workspace.csrf(owner)})
    with owner.open(request, timeout=24) as response:
        require(response.status in (200, 201), "Pregătire API eșuată.")
        row = json.load(response)["data"]
        require(base == "/workspaces/" + row["workspaceId"], "Date din alt eveniment.")
        return row


def signature(owner, base, grants):
    require({"signature.read", "signature.sign", "signature.create", "contract.read", "document.read",
             "booking.read", "review.read", "payment.read"} <= grants, "Acces incomplet la simulare.")
    workspace = base.split("/")[-1]
    address = "v" + secrets.token_hex(8) + "@qa.test"
    with qa.new_account(address, "Test9" + secrets.token_hex(12), "SERVICE_PROVIDER") as (vendor, uid, messages):
        c.step("M214 · contract sintetic și PDF local, fără trimitere")
        booking, org, cid = contract.seed(owner, base, vendor, uid, address)
        path = "/contracts/" + cid

        def get(suffix):
            return qa.api._request(owner, base + suffix)

        original = get(path)
        version = original["currentVersion"]
        require(original["status"] == "DRAFT" and original["bookingId"] == booking and
                not get(path + "/signature-envelopes") and not get(path + "/documents")["items"],
                "Contract cu documente sau semnături existente.")
        pdf = post(owner, base, path + "/documents/materializations", {"contractVersionId": version["id"]})
        require(pdf["contractId"] == cid and pdf["contractVersionId"] == version["id"] and
                pdf["contractContentHash"] == version["contentHash"], "Versiune PDF necorespunzătoare.")
        eid = fixture(owner, base, vendorId=uid, vendorEmail=address, displayName=contract.review.PROVIDER,
                      vendorOrganizationId=org, contractId=cid, contractVersionId=version["id"],
                      documentVersionId=pdf["documentVersionId"])

        def audit(signed=False):
            row, = get(path + "/signature-envelopes")
            env = get("/signature-envelopes/" + eid)
            current = get(path)
            a, b = env["signers"]
            require(row["id"] == env["id"] == current["signatureEnvelopeId"] == eid and
                    env["provider"] == "fake" and env["signatureLevel"] == "TEST" and
                    env["status"] == row["status"] == ("PARTIALLY_SIGNED" if signed else "SENT") and
                    env["contractId"] == cid and env["contractVersionId"] == version["id"] and
                    env["documentVersionId"] == pdf["documentVersionId"] and not env["completedAt"] and
                    not env["evidence"] and current["currentVersion"] == version and not current["electronicallySignedAt"]
                    and not current["agreedVersionId"] and current["status"] == "DRAFT", "Plic sau contract neașteptat.")
            require(all(r["workspaceId"] == workspace and r["vendorOrganizationId"] == org for r in (env, a, b))
                    and a["envelopeId"] == b["envelopeId"] == eid and a["userId"] == runner.current_fixture[0]
                    and a["partyType"] == "WEDDING" and a["partyId"] == workspace
                    and a["status"] == ("SIGNED" if signed else "SENT") and bool(a["signedAt"]) == signed
                    and b["userId"] == uid and b["partyType"] == "VENDOR" and b["partyId"] == org
                    and b["status"] == "SENT" and not b["signedAt"] and not get("/payments")["items"],
                    "Alt semnatar sau efect comercial.")
            c.note("verified", envelope=env["status"], signer=a["status"], vendor=b["status"], provider="fake")
            return env, current

        before = audit()
        contract.enter()
        c.click("Semnare simulată")
        w.wait_page("Semnare simulată", "Simulare", c.TITLE, contract.SUMMARY)
        c.capture("M214", HEIGHT)
        c.controls("Fără efect juridic")
        c.click("Verifică documentele contractului")
        contract.overview()
        require(audit() == before, "Modificare înaintea simulării.")
        c.click("Semnare simulată")
        w.wait_page("Semnare simulată", "Simulare", c.TITLE)
        c.controls("Refuză")
        c.step("M214 · acțiune de test doar pentru organizator")
        c.click("Simulează semnarea")
        try:
            w.wait_page("Semnare simulată", "Semnare simulată înregistrată.", "Fără efect juridic.")
        except Exception:
            state = get("/signature-envelopes/" + eid)
            labels = {n.get("text") for n in c.rotation.snapshot()}
            known = {"Verifică simularea", "Acces restricționat", "Semnare simulată înregistrată.",
                     "Fără efect juridic.", "Semnare simulată", "Refuză", "Simulează semnarea", "Se verifică…"}
            c.note("simulation-result", labels=sorted(labels & known), changed=state != before[0],
                   partial=state["status"] == "PARTIALLY_SIGNED")
            if labels & known:
                c.capture("simulation-diagnostic", HEIGHT)
            raise
        c.capture("M214-partial", HEIGHT)
        saved = audit(True)
        contract.enter()
        c.click("Semnare simulată")
        c.screen("Nu ai o cerere de semnare simulată activă pentru acest contract.")
        c.dialog_button("Am înțeles")
        require(audit(True) == saved and qa.inbox(address) == messages and
                not qa.api._request(vendor, "/vendor-organizations/" + org + "/profile"),
                "Modificări după reluare ori mesaj suplimentar.")


def payment(owner, base, grants):
    require({"budget.read", "budget.write", "payment.read", "payment.write", "online_payment.read"} <= grants,
            "Acces incomplet la registrul de test.")
    require(("online_payment.create_checkout" in grants) == (MODE == "payment"), "Drepturi diferite de scenariu.")
    workspace = base.split("/")[-1]
    c.step("M215 · tranșă sintetică, fără furnizor extern")
    edit = contract.load("android-budget-edit-flow")
    edit.qa, edit.require = qa, require
    _, item = edit.seed(owner, base, with_payment=False)
    due = (datetime.now(timezone.utc) + timedelta(days=5)).isoformat(timespec="seconds").replace("+00:00", "Z")
    schedule = post(owner, base, "/payment-schedules", dict(budgetItemId=item, name=ENTRY, amountMinor=32000,
                    currency="RON", dueAt=due, sequence=1, notes="ProbaLocala"))
    sid = str(UUID(schedule["id"]))

    def get(suffix):
        return qa.api._request(owner, base + suffix)

    def checkout(**extra):
        return fixture(owner, base, budgetItemId=item, paymentScheduleEntryId=sid, retry=bool(extra), **extra)

    def audit(expected):
        rows = get("/payment-checkouts")
        require(len(rows) == len(expected) and {r["id"]:r["status"] for r in rows} == expected,
                "Sesiuni de test diferite.")
        for row in rows:
            detail = get("/payment-checkouts/" + row["id"])
            status = expected[row["id"]]
            require(detail["id"] == row["id"] and detail["workspaceId"] == workspace and
                    detail["status"] == status and detail["provider"] == row["provider"] == "fake"
                    and detail["createdById"] == runner.current_fixture[0] and not detail["checkoutUrl"]
                    and detail["paymentScheduleEntryId"] == sid and detail["budgetItemId"] == item
                    and int(detail["amountMinor"]) == 32000 and detail["currency"] == "RON"
                    and [a["status"] for a in detail["attempts"]] == {"OPEN": [], "FAILED": ["FAILED"],
                        "COMPLETED": ["CAPTURED"]}[status], "Sesiune sau încercare neașteptată.")
        transactions = get("/online-payment-transactions")
        terminal = {key: ("CAPTURED" if value == "COMPLETED" else "FAILED")
                    for key, value in expected.items() if value != "OPEN"}
        require(len(terminal) == len(transactions) and
                {row["checkoutId"]: row["status"] for row in transactions} == terminal,
                "Numărul sau starea tranzacțiilor simulate diferă.")
        for tx in transactions:
            amount = 32000 if tx["status"] == "CAPTURED" else 0
            require(tx["workspaceId"] == workspace and tx["provider"] == "fake" and
                    tx["providerPaymentId"] == "fake-payment-" + tx["checkoutId"] and tx["currency"] == "RON"
                    and int(tx["amountCapturedMinor"]) == int(tx["amountAuthorizedMinor"]) == amount
                    and int(tx["amountRefundedMinor"]) == 0, "Sume simulate incorecte.")
        line, = get("/budget")["items"]
        entry, = get("/payment-schedules")["items"]
        ledger = get("/payments")["items"]
        paid = 32000 if "COMPLETED" in expected.values() else 0
        require(line["id"] == entry["budgetItemId"] == item and entry["id"] == sid and entry["currency"] == "RON"
                and entry["amountMinor"] == 32000 and line["paidMinor"] == entry["paidMinor"] == paid
                and entry["status"] == ("PAID" if paid else "UPCOMING") and len(ledger) == int(bool(paid)),
                "Sold sau registru neașteptat.")
        if paid:
            record, = ledger
            successful, = [key for key, value in expected.items() if value == "COMPLETED"]
            require(record["workspaceId"] == workspace and record["budgetItemId"] == item
                    and record["paymentScheduleEntryId"] == sid and record["entryType"] == "PAYMENT"
                    and record["sourceType"] == "ONLINE_PAYMENT" and record["status"] == "CONFIRMED"
                    and record["sourceId"] == next(t["id"] for t in transactions if t["checkoutId"] == successful)
                    and record["reference"] == "fake-payment-" + successful and record["method"] == "CARD_EXTERNAL"
                    and record["amountMinor"] == paid and record["currency"] == "RON", "Încasare de test incorectă.")
        c.note("verified", statuses=sorted(expected.values()), paidMinor=paid, records=len(ledger), provider="fake")
        return line, entry, ledger, rows, transactions

    def payments():
        w.restore()
        c.click("Buget")
        w.wait_page("Buget", "Buget total")
        c.click("Plăți")
        w.wait_page("Plăți", "De plată")

    def enter():
        c.click(ENTRY)
        c.screen("Scadență")
        c.click("Simulare de plată")
        w.wait_page("Plată simulată", "Simulare", c.TITLE, ENTRY, "320,00 RON")

    if MODE == "denied":
        c.step("M215–216 · verificarea indisponibilității în Pro")
        original = audit({})
        payments()
        c.click(ENTRY)
        c.screen("Scadență")
        c.controls("Șterge tranșa")
        nodes = c.rotation.snapshot()
        labels = {n.get("text") for n in nodes}
        require({"Înregistrează plata", "Șterge tranșa"} <= labels and
                "Simulare de plată" not in labels, "Acțiunile tranșei nu corespund drepturilor.")
        c.capture("payment-unavailable", HEIGHT)
        require(audit({}) == original, "Registru modificat la consultarea tranșei.")
        return

    first = checkout()
    original = audit({first: "OPEN"})
    payments()
    enter()
    c.capture("M215", HEIGHT)
    c.click("Anulează")
    w.wait_page("Plăți", "De plată", ENTRY)
    require(audit({first: "OPEN"}) == original, "Sesiune modificată la anulare.")
    c.step("M216 · eșec fără modificarea soldului")
    enter()
    c.click("Simulează eșecul")
    # wait_page treats the retry button as a generic transport failure.
    c.screen("Plată simulată nereușită")
    c.capture("M216", HEIGHT)
    c.controls("Soldul tranșei a rămas neschimbat.")
    require(audit({first: "FAILED"})[:3] == original[:3], "Eșecul a schimbat registrul.")
    c.click("Încearcă din nou")
    c.screen("Nu ai o sesiune de plată simulată activă pentru această tranșă.")
    c.dialog_button("Am înțeles")
    c.step("M215 · reluare numai într-o altă sesiune fake")
    second = checkout(failedId=first)
    require(audit({first: "FAILED", second: "OPEN"})[:3] == original[:3], "Altă tranșă la reluare.")
    c.click("Încearcă din nou")
    c.screen("320,00 RON")
    w.wait_page("Plată simulată", "Simulare", ENTRY, "320,00 RON")
    c.click("Simulează plata")
    w.wait_page("Plată simulată", "Plată simulată reușită", "Rest de plată în mediul de test · 0,00 RON")
    c.capture("M215-completed", HEIGHT)
    statuses = {first: "FAILED", second: "COMPLETED"}
    saved = audit(statuses)
    payments()
    c.controls("Nu ai scadențe restante sau viitoare.")
    c.click("Înregistrate")
    w.wait_page("Plăți", "320,00 RON", "Total confirmat după ajustări")
    require(audit(statuses) == saved, "Înregistrare duplicată sau modificată după repornire.")


def exercise(owner):
    c.sign_in()
    base, _ = w.prepare(owner)
    grants = runner.test_plan(owner, base, "PRO")
    c.note("capabilities", available=sorted(k for k in grants if k.startswith(("payment.", "budget.", "signature.", "online_payment.", "contract.", "booking.", "document.", "review."))))
    (signature if MODE == "signature" else payment)(owner, base, grants)
    w.assert_empty(owner, base)
    w.restore()
    c.click("Schimbă evenimentul")
    w.wait_page("Evenimentele mele", c.TITLE)
    c.click("Deconectare")
    runner.login.welcome()
    runner.login.qa.no_saved_session()


if __name__ == "__main__":
    if len(sys.argv) not in (2, 3) or MODE not in ("payment", "signature", "denied"):
        sys.exit("Utilizare — android-simulation-flow.py DIRECTOR_NOU [payment|signature|denied]")
    c.target = Path(sys.argv[1])
    c.target.mkdir(parents=True, exist_ok=False)
    signal.signal(signal.SIGTERM, lambda *_: sys.exit(143))
    try:
        runner.run(exercise, HEIGHT)
        print("PASS acces indisponibil Pro, registru intact" if MODE == "denied" else "PASS simulare privată " + MODE)
    except (Exception, SystemExit) as exc:
        frames = [f.lineno for f in traceback.extract_tb(exc.__traceback__)]
        c.note("failure", error=type(exc).__name__, lines=frames)
        print("FAIL", c.stage, type(exc).__name__, frames)
        sys.exit(1)
    finally:
        (c.target / "audit.json").write_text(json.dumps(c.diagnostics, ensure_ascii=False, indent=2))
