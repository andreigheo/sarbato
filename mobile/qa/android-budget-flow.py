#!/usr/bin/env python3
"""Real budget ledger on a private QA workspace. No checkout or provider calls."""
from importlib.util import module_from_spec, spec_from_file_location
from pathlib import Path
import json
import os
import re
import subprocess
from contextlib import ExitStack
from uuid import UUID
import signal
import sys
import traceback

sys.dont_write_bytecode = True
spec = spec_from_file_location("budget_workspace", Path(__file__).with_name("android-workspace-tour.py"))
w = module_from_spec(spec)
spec.loader.exec_module(w)
c, qa, login, local, rotation, require = w.tour, w.qa, w.login, w.local, w.rotation, w.require
CATEGORY, LINE, REF = "Tehnic", "Sonorizare", "ProbaLocala"


EXPENSES = __name__ == "__main__" and sys.argv[2:] == ["expenses"]
HEIGHT = 1056 if EXPENSES else 1055
ALLOCATION = 32000 if EXPENSES else 75000


def audit(owner, base):
    account = qa.api._request(owner, "/workspaces")
    require(len(account) == 1 and base == "/workspaces/" + account[0]["id"], "Alt eveniment.")
    data = qa.api._request(owner, base + "/budget")
    group, = (v for v in data["categories"] if v["name"] == CATEGORY)
    item, = (v for v in data["items"] if v["name"] == LINE)
    payment, = qa.api._request(owner, base + "/payments")["items"]
    require(data["summary"]["targetTotalMinor"] == 200000 and group["allocatedMinor"] == ALLOCATION
            and item["categoryId"] == group["id"] and item["estimatedMinor"] == 32000
            and payment["budgetItemId"] == item["id"] and payment["amountMinor"] == 32000
            and payment["entryType"] == "PAYMENT" and payment["reference"] == REF
            and payment["currency"] == "RON" and payment["method"] == "BANK_TRANSFER",
            "Datele din registru nu corespund.")
    c.note("verified", currency="RON", total=200000, allocated=ALLOCATION, payment=32000)
    return group["id"], item["id"], payment["id"], payment["version"]


