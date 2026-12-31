#!/usr/bin/env python3
"""M085, M055 · Nuntă sintetică, registru manual local, fără procesare sau transfer."""
from datetime import datetime, timedelta, timezone
from importlib.util import module_from_spec, spec_from_file_location
import json
from pathlib import Path
import signal
import sys
from time import monotonic, sleep
import traceback
from urllib.request import Request
from uuid import UUID, uuid4

sys.dont_write_bytecode = True
spec = spec_from_file_location("budget_menu", Path(__file__).with_name("android-more-menu.py"))
menu = module_from_spec(spec)
spec.loader.exec_module(menu)
runner, c, w, qa, require = menu.runner, menu.c, menu.w, menu.qa, menu.require
record, capture, BASE = menu.record, menu.capture, menu.BASE
ROWS = (("Locație", "Sală", 2_500_000), ("Foto și video", "Fotografie", 600_000),
        ("Muzică", "Sonorizare", 400_000))
TOTAL, PAID, DUE = 5_000_000, 2_000_000, 1_500_000
PLUS = "Adaugă o cheltuială"


def money(minor):
    return f"{minor // 100:,}".replace(",", ".") + f",{minor % 100:02d} RON"


def seed(owner):
    c.step("M085 · eveniment nou și registru manual")
    require(not qa.api._request(owner, "/workspaces"), "Contul inițial nu este gol.")
    qa.api._request(owner, "/me", method="PATCH", csrf=qa.workspace.csrf(owner), body=menu.events.PROFILE)

    def write(path, data, method="POST", version=None):
        headers = {"Content-Type": "application/json", "X-CSRF-Token": qa.workspace.csrf(owner),
                   "Idempotency-Key": str(uuid4())}
        if version is not None:
            headers["If-Match"] = f'"{version}"'
        request = Request(qa.api._BASE + path, method=method, headers=headers, data=json.dumps(data).encode())
        with owner.open(request, timeout=16) as response:
            require(response.status in (200, 201), "Scrierea locală a eșuat.")
            result = json.load(response)["data"]
        require(result["id"] == str(UUID(result["id"])) and (path == "/workspaces" or
                path.startswith("/workspaces/" + result["workspaceId"] + "/")), "Răspuns din alt eveniment.")
        return result

    wedding = menu.WEDDING
    workspace = write("/workspaces", dict(title=wedding.title, eventType=wedding.kind, partnerOneName="Ana",
                      partnerTwoName="Mihai", location=wedding.location, eventDate=wedding.date,
                      timezone="Europe/Bucharest"))["id"]
    menu.verify(owner, workspace)
    base = "/workspaces/" + workspace
    boot = qa.api._request(owner, base + "/bootstrap")
    require(boot["workspace"]["id"] == workspace and boot["workspace"]["currency"] == "RON"
            and {"planning.read", "budget.read", "budget.write", "expense.read", "expense.write", "payment.read",
                 "payment.write", "payment.confirm", "contract.read", "document.read"}
            <= set(boot["membership"]["capabilities"]), "Acces sau monedă incorectă.")
    require(qa.api._request(owner, base + "/budget")["plan"] is None, "Buget preexistent.")
    write(base + "/budget", dict(name="Buget nuntă", targetTotalMinor=TOTAL, contingencyPercent=0,
                                status="ACTIVE"), "PUT")
    now = datetime.now(timezone.utc).replace(microsecond=0)
    def instant(days):
        return (now + timedelta(days=days)).isoformat().replace("+00:00", "Z")

    for i, (name, label, amount) in enumerate(ROWS):
        group = write(base + "/budget/categories", dict(name=name, allocatedMinor=amount, position=i))
        item = write(base + "/budget/items", dict(categoryId=group["id"], name=label,
                     estimatedMinor=amount, committedMinor=amount))
        schedule = write(base + "/payment-schedules", dict(budgetItemId=item["id"], name="Tranșă " + label,
                         amountMinor=amount, currency="RON", dueAt=instant(30 + i * 7), sequence=1))
        if i == 0:
            # Only the manual ledger. A recorded payment must not count as settled before confirmation.
            entry = write(base + "/payments", dict(budgetItemId=item["id"], paymentScheduleEntryId=schedule["id"],
                          amountMinor=PAID, currency="RON", paidAt=instant(0), method="CASH", reference="M085"))
            require(entry["status"] == "RECORDED" and
                    qa.api._request(owner, base + "/budget")["summary"]["paidMinor"] == 0,
                    "Plata a fost contabilizată înainte de confirmare.")
            confirmed = write(base + "/payments/" + entry["id"] + "/transitions",
                              dict(transition="CONFIRM", reason="Verificare locală M085"), version=entry["version"])
            require(confirmed["id"] == entry["id"] and confirmed["status"] == "CONFIRMED",
                    "Confirmarea contabilă lipsește.")
    return base


