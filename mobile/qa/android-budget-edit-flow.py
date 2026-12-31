#!/usr/bin/env python3
"""Private G14 ledger. Only fixture creation uses the API directly for writes."""
from datetime import datetime, timezone
from importlib.util import module_from_spec, spec_from_file_location
from pathlib import Path
from urllib.request import Request
from uuid import uuid4
import json
import signal
import sys
import traceback

sys.dont_write_bytecode = True
spec = spec_from_file_location("private_runner", Path(__file__).with_name("android-budget-flow.py"))
runner = module_from_spec(spec)
spec.loader.exec_module(runner)
c, w, qa, require = runner.c, runner.w, runner.qa, runner.require
CATEGORY, LINE, REF = runner.CATEGORY, runner.LINE, runner.REF
DESCRIPTION, NOTE, REASON = "ScenaPrincipala", "CorectieLocala", "StornoLocal"


def seed(owner, base, with_payment=True):
    require(qa.api._request(owner, base + "/budget")["plan"] is None, "Buget preexistent.")

    def write(route, payload, method="POST"):
        headers = {"Content-Type": "application/json", "X-CSRF-Token": qa.workspace.csrf(owner),
                   "Idempotency-Key": str(uuid4())}
        request = Request(qa.api._BASE + base + route, method=method, headers=headers,
                          data=json.dumps(payload).encode())
        with owner.open(request, timeout=16) as response:
            require(response.status in (200, 201), "Date inițiale neconfirmate.")
            data = json.load(response)["data"]
            require(base == "/workspaces/" + data["workspaceId"], "Alt eveniment în răspuns.")
            return data["id"]

    write("/budget", {"name": "BugetForum", "targetTotalMinor": 200000,
                      "contingencyPercent": 0, "status": "ACTIVE"}, "PUT")
    group = write("/budget/categories", {"name": CATEGORY, "allocatedMinor": 75000, "position": 0})
    line = write("/budget/items", {"categoryId": group, "name": LINE, "estimatedMinor": 32000})
    if not with_payment:
        return group, line
    payment = write("/payments", {"budgetItemId": line, "amountMinor": 32000, "currency": "RON",
                                  "paidAt": datetime.now(timezone.utc).isoformat(timespec="seconds").replace("+00:00", "Z"),
                                  "method": "BANK_TRANSFER", "reference": REF})
    ids = runner.audit(owner, base)
    require(ids[:3] == (group, line, payment), "Date inițiale diferite.")
    return ids


