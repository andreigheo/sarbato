#!/usr/bin/env python3
"""M206, M087, M086 · manual ledger on a fresh localQa workspace. No checkout."""
from datetime import datetime, timedelta, timezone
from importlib.util import module_from_spec, spec_from_file_location
import json
from pathlib import Path
import re
import signal
import sys
import traceback
from urllib.request import Request
from uuid import UUID, uuid4

sys.dont_write_bytecode = True
spec = spec_from_file_location("seeded_budget", Path(__file__).with_name("android-budget-edit-flow.py"))
edit = module_from_spec(spec)
spec.loader.exec_module(edit)
c, w, qa, require = edit.c, edit.w, edit.qa, edit.require
HEIGHT = 1056
SCHEDULE = (("Avans", 12000), ("Rest", 20000))


def seed(owner, base):
    def write(path, data, version=None, method="POST"):
        headers = {"Content-Type": "application/json", "X-CSRF-Token": qa.workspace.csrf(owner)}
        if method == "POST":
            headers["Idempotency-Key"] = str(uuid4())
        if version is not None:
            headers["If-Match"] = f'"{version}"'
        request = Request(qa.api._BASE + base + path, method=method, headers=headers, data=json.dumps(data).encode())
        with owner.open(request, timeout=16) as response:
            require(response.status in (200, 201), "Scrierea în registrul local a eșuat.")
            row = json.load(response)["data"]
        require(base == "/workspaces/" + row["workspaceId"] and row["id"] == str(UUID(row["id"])),
                "Răspuns din alt eveniment.")
        return row

    group, line = edit.seed(owner, base, with_payment=False)
    item, = qa.api._request(owner, base + "/budget")["items"]
    require(item["id"] == line and item["categoryId"] == group and item["estimatedMinor"] == 32000,
            "Poziția inițială nu corespunde.")
    # M085 calculates the outstanding balance from committed costs, not estimates.
    updated = write("/budget/items/" + line, {"committedMinor": 32000}, item["version"], "PATCH")
    require(updated["id"] == line and updated["committedMinor"] == 32000, "Angajament diferit.")
    now = datetime.now(timezone.utc).replace(microsecond=0)

    def instant(days):
        return (now + timedelta(days=days)).isoformat().replace("+00:00", "Z")

    schedules = [write("/payment-schedules", dict(budgetItemId=line, name=name, amountMinor=amount,
                       currency="RON", dueAt=instant(14 * index), sequence=index))["id"]
                 for index, (name, amount) in enumerate(SCHEDULE, 1)]
    entry = write("/payments", dict(budgetItemId=line, paymentScheduleEntryId=schedules[0],
                  amountMinor=2000, currency="RON", method="CASH", paidAt=instant(0), reference="M206"))
    require(entry["status"] == "RECORDED" and qa.api._request(owner, base + "/budget")["summary"]["paidMinor"] == 0,
            "Înregistrarea a fost contabilizată înainte de confirmare.")
    confirmed = write("/payments/" + entry["id"] + "/transitions",
                      dict(transition="CONFIRM", reason="Verificare locală M206"), entry["version"])
    require(confirmed["id"] == entry["id"] and confirmed["status"] == "CONFIRMED", "Confirmare absentă.")
    return group, line, schedules, entry["id"]


def ledger(owner, base, ids):
    group, line, schedule_ids, payment_id = ids
    budget = qa.api._request(owner, base + "/budget")
    item, = budget["items"]
    payment, = qa.api._request(owner, base + "/payments")["items"]
    schedules = qa.api._request(owner, base + "/payment-schedules")["items"]
    require(not qa.api._request(owner, base + "/expenses")["items"] and
            all(base == "/workspaces/" + row["workspaceId"] for row in
                (budget["plan"], *budget["categories"], item, payment, *schedules)), "Registru străin sau cheltuială nouă.")
    require(item["id"] == line and item["categoryId"] == group and item["estimatedMinor"] == item["committedMinor"] == 32000
            and item["paidMinor"] == budget["summary"]["paidMinor"] == 2000
            and budget["summary"]["outstandingMinor"] == 30000, "Soldul poziției nu corespunde.")
    require(payment["id"] == payment_id and payment["budgetItemId"] == line
            and payment["paymentScheduleEntryId"] == schedule_ids[0] and payment["amountMinor"] == 2000
            and payment["entryType"] == "PAYMENT" and payment["method"] == "CASH"
            and payment["currency"] == "RON" and payment["status"] == "CONFIRMED", "Plata avansului diferă.")
    require([row["id"] for row in schedules] == schedule_ids
            and all(row["budgetItemId"] == line and row["currency"] == "RON" for row in schedules)
            and [(row["name"], row["amountMinor"]) for row in schedules] == list(SCHEDULE)
            and [(row["status"], row["paidMinor"]) for row in schedules] == [("PARTIALLY_PAID", 2000), ("UPCOMING", 0)],
            "Valorile sau stările tranșelor diferă.")
    return budget, schedules, payment