def readback(owner, base):
    data = qa.api._request(owner, base + "/budget")
    payments = qa.api._request(owner, base + "/payments")["items"]
    schedules = qa.api._request(owner, base + "/payment-schedules")["items"]
    require(qa.api._request(owner, base + "/expenses")["items"] == [], "Cheltuială salvată după anulare.")
    summary = data["summary"]
    require(data["plan"]["currency"] == "RON" and summary["targetTotalMinor"] == TOTAL
            and summary["allocatedMinor"] == summary["committedMinor"] == PAID + DUE
            and summary["paidMinor"] == PAID and summary["outstandingMinor"] == DUE
            and summary["remainingMinor"] == TOTAL - PAID - DUE, "Totaluri diferite de M085.")
    require(len(data["categories"]) == len(data["items"]) == len(schedules) == len(ROWS)
            and all(base == "/workspaces/" + row["workspaceId"] for row in
                    (data["plan"], *data["categories"], *data["items"], *schedules, *payments)),
            "Poziții lipsă sau din alt eveniment.")
    payment, = payments
    for i, (name, label, amount) in enumerate(ROWS):
        group = data["categories"][i]
        item, = (v for v in data["items"] if v["categoryId"] == group["id"])
        schedule, = (v for v in schedules if v["budgetItemId"] == item["id"])
        require(group["name"] == name and item["name"] == label and schedule["name"] == "Tranșă " + label
                and group["allocatedMinor"] == item["committedMinor"] == schedule["amountMinor"] == amount
                and item["paidMinor"] == schedule["paidMinor"] == (PAID if i == 0 else 0)
                and item["status"] != "CANCELLED" and schedule["currency"] == "RON", "Categorie sau tranșă diferită.")
        if i == 0:
            require(payment["budgetItemId"] == item["id"] and payment["paymentScheduleEntryId"] == schedule["id"]
                    and payment["status"] == "CONFIRMED" and payment["entryType"] == "PAYMENT"
                    and payment["currency"] == "RON" and payment["amountMinor"] == PAID,
                    "Plată lipsă sau în altă categorie.")
    record("ledger", total=TOTAL, paid=PAID, due=DUE, unallocated=TOTAL - PAID - DUE, expenses=0, categories=len(ROWS))
    return data, payments, schedules


def overview(config, filename):
    nodes = w.wait_page("Buget", c.TITLE, "Buget total", "CATEGORII", "Plăți", "Acte")
    capture(nodes, filename, config)
    viewport, tabs = menu.navigation(nodes, "Buget", config)
    texts = [n.get("text") for n in nodes if n.get("text")]
    for label, amount in (("Buget total", TOTAL), ("Achitat", PAID), ("De plată", DUE),
                          ("Nealocat", TOTAL - PAID - DUE)):
        require(texts[texts.index(label) + 1] == money(amount), "Eticheta și suma nu corespund.")
    require("Alocat liber" not in texts, "Alocare liberă neașteptată.")
    previous = texts.index("CATEGORII")
    for name, _, amount in ROWS:
        start = texts.index(name)
        require(previous < start and money(amount) in texts[start + 1:start + 3],
                "Categorie lipsă, în altă ordine sau cu altă alocare.")
        previous = start
    plus, = [n for n in nodes if n.get("content-desc") == PLUS]
    require(plus.get("clickable") == "true", "Adăugarea nu este activă.")
    controls = {key: next(n for n in nodes if n.get("text") == key) for key in ("Plăți", "Acte")}
    controls[PLUS] = plus
    record("overview", png=filename, controls={k: menu.measure(v, viewport, config) for k, v in controls.items()})
    return controls, tabs


