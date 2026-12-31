"""Extend the current native conference tour. Only Android writes to the ledger."""

CATEGORY, ITEM, EXPENSE = "Tehnic", "Sonorizare", "Microfoane"


def check(c, w, owner, base):
    """Start and finish at Home. Return the conference budget read after a cold start."""
    def read(path):
        c.note("api", resource=path)
        return c.qa.api._request(owner, base + path)

    def audit():
        budget = read("/budget")
        expenses = read("/expenses")["items"]
        c.require(len(budget["categories"]) == len(budget["items"]) == len(expenses) == 1,
                  "Categorie, poziție sau cheltuială lipsă ori duplicată.")
        plan, category, item, expense = budget["plan"], budget["categories"][0], budget["items"][0], expenses[0]
        summary = budget["summary"]
        c.require(all(base == "/workspaces/" + row["workspaceId"] for row in (plan, category, item, expense)),
                  "Înregistrare din alt eveniment.")
        c.require(plan["currency"] == "RON" and summary["targetTotalMinor"] == 200000
                  and category["name"] == CATEGORY and category["allocatedMinor"] == summary["allocatedMinor"] == 75000
                  and item["name"] == ITEM and item["categoryId"] == category["id"] and item["estimatedMinor"] == 32000,
                  "Bugetul conferinței nu corespunde sumelor introduse.")
        c.require(expense["budgetItemId"] == item["id"] and expense["description"] == EXPENSE
                  and expense["amountMinor"] == 12000 and expense["status"] == "INCURRED",
                  "Cheltuiala angajată nu corespunde poziției.")
        c.require(item["paidMinor"] == summary["paidMinor"] == 0 and not read("/payments")["items"]
                  and not read("/payment-schedules")["items"], "Cheltuiala a generat o plată sau o tranșă.")
        return budget, expense

    def overview(*markers):
        nodes = w.wait_page("Buget", c.TITLE, "Buget total", *markers)
        texts = [n.get("text", "") for n in nodes]
        c.require(texts[texts.index("Buget total") + 1] in ("2.000,00 RON", "2000,00 RON"),
                  "Totalul afișat nu corespunde bugetului conferinței.")
        return nodes

    def open_category(restored=False):
        nodes = overview(CATEGORY, "750,00 RON")
        if restored:
            c.rotation.label(nodes, "Cost · 320,00 RON")
            c.capture("budget-restored")
        c.rotation.tap(c.rotation.label(nodes, CATEGORY))
        return w.wait_page(CATEGORY, "Din 750,00 RON alocați", "Adaugă o poziție")

    c.step("conferință · buget inițial în lei")
    w.home()
    events = c.qa.api._request(owner, "/workspaces")
    c.require(len(events) == 1 and base == "/workspaces/" + events[0]["id"]
              and events[0]["title"] == c.TITLE and events[0]["eventType"] == "conference",
              "Conferința de test nu este unică.")
    c.require(events[0]["role"] == "couple_owner" and events[0]["status"] == "active"
              and {"budget.read", "budget.write", "expense.read", "expense.write", "payment.read"}
              <= set(events[0]["capabilities"]), "Acces incomplet la bugetul conferinței.")
    c.require(read("/budget")["plan"] is None, "Buget preexistent.")
    c.click("Buget")
    w.wait_page("Buget", c.TITLE, "Acest eveniment nu are încă un buget.")
    c.capture("budget-empty")
    c.click("Stabilește bugetul")
    c.fill("Buget total (RON)", "2000")
    c.click("Salvează")
    c.screen("Salvezi bugetul?")
    c.dialog_button("Salvează")
    overview()
    c.capture("budget-total")

    c.step("conferință · alocare și poziție manuală")
    c.click("Adaugă o categorie")
    c.screen("Categorie nouă")
    c.fill("Denumire", CATEGORY)
    c.fill("Sumă alocată (RON)", "750")
    c.click("Salvează")
    c.screen("Confirmă alocarea")
    c.dialog_button("Salvează")
    open_category()
    c.click("Adaugă o poziție")
    c.screen("Poziție nouă")
    c.fill("Denumire", ITEM)
    c.fill("Cost estimat (RON)", "320")
    c.click("Salvează")
    w.wait_page(ITEM, CATEGORY, "Estimat · 320,00 RON", "Cheltuieli")
    c.capture("budget-item")

    c.step("conferință · cheltuială angajată fără plată")
    c.click("Adaugă o cheltuială")
    w.wait_page("Cheltuială nouă", ITEM, "Categorie · " + CATEGORY)
    c.capture("budget-expense-empty")
    # Android can expose the hint as text without the XML hint attribute.
    # Verify the exact typed value on this same field before proceeding.
    c.fill("Sumă (RON)", "120", placeholder="0,00")
    c.fill("Descriere", EXPENSE)
    c.click("Stare · Planificată")
    c.rotation.tap(c.rotation.label(c.screen("Stare"), "Angajată"))
    c.controls("Stare · Angajată")
    c.capture("budget-expense-filled")
    c.require(not read("/expenses")["items"], "Cheltuială înregistrată înaintea salvării.")
    c.click("Salvează")
    w.wait_page(ITEM, CATEGORY, EXPENSE)
    c.capture("budget-expense")
    before = audit()

    c.step("conferință · recitire buget și cheltuială după repornire")
    w.restore()
    c.click("Buget")
    nodes = open_category(restored=True)
    c.rotation.tap(c.rotation.label(nodes, ITEM))
    nodes = w.wait_page(ITEM, CATEGORY, EXPENSE, "120,00 RON · " + before[1]["expenseDate"][:10])
    c.rotation.tap(c.rotation.label(nodes, EXPENSE))
    w.wait_page("Cheltuială", ITEM, EXPENSE, "120,00 RON · Angajată")
    c.capture("budget-restored-expense")
    after = audit()
    c.require(after == before, "Bugetul sau cheltuiala s-au schimbat după repornire.")
    w.assert_empty(owner, base)
    c.note("verified", currency="RON", total=200000, allocated=75000, estimated=32000,
           expense=12000, paid=0, installments=0)
    w.restore()
    return after[0]