def rows(page, *markers, height):
    nodes = w.wait_page(page, "Avans", "Rest", *markers)
    first = "120,00 RON" if page == "Tranșe" else "100,00 RON"
    targets = []
    previous = 0
    for label, amount in (("Avans", first), ("Rest", "200,00 RON")):
        row, = [n for n in nodes if n.get("clickable") == n.get("enabled") == "true"
                and any(child.get("text") == label for child in n.iter("node"))]
        # Match the amount inside its own row, not elsewhere on the screen.
        require([v.get("text") for v in row.iter("node") if v.get("text", "").endswith(" RON")] == [amount],
                "Sumă afișată pe altă tranșă sau sold confundat cu valoarea nominală.")
        x, y, r, b = map(int, re.findall(r"-?\d+", row.get("bounds")))
        require(0 <= x < r <= 500 and previous <= y < b <= height - 30 and min(r-x, b-y) >= 60,
                "Rând tăiat, suprapus sau sub 48 dp.")
        previous = b
        targets.append(row)
    c.note("installments", page=page, advance=first, remainder="200,00 RON")
    return targets[0]


def visit(suffix, height):
    w.restore()
    c.click("Buget")
    nodes = w.wait_page("Buget", c.TITLE, "Buget total", edit.CATEGORY, "Plăți", "20,00 RON", "300,00 RON")
    if height == 1055:
        c.capture("M085" + suffix, height)
    c.rotation.tap(c.rotation.label(nodes, edit.CATEGORY))
    nodes = w.wait_page(edit.CATEGORY, edit.LINE)
    c.rotation.tap(c.rotation.label(nodes, edit.LINE))
    w.wait_page(edit.LINE, edit.CATEGORY, "Achitat · 20,00 RON", "Tranșe")
    c.click("Tranșe")
    nominal = ("320,00 RON", "Total · " + edit.LINE, "Suma corespunde", "Înapoi la poziția de buget")
    advance = rows("Tranșe", *nominal, height=height)
    c.capture("M206" + suffix, height)
    c.rotation.tap(advance)
    w.wait_page("Avans", "100,00 RON", "Achitată parțial", "Total · 120,00 RON", "Achitat · 20,00 RON", edit.LINE)
    c.capture("M087" + suffix, height)
    c.back()
    rows("Tranșe", *nominal, height=height)
    c.click("Înapoi la poziția de buget")
    w.wait_page(edit.LINE, edit.CATEGORY, "Tranșe")
    c.back()
    w.wait_page(edit.CATEGORY, edit.LINE)
    c.back()
    w.wait_page("Buget", c.TITLE, "Buget total", "Plăți")
    c.click("Plăți")
    rows("Plăți", "De plată", "Scadențe rămase · 2", "300,00 RON", height=height)
    c.capture("M086" + suffix, height)


def exercise(owner):
    c.step("M206 · două tranșe și o singură plată manuală de 20 lei")
    c.sign_in()
    require(not qa.api._request(owner, "/workspaces"), "Contul inițial nu este gol.")
    base, grants = w.prepare(owner)
    require({"budget.read", "budget.write", "payment.read", "payment.write", "payment.confirm", "expense.read"}
            <= grants, "Acces insuficient la registrul local.")
    ids = seed(owner, base)
    initial = ledger(owner, base, ids)
    # M206 uses the 1056 px board. Capture M086 and M087 at their native 1055 px on restart.
    try:
        for suffix, height in (("", HEIGHT), ("-restored", 1055)):
            c.step("M206 · M087 · M086 · " + ("după repornire" if suffix else "valori nominale și solduri"))
            if suffix:
                edit.runner.login.stop_localqa()
                c.local.shell("wm", "size", f"500x{height}")
                c.sleep(2)
            require(c.local.shell("wm", "size").split()[-1] == f"500x{height}".encode(), "Profil incorect.")
            c.rotation._verified_height = height
            visit(suffix, height)
            require(ledger(owner, base, ids) == initial, "Navigarea a modificat bugetul, tranșele sau plata.")
            c.note("verified", restored=bool(suffix), height=height, currency="RON", nominal=[12000, 20000],
                   paid=2000, due=[10000, 20000], unchanged=True)
    finally:
        edit.runner.login.stop_localqa()
        c.local.shell("wm", "size", f"500x{HEIGHT}")
        c.sleep(2)
        require(c.local.shell("wm", "size").split()[-1] == f"500x{HEIGHT}".encode(), "Profil nerestabilit.")
        c.rotation._verified_height = HEIGHT
    w.assert_empty(owner, base)
    w.restore()
    c.click("Schimbă evenimentul")
    w.wait_page("Evenimentele mele", c.TITLE)
    c.click("Deconectare")
    edit.runner.login.welcome()
    edit.runner.login.qa.no_saved_session()


if __name__ == "__main__":
    if len(sys.argv) != 2:
        sys.exit("Utilizare — android-installment-balance.py OUTPUT")
    c.target = Path(sys.argv[1])
    c.target.mkdir(mode=0o700, parents=True, exist_ok=False)
    signal.signal(signal.SIGTERM, lambda *_: sys.exit(143))
    try:
        edit.runner.run(exercise, HEIGHT)
        print("PASS M206 · 120 + 200 lei, 20 lei achitați, 300 lei rămași, inclusiv după repornire.")
    except (Exception, SystemExit) as exc:
        frames = [(Path(f.filename).name, f.lineno) for f in traceback.extract_tb(exc.__traceback__)]
        c.note("failure", error=type(exc).__name__, frames=frames)
        print("FAIL M206", c.stage, type(exc).__name__, frames, flush=True)
        sys.exit(1)
    finally:
        (c.target / "audit.json").write_text(json.dumps(c.diagnostics, ensure_ascii=False, indent=2))