def exercise(owner, scheduled=False):
    c.sign_in()
    base, grants = w.prepare(owner)
    require({"budget.write", "budget.read", "payment.write", "payment.read"} <= grants, "Acces incomplet.")
    require(qa.api._request(owner, base + "/budget")["plan"] is None, "Buget existent.")
    w.restore()
    c.step("buget inițial în lei")
    c.click("Buget")
    w.wait_page("Buget", c.TITLE)
    c.click("Stabilește bugetul")
    c.fill("Buget total (RON)", "2000")
    c.click("Salvează")
    c.screen("Salvezi bugetul?")
    c.dialog_button("Salvează")
    w.wait_page("Buget", "Buget total")
    c.capture("01-total", HEIGHT)
    c.step("categorie și poziție manuală")
    c.click("Adaugă o categorie")
    c.screen("Categorie nouă")
    c.fill("Denumire", CATEGORY)
    c.fill("Sumă alocată (RON)", "250" if EXPENSES else "750")
    c.click("Salvează")
    c.screen("Confirmă alocarea")
    c.dialog_button("Salvează")
    w.wait_page("Buget", "Buget total")
    c.click(CATEGORY)
    c.click("Adaugă o poziție")
    c.screen("Poziție nouă")
    c.fill("Denumire", LINE)
    c.fill("Cost estimat (RON)", "320")
    if EXPENSES:
        c.capture("M205", HEIGHT)
    c.click("Salvează")
    if EXPENSES:
        c.screen("Confirmă poziția")
        c.dialog_button("Anulează")
        require(not qa.api._request(owner, base + "/budget")["items"], "Poziție după anulare.")
        c.click("Salvează")
        c.screen("Confirmă poziția")
        c.dialog_button("Salvează")
    c.screen(LINE)
    c.capture("02-item", HEIGHT)
    if EXPENSES:
        c.step("depășire și realocare explicită")
        c.back()
        adjust = "Ajustează din suma nealocată"
        c.click(adjust)
        c.screen("Ajustezi bugetul?")
        c.capture("M207", HEIGHT)
        c.dialog_button("Anulează")
        def verify_allocation(expected):
            budget = qa.api._request(owner, base + "/budget")
            group, = budget["categories"]
            item, = budget["items"]
            require(group["allocatedMinor"] == expected and item["estimatedMinor"] == 32000
                    and budget["summary"]["targetTotalMinor"] == 200000, "Alocarea nu corespunde.")
        verify_allocation(25000)
        c.click(adjust)
        c.screen("Ajustezi bugetul?")
        confirm, = [n for n in rotation.snapshot() if n.get("resource-id") == "android:id/button1"]
        require(confirm.get("text", "").lower().startswith("mută 70"), "Diferență incorectă.")
        rotation.tap(confirm)
        w.wait_page("Buget", "Buget total")
        verify_allocation(ALLOCATION)
        c.click(CATEGORY)
        c.click(LINE)
    c.step("înregistrare manuală fără transfer")
    if scheduled:
        c.click("Tranșe")
        c.click("Adaugă tranșă")
        c.screen("Tranșă nouă")
        c.fill("Denumire", "AvansSunet")
        c.fill("Notițe, opțional", "Scena")
        c.click("Salvează")
        c.screen("Tranșe")
        c.controls("AvansSunet")
        if EXPENSES:
            c.screen("Suma corespunde")
            c.capture("M206", HEIGHT)
        row, = qa.api._request(owner, base + "/payment-schedules")["items"]
        require(row["amountMinor"] == 32000 and row["paidMinor"] == 0 and row["name"] == "AvansSunet",
                "Tranșă diferită.")
        w.restore()
        c.click("Buget")
        w.wait_page("Buget", "Buget total")
        c.click("Plăți")
        w.wait_page("Plăți", "De plată", "AvansSunet")
        c.controls("AvansSunet")
        c.capture("M086", HEIGHT)
        c.click("AvansSunet")
        c.screen("Scadență")
        c.controls("Scena")
        c.capture("M087", HEIGHT)
        c.click("Înregistrează plata")
    else:
        c.click("Înregistrează o plată")
    c.screen("Înregistrează plata")
    amount = c.controls("Sumă (RON)", editor=True).get("text", "")
    c.capture("direct-payment", HEIGHT)
    require(amount.replace(",", ".") in ("320.00", "320"), "Rest neașteptat.")
    c.fill("Referință, opțional", REF)
    c.click("Verifică plata")
    c.screen("Înregistrezi plata?")
    require(not qa.api._request(owner, base + "/payments")["items"], "Plată înainte de confirmare.")
    c.dialog_button("Înregistrează")
    c.screen("Plată directă")
    c.controls(REF)
    c.capture("03-ledger", HEIGHT)
    before = audit(owner, base)
    if scheduled:
        payment, = qa.api._request(owner, base + "/payments")["items"]
        require(payment["paymentScheduleEntryId"] == row["id"], "Plată neasociată.")
        persisted, = qa.api._request(owner, base + "/payment-schedules")["items"]
        require(persisted["paidMinor"] == 0 and payment["status"] == "RECORDED",
                "Înregistrarea a fost tratată greșit ca sumă confirmată.")
    c.step("recitire buget după repornire")
    w.restore()
    c.click("Buget")
    w.wait_page("Buget", "Buget total")
    c.click(CATEGORY)
    c.click(LINE)
    c.screen(LINE)
    c.capture("04-restored", HEIGHT)
    require(audit(owner, base) == before, "Modificare neașteptată după repornire.")
    w.assert_empty(owner, base)
    w.restore()
    c.click("Schimbă evenimentul")
    w.wait_page("Evenimentele mele", c.TITLE)
    c.click("Deconectare")
    login.welcome()
    login.qa.no_saved_session()