def exercise(owner):
    c.sign_in()
    base, grants = w.prepare(owner)
    require({"budget.write", "budget.read", "payment.write", "payment.read", "payment.confirm"} <= grants,
            "Acces incomplet la registru.")
    group, line, payment, version = seed(owner, base)

    def read(stage):
        data = qa.api._request(owner, base + "/budget")
        category, = (v for v in data["categories"] if v["id"] == group)
        item, = (v for v in data["items"] if v["name"] == LINE)
        rows = qa.api._request(owner, base + "/payments")["items"]
        original, = (row for row in rows if row["entryType"] == "PAYMENT")
        require(all(base == "/workspaces/" + v["workspaceId"] for v in [category, item, *rows])
                and category["name"] == CATEGORY and category["allocatedMinor"] == 75000
                and data["summary"]["targetTotalMinor"] == 200000 and item["id"] == line
                and item["categoryId"] == group and item["estimatedMinor"] == 32000
                and item["quotedMinor"] == (42500 if stage else None)
                and item["description"] == (DESCRIPTION if stage else None), "Poziția sau categoria diferă.")
        paid = 21000 if stage == 3 else 0
        detail = qa.api._request(owner, base + "/payments/" + payment)
        require(item["paidMinor"] == data["summary"]["paidMinor"] == paid
                and len(rows) == (2 if stage == 4 else 1)
                and all(v["budgetItemId"] == line and v["currency"] == "RON"
                        and v["method"] == "BANK_TRANSFER" and v["paymentScheduleEntryId"] is None
                        and v["amountMinor"] == (21000 if stage >= 2 else 32000) for v in rows)
                and original["id"] == payment and original["reference"] == REF
                and original["version"] == version + max(0, stage - 1)
                and original["status"] == ("CONFIRMED" if stage >= 3 else "RECORDED")
                and original == {**detail, "evidenceIds": []},
                "Proiecție, sold sau plată diferită.")
        if stage >= 2:
            require(NOTE in original["notesPrivate"].splitlines(), "Lipsește corecția.")
        if stage == 4:
            reversal, = (v for v in rows if v["entryType"] == "REVERSAL")
            require(reversal["id"] != payment and reversal["originalPaymentId"] == payment
                    and reversal["status"] == "CONFIRMED" and reversal["notesPrivate"] == REASON,
                    "Anularea nu compensează plata inițială.")
        c.note("ledger", stageNumber=stage, records=len(rows), paidMinor=paid, version=original["version"])
        return item, {row["id"]: row for row in rows}

    c.step("poziție manuală cu ofertă și descriere")
    initial, _ = read(0)
    w.restore()
    c.click("Buget")
    w.wait_page("Buget", "Buget total")
    c.click(CATEGORY)
    c.click(LINE)
    c.click("Modifică poziția")
    c.screen("Modifică poziția")
    c.fill("Ofertă, opțional (RON)", "425")
    c.fill("Descriere, opțional", DESCRIPTION)
    c.capture("01-position")
    c.click("Salvează")
    w.wait_page("Buget", "Buget total")
    before = read(1)
    require(before[0]["version"] == initial["version"] + 1, "Versiune incorectă a poziției.")

    def history():
        c.click("Plăți")
        w.wait_page("Plăți", "De plată")
        c.click("Înregistrate")
        w.wait_page("Plăți", "Total confirmat după ajustări", LINE)

    c.step("corecție abandonată înainte de salvare")
    history()
    c.click(LINE)
    c.screen("Plată directă")
    c.controls(REF)
    c.click("Corectează plata")
    c.screen("Corectează plata")
    field = c.controls("Sumă (RON)", editor=True)
    value = field.get("text", "")
    require(value.replace(",", ".") in ("320.00", "320"), "Altă sumă inițială.")
    c.rotation.tap(field)
    c.local.shell("input", "keyevent", "KEYCODE_MOVE_END", *(["KEYCODE_DEL"] * len(value)))
    c.fill("Sumă (RON)", "210")
    c.fill("Notițe private, opțional", NOTE)
    c.click("Verifică plata")
    c.screen("Corectezi plata?")
    c.capture("02-cancel-edit")
    c.dialog_button("Anulează")
    c.controls("Verifică plata")
    require(read(1) == before, "Anularea a schimbat registrul.")

    c.step("corecție fără duplicare și confirmare manuală")
    c.click("Verifică plata")
    c.screen("Corectezi plata?")
    c.dialog_button("Salvează")
    c.screen("Plată directă")
    c.controls(NOTE)
    c.capture("03-edited")
    read(2)
    c.fill("Motiv", "VerificatLocal")
    c.click("Confirmă plata")
    c.dialog_button("Confirmă")
    w.wait_page("Plăți", "Total confirmat după ajustări", LINE)
    read(3)
    c.capture("04-confirmed")

    c.step("anulare contabilă fără transfer de bani")
    c.click(LINE)
    c.screen("Plată directă")
    c.fill("Motiv", REASON)
    c.click("Anulează înregistrarea")
    c.dialog_button("Confirmă")
    w.wait_page("Plăți", "Total confirmat după ajustări", "Anulare")
    saved = read(4)
    c.capture("05-reversal")

    c.step("istoric, legături și poziție după repornire")
    w.restore()
    c.click("Buget")
    w.wait_page("Buget", "Buget total")
    history()
    c.click("Anulare")
    c.screen("Plată directă")
    c.controls(REASON)
    c.click("Plată inițială")
    c.controls("Ajustări")
    c.controls("Sold după ajustări · 0,00 RON")
    c.capture("06-restored")
    c.click("Poziție de buget")
    c.controls(DESCRIPTION)
    c.controls("Ofertat · 425,00 RON")
    require(read(4) == saved, "Registru diferit după repornire.")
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
        runner.run(exercise)
        print("PASS poziție, corecție, confirmare, anulare, istoric și repornire.")
    except (Exception, SystemExit) as exc:
        frames = [f.lineno for f in traceback.extract_tb(exc.__traceback__)]
        c.note("failure", error=type(exc).__name__, lines=frames)
        print("FAIL buget editare", c.stage, type(exc).__name__, frames)
        sys.exit(1)
    finally:
        (c.target / "audit.json").write_text(json.dumps(c.diagnostics, ensure_ascii=False, indent=2))