def return_from_files(source, nodes):
    if source == "documente":
        back, = [n for n in nodes if n.get("content-desc") == "Înapoi"]
        menu.tap(back)
    else:
        c.back()
    deadline = monotonic() + 24
    while monotonic() < deadline:
        nodes = [n for n in c.local.snapshot() if n.get("package") == c.local.PKG]
        texts = {n.get("text") for n in nodes}
        if "Buget total" in texts and "CATEGORII" in texts:
            record("return-files", source=source, destination="Buget")
            return True
        if {"Mai mult", "ORGANIZARE", "Caută în eveniment"} <= texts:
            capture(nodes, f"M085-{source}-intoarcere-gresita.png", BASE)
            record("return-files", source=source, destination="Mai mult")
            menu.tap(menu.navigation(nodes, "Mai mult", BASE)[1]["Buget"])
            return False
        sleep(.3)
    require(False, "Destinație necunoscută după Acte.")


def search_budget(owner, base, initial):
    c.step("M055 · poziție și tranșă achitate parțial")
    category, title, total = ROWS[0]
    item, = (row for row in initial[0]["items"] if row["name"] == title)
    schedule, = (row for row in initial[2] if row["budgetItemId"] == item["id"])
    require(item["status"] == schedule["status"] == "PARTIALLY_PAID", "Starea inițială nu este parțială.")
    installment = schedule["name"]
    expected = {
        "budget_item": (item["id"], title, "Buget · partially_paid", "/budget?item=" + item["id"]),
        "payment_schedule": (schedule["id"], installment, "Plată · partially_paid",
                             "/payments?schedule=" + schedule["id"]),
    }
    query, status = "Sal", "Achitată parțial"
    balance = money(total - PAID)
    labels = ["BUGET", title, status, "PLĂȚI", installment, status, balance]

    def audit():
        items = qa.api._request(owner, base + "/search?q=" + query)["items"]
        own = [r for r in items if r["type"] in expected]
        require(len(own) == 2 and {r["type"]: (r["id"], r["title"], r["subtitle"], r["href"])
                                   for r in own} == expected, "Identitatea sau starea rezultatelor diferă.")
        return len(items) == len(own)

    def results(filename):
        nodes = w.wait_page("Căutare", query)
        field, = c.rotation.fields(nodes)
        require(field.get("text") == query, "Termenul căutării nu s-a păstrat.")
        # Published vendors may precede the two private rows. Never log their text or capture them.
        deadline = monotonic() + 26
        while monotonic() < deadline:
            texts = [n.get("text") for n in nodes if n.get("class") == "android.widget.TextView"]
            rows = {}
            for node in nodes:
                if node.get("clickable") != "true":
                    continue
                values = [child.get("text") for child in node.iter("node") if child.get("text")]
                if values in ([title, status], [installment, status, balance]):
                    rows[values[0]] = node
            scroll = next((n for n in nodes if n.get("class") == "android.widget.ScrollView"
                           and n.get("scrollable") == "true"), None)
            bottom = min(1025, menu.bounds(scroll)[3] - 1) if scroll is not None else 1025
            if len(rows) == 2 and "BUGET" in texts and menu.bounds(rows[installment])[3] <= bottom:
                index = texts.index("BUGET")
                require(texts[index:index + len(labels)] == labels, "Grupe, titluri sau stări incorecte.")
                for row in rows.values():
                    menu.measure(row, (0, 0, 500, bottom), BASE)
                allowed = {"", "Înapoi", "Căutare", query, "Caută în eveniment", "Șterge căutarea", "×",
                           "Rest de plată · " + balance, *labels}
                if only_own and all(n.get(k, "") in allowed for n in nodes for k in ("text", "content-desc", "hint")):
                    capture(nodes, filename, BASE)
                return rows
            if scroll is not None:
                c.local.shell("input", "swipe", "482", "800", "482", "500", "650")
            sleep(.4)
            nodes = [n for n in c.local.snapshot() if n.get("package") == c.local.PKG]
        require(False, "Poziția și tranșa localizate nu sunt accesibile împreună.")

    only_own = audit()
    w.enter_more()
    c.click("Caută în eveniment")
    w.wait_page("Căutare", "Caută")
    c.fill("Caută în eveniment", query)
    c.click("Caută")
    rows = results("M055-budget.png")
    item_markers = (category, money(total), "Angajat · " + money(total), "Achitat · " + money(PAID))
    schedule_markers = (money(total - PAID), status, "Total · " + money(total), "Achitat · " + money(PAID),
                        category, title)
    for label, name, markers in ((title, "item", item_markers), (installment, "schedule", schedule_markers)):
        c.step("M055 · deschidere și revenire din " + label)
        menu.tap(rows[label])
        detail = w.wait_page(label, *markers)
        capture(detail, "M055-" + name + ".png", BASE)
        c.back()
        rows = results("M055-after-" + name + ".png")
        record("search-return", source=name, query=query, partial=True, total=total, paid=PAID)

    def installments(filename):
        nodes = w.wait_page("Tranșe", "Total · " + title, installment, "Suma corespunde",
                            "Înapoi la poziția de buget")
        row, = [n for n in nodes if n.get("clickable") == "true"
                and any(child.get("text") == installment for child in n.iter("node"))]
        texts = [n.get("text", "") for n in row.iter("node")]
        require([value for value in texts if value.endswith(" RON")] == [money(total)]
                and any(value.startswith(status + " · ") for value in texts),
                "Valoarea nominală sau starea tranșei s-a schimbat.")
        scroll, = [n for n in nodes if n.get("class") == "android.widget.ScrollView"]
        menu.measure(row, menu.bounds(scroll), BASE)
        capture(nodes, filename, BASE)
        return row

    c.step("M055 · revenire din detaliu prin Tranșe și poziție la căutarea inițială")
    menu.tap(rows[title])
    w.wait_page(title, *item_markers, "Tranșe")
    c.click("Tranșe")
    menu.tap(installments("M055-installments.png"))
    capture(w.wait_page(installment, *schedule_markers), "M055-nested-schedule.png", BASE)
    c.back()
    installments("M055-back-installments.png")
    c.back()
    capture(w.wait_page(title, *item_markers, "Tranșe"), "M055-back-item.png", BASE)
    c.back()
    results("M055-after-installments.png")
    record("search-return", source="installments", query=query, backSteps=3, total=total, paid=PAID)
    audit()
    c.back()
    menu.tap(menu.navigation(w.more(), menu.MORE, BASE)[1][menu.HOME])