def test_plan(owner, base, plan):
    user, owner_handle, stack = current_fixture
    require(owner is owner_handle and plan in ("PRO", "PLUS") and re.fullmatch("Forum[0-9a-f]{8}", c.TITLE),
            "Cont sau tip de eveniment neconfirmat.")
    def workspace():
        row, = qa.api._request(owner, "/workspaces")
        require(base == "/workspaces/" + str(UUID(row["id"])) and row["role"] == "couple_owner"
                and row["title"] == c.TITLE and row["eventType"] == "conference", "Alt eveniment.")
        return row
    row = workspace()
    def permissions(expected):
        scoped = qa.api._request(owner, base + "/bootstrap")
        require(scoped["workspace"]["id"] == row["id"] and scoped["membership"]["roleTemplate"] == "couple_owner"
                and scoped["subscription"]["plan"] == expected, "Planul evenimentului nu este cel așteptat.")
        return set(scoped["membership"]["capabilities"])
    write = "risk.write" if plan == "PRO" else "seating.write"
    require(write not in permissions("FREE"), "Planul inițial nu are limitele așteptate.")
    def change(mode):
        result = subprocess.run(["node", str(Path(__file__).with_name("android-test-plan.cjs")), mode,
                                 str(UUID(user)), row["id"], plan, c.TITLE],
                                env={"PATH": os.environ["PATH"], **qa.database_env()}, timeout=18,
                                stdout=subprocess.PIPE, stderr=subprocess.DEVNULL)
        require(result.returncode == 0 and result.stdout == b"ok", "Configurarea planului local nu a fost confirmată.")
        if mode == "finish":
            require(write not in permissions("FREE"), "Planul de test nu s-a închis.")
        c.note("test-plan", mode=mode, plan=plan)
    # Local synthetic IDs only. Keep them outside copied captures so an interrupted
    # fixture can be reverted via the same owner + workspace + provider checks.
    journal = c.target.parent / ("fixture-" + c.TITLE + ".json")
    with journal.open("x", encoding="utf-8") as file:
        json.dump([str(UUID(user)),str(UUID(row["id"])),plan,c.TITLE],file)
    change("start")
    def finish_fixture():
        change("finish")
        journal.unlink()
    stack.callback(finish_fixture)
    updated = permissions(plan)
    require(write in updated, "Lipsește dreptul de test.")
    return updated


def run(exercise=exercise, height=1055, *, journey=True):
    global current_fixture
    w.installed_apk()
    with qa.private_api(journey=journey):
        rotation.preflight(height, logout_only=bool(qa.private_env()))
        login.qa.no_saved_session()
        host, port = rotation.API
        require(host == "127.0.0.1" and port != 4000 and qa.api._BASE == f"http://{host}:{port}/api/v1",
                "API privată neidentificată.")
        with qa.new_account(local.EMAIL, local.PASSWORD) as (owner, user_id, messages), rotation.reverse(port), ExitStack() as stack:
            current_fixture = user_id, owner, stack
            try:
                exercise(owner)
                if not qa.private_env():
                    require(qa.inbox(local.EMAIL) == messages, "Email suplimentar în Mailpit.")
            except (Exception, SystemExit):
                try:
                    c.failure_logout()
                except (Exception, SystemExit):
                    c.note("logout-not-confirmed")
                raise
            finally:
                login.stop_localqa()


if __name__ == "__main__":
    c.target = Path(sys.argv[1])
    c.target.mkdir(parents=True, exist_ok=False)
    signal.signal(signal.SIGTERM, lambda *_: sys.exit(143))
    try:
        run((lambda owner: exercise(owner, True)) if EXPENSES or sys.argv[2:] == ["scheduled"] else exercise, HEIGHT)
        print("PASS buget, categorie, poziție, confirmare, registru și repornire.")
    except (Exception, SystemExit) as exc:
        frames = [f.lineno for f in traceback.extract_tb(exc.__traceback__)]
        c.note("failure", error=type(exc).__name__, lines=frames)
        print("FAIL buget", c.stage, type(exc).__name__, frames)
        sys.exit(1)
    finally:
        (c.target / "audit.json").write_text(json.dumps(c.diagnostics, ensure_ascii=False, indent=2))
