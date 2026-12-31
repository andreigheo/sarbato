#!/usr/bin/env python3
"""A planned expense and two installments must leave the ledger untouched."""
from importlib.util import module_from_spec, spec_from_file_location
from pathlib import Path
import json
import re
import signal
import sys
import traceback

sys.dont_write_bytecode = True
spec = spec_from_file_location("seeded_budget", Path(__file__).with_name("android-budget-edit-flow.py"))
edit = module_from_spec(spec)
spec.loader.exec_module(edit)
c, w, qa, require = edit.c, edit.w, edit.qa, edit.require
HEIGHT = 1056


def exercise(owner):
    c.sign_in()
    base, _ = w.prepare(owner)
    grants = edit.runner.test_plan(owner, base, "PLUS")
    require({"expense.write", "expense.read", "payment.write", "payment.read",
             "document.read", "document.upload", "document.write"} <= grants, "Acces insuficient.")
    group, line = edit.seed(owner, base, with_payment=False)
    read = lambda suffix: qa.api._request(owner, base + suffix)
    def inspect(amounts):
        require(not read("/payments")["items"], "Plată nesolicitată.")
        budget = read("/budget")
        item, = budget["items"]
        require(item["id"] == line and item["categoryId"] == group and item["estimatedMinor"] == 32000
                and item["paidMinor"] == budget["summary"]["paidMinor"] == 0, "Poziție schimbată.")
        expense, = read("/expenses")["items"]
        require(expense["status"] == "PLANNED" and expense["description"] == "Sunet"
                and expense["budgetItemId"] == line and expense["amountMinor"] == 32000, "Cheltuială incorectă.")
        entries = read("/payment-schedules")["items"]
        require(len(entries) == len(amounts) and all(e["budgetItemId"] == line and e["paidMinor"] == 0 for e in entries)
                and {e["name"]: e["amountMinor"] for e in entries} == amounts, "Tranșe incorecte.")
        return expense, sorted(entries, key=lambda entry: entry["id"])
    def open_item():
        w.restore()
        c.click("Buget")
        nodes = w.wait_page("Buget", "Buget total", edit.CATEGORY)
        c.rotation.tap(c.rotation.label(nodes, edit.CATEGORY))
        w.wait_page(edit.CATEGORY, edit.LINE)
        c.click(edit.LINE)
        c.screen(edit.LINE)
    open_item()
    c.step("M205 · cheltuială planificată, fără plată")
    c.click("Adaugă o cheltuială")
    c.screen("Cheltuială nouă")
    c.fill("Sumă (RON)", "320", placeholder="0,00")
    c.fill("Descriere", "Sunet")
    split = "Continuă la tranșe"
    attach = "Atașează un document după salvare"
    def options(expected):
        nodes = c.screen("Cheltuială nouă")
        controls = [n for n in nodes if n.get("class") == "android.widget.Switch"]
        labels = [split, attach]
        require([node.get("text") for node in controls] == labels,
                "Comenzile pentru tranșe și documente nu corespund drepturilor.")
        previous = 0
        boxes = []
        for node in controls:
            x, y, r, b = map(int, re.findall(r"-?\d+", node.get("bounds")))
            require(node.get("checked") == str(node.get("text") == expected).lower()
                    and node.get("clickable") == node.get("enabled") == node.get("focusable") == "true"
                    and min(r-x, b-y) >= 60 and previous <= y < b <= HEIGHT - 30 and 0 <= x < r <= 500,
                    "Opțiunea nu este exclusivă, vizibilă sau accesibilă.")
            previous = b
            boxes.append([x, y, r, b])
        c.note("expense-options", chosen=expected, targets=boxes)
    options(None)
    c.click(attach)
    options(attach)
    c.click(split)
    options(split)
    c.controls("Sumă (RON)", editor=True)
    c.capture("M205", HEIGHT)
    require(not read("/expenses")["items"], "Cheltuială fără salvare.")
    c.click("Salvează")
    c.screen("Tranșe")
    inspect({})
    c.step("M206 · avans și rest fără dublarea cheltuielii")
    amounts = {}
    for name, value in (("Avans", 120), ("Rest", 200)):
        c.click("Adaugă tranșă")
        c.screen("Tranșă nouă")
        c.fill("Denumire", name)
        field = c.controls("Sumă (RON)", editor=True)
        raw = field.get("text", "")
        require(float(raw.replace(",", ".")) == (320 if not amounts else 200), "Rest incorect.")
        if not amounts:
            c.rotation.tap(field)
            c.local.shell("input", "keyevent", "KEYCODE_MOVE_END", *(["KEYCODE_DEL"] * len(raw)))
            c.fill("Sumă (RON)", str(value))
        c.click("Salvează")
        w.wait_page("Tranșe", name)
        amounts[name] = value * 100
        expected = inspect(amounts)
        if len(amounts) == 1:
            w.wait_page("Tranșe", "Avans", "De repartizat · 200,00 RON", "Adaugă tranșă")
            c.capture("M206-partial", HEIGHT)
    back_label = "Înapoi la poziția de buget"
    nodes = w.wait_page("Tranșe", "Avans", "Rest", "Suma corespunde", back_label)
    require(all(n.get("text") != "Adaugă tranșă" for n in nodes), "Se poate depăși totalul.")
    button = c.rotation.label(nodes, back_label)
    c.capture("M206", HEIGHT)
    x, y, r, b = map(int, re.findall(r"-?\d+", button.get("bounds")))
    require(0 <= x < r <= 500 and min(r-x, b-y) >= 60 and b <= HEIGHT - 30
            and (y+b)/2 > 875 and button.get("enabled") == button.get("clickable") == "true",
            "Revenirea din tranșe este tăiată, prea sus sau inaccesibilă.")
    c.rotation.tap(button)
    w.wait_page(edit.LINE, edit.CATEGORY, "Cheltuieli", "Tranșe")
    require(inspect(amounts) == expected, "Revenirea a rescris cheltuiala sau tranșele.")
    c.note("installments-return", bounds=[x, y, r, b], unchanged=True)
    open_item()
    c.click("Tranșe")
    w.wait_page("Tranșe", "Avans", "Rest", "Suma corespunde")
    require(inspect(amounts) == expected, "Tranșele au fost rescrise.")
    w.restore()
    require(inspect(amounts) == expected, "Cheltuiala sau tranșele s-au modificat la repornire.")
    c.note("installments-restarted", unchanged=True)
    c.click("Schimbă evenimentul")
    w.wait_page("Evenimentele mele", c.TITLE)
    c.click("Deconectare")
    edit.runner.login.welcome()
    edit.runner.login.qa.no_saved_session()


if __name__ == "__main__":
    c.target = Path(sys.argv[1])
    c.target.mkdir(parents=True, exist_ok=False)
    signal.signal(signal.SIGTERM, lambda *_: sys.exit(143))
    try:
        edit.runner.run(exercise, HEIGHT)
        print("PASS cheltuială, avans, rest, zero plăți și repornire.")
    except (Exception, SystemExit) as exc:
        frames = [f.lineno for f in traceback.extract_tb(exc.__traceback__)]
        c.note("failure", error=type(exc).__name__, lines=frames)
        print("FAIL cheltuială", c.stage, type(exc).__name__, frames)
        sys.exit(1)
    finally:
        (c.target / "audit.json").write_text(json.dumps(c.diagnostics, ensure_ascii=False, indent=2))