def exercise(owner):
    require(menu.ui.display() == BASE and not menu._access.bound(), "Profil inițial diferit.")
    base = seed(owner)
    initial = readback(owner, base)
    c.sign_in(expected=menu.events.LIST)
    w.wait_page(menu.events.LIST, c.TITLE, menu.WEDDING.display_date, menu.WEDDING.location)
    c.click(c.TITLE)
    c.step("M085 · buget cu alocări, angajamente și plată parțială")
    menu.tap(menu.home(BASE)["Buget"])
    controls, _ = overview(BASE, "M085.png")

    c.step("M085 · plus, alegerea categoriei și renunțare la poziție")
    menu.tap(controls[PLUS])
    nodes = c.screen("Categorie")
    require({name for name, _, _ in ROWS} <= {n.get("text") for n in nodes}, "Opțiuni lipsă.")
    capture(nodes, "M085-plus.png", BASE)
    c.rotation.tap(c.rotation.label(nodes, "Foto și video"))
    nodes = c.screen("Poziție și furnizor")
    require(any(n.get("text") == "Fotografie · " + money(600_000) for n in nodes), "Poziție incorectă.")
    capture(nodes, "M085-pozitie.png", BASE)
    c.dialog_button("Renunță")
    controls, _ = overview(BASE, "M085-anulare.png")
    require(readback(owner, base) == initial, "Anularea a schimbat bugetul.")

    c.step("M085 · scadențe, istoric și revenire")
    menu.tap(controls["Plăți"])
    nodes = w.wait_page("Plăți", "De plată", "Scadențe rămase · 3", money(DUE),
                        *("Tranșă " + label for _, label, _ in ROWS))
    capture(nodes, "M085-plati.png", BASE)
    c.click("Înregistrate")
    nodes = w.wait_page("Plăți", "Total confirmat după ajustări", money(PAID), "Sală")
    require(any(" · Confirmată · " in n.get("text", "") for n in nodes), "Stare incorectă în istoric.")
    capture(nodes, "M085-istoric.png", BASE)
    c.back()
    _, tabs = overview(BASE, "M085-dupa-plati.png")
    menu.tap(tabs[menu.HOME])
    menu.home(BASE)

    c.step("M085 · recitire pe profilul înalt")
    try:
        menu.ui.configure(menu.PHONE)
        menu.tap(menu.home(menu.PHONE)["Buget"])
        _, tabs = overview(menu.PHONE, "M085-1224x2700.png")
        menu.tap(tabs[menu.HOME])
        menu.home(menu.PHONE)
    finally:
        menu.ui.configure(BASE)
        record("restored", config=menu.ui.display())

    c.step("M085 · Acte și destinația la revenire")
    menu.tap(menu.home(BASE)["Buget"])
    controls, _ = overview(BASE, "M085-restaurat.png")
    direct = True
    for source in ("contracte", "documente"):
        c.step("M085 · revenire din " + source)
        menu.tap(controls["Acte"])
        nodes = w.wait_page("Contracte", "Documente", "Nu am găsit contracte. Contractele apar odată cu rezervările.")
        if source == "documente":
            c.click("Documente")
            nodes = w.wait_page("Documente", "Contracte", "Nu am găsit documente.")
        editor, = [node for node in nodes if node.get("class") == "android.widget.EditText"]
        search, = [node for node in nodes if node.get("content-desc") == "Caută"]
        view = (0, 0, *menu.dimensions(BASE))
        icon = menu.measure(search, view, BASE)
        field = menu.measure(editor, view, BASE)
        require(icon[2] <= field[0] and min(icon[3], field[3]) - max(icon[1], field[1]) >= 60
                and editor.get("enabled") == editor.get("focusable") == "true",
                "Lupa și câmpul activ trebuie să încapă pe același rând.")
        record("search-row", page=source, icon=icon, editor=field)
        capture(nodes, f"M085-{source}.png", BASE)
        returned = return_from_files(source, nodes)
        direct = direct and returned
        route = "dupa" if returned else "redeschis"
        controls, tabs = overview(BASE, f"M085-{route}-{source}.png")
    menu.tap(tabs[menu.HOME])
    menu.home(BASE)
    search_budget(owner, base, initial)
    menu.home(BASE)
    c.back()
    w.wait_page(menu.events.LIST, c.TITLE)
    menu.verify(owner, base.split("/")[-1])
    require(readback(owner, base) == initial, "Registru modificat după navigare.")
    c.click("Deconectare")
    runner.login.welcome()
    runner.login.qa.no_saved_session()
    record("closed", logout=True, ledgerUnchanged=True, directReturn=direct)
    require(direct, "Acte nu revine direct la Buget.")


if __name__ == "__main__":
    if len(sys.argv) != 2:
        sys.exit("Utilizare — android-tab-budget.py OUT")
    c.target = Path(sys.argv[1])
    c.target.mkdir(parents=True, exist_ok=False)
    signal.signal(signal.SIGTERM, lambda *_: sys.exit(143))
    try:
        runner.run(exercise, 1055)
        print("PASS M085 și M055 · registru, Plăți, Acte, căutare, revenire din poziție și tranșă, recitire.")
    except (Exception, SystemExit) as exc:
        lines = [(Path(f.filename).name, f.lineno) for f in traceback.extract_tb(exc.__traceback__)]
        record("failure", error=type(exc).__name__, lines=lines)
        print("FAIL M085", c.stage, type(exc).__name__, lines, flush=True)
        sys.exit(1)
