#!/usr/bin/env python3
"""Real EUR estimate on a private conference. Only the Android UI creates the budget."""
from importlib.util import module_from_spec, spec_from_file_location
from pathlib import Path
from urllib.request import Request
from uuid import UUID, uuid4
import json
import signal
import sys
import traceback

sys.dont_write_bytecode = True
spec = spec_from_file_location("budget_prefill_runner", Path(__file__).with_name("android-budget-flow.py"))
runner = module_from_spec(spec)
spec.loader.exec_module(runner)
c, w, qa, require = runner.c, runner.w, runner.qa, runner.require
HEIGHT = 1055
RAW, EDIT, DISPLAY, CENTS = "12345.67", "12345,67", "12.345,67 EUR", 1234567
EXPLANATION = "Am preluat estimarea din configurare. Poți modifica suma înainte de salvare."


def conference(owner):
    require(qa.api._request(owner, "/workspaces") == [], "Contul nou nu este gol.")

    def write(path, data, method="POST", version=None):
        headers = {"Content-Type": "application/json", "X-CSRF-Token": qa.workspace.csrf(owner)}
        if method == "POST":
            headers["Idempotency-Key"] = str(uuid4())
        if version is not None:
            headers["If-Match"] = str(version)
        req = Request(qa.api._BASE + path, method=method, headers=headers, data=json.dumps(data).encode())
        with owner.open(req, timeout=16) as response:
            require(response.status in (200, 201), "Pregătire API eșuată.")
            c.note("fixture-write", method=method, status=response.status)
            return json.load(response)["data"]

    event = write("/workspaces", {"title": c.TITLE, "eventType": "conference"})
    base = "/workspaces/" + str(UUID(event["id"]))
    if event["title"] == c.TITLE and c.target.parent.name.startswith("sarbato-registration-"):
        with c.target.with_suffix(".event").open("x", encoding="utf-8") as marker:
            marker.write(c.TITLE + "\n")
    route = base + "/onboarding"
    draft = qa.api._request(owner, route)
    data = {name: {"confirmed": True} for name in (
        "couple", "dateEvents", "location", "guests", "budget", "style", "existingProgress", "planningPreferences")}
    data["couple"].update(title=c.TITLE, eventType="conference", organizerName="EchipaTest")
    data["dateEvents"].update(civil=False, religious=False, reception=False, flexibleDate=True,
                              extraEvents=[w.SESSION], date="")
    data["location"].update(city="Brasov", country="Romania")
    data["budget"].update(currency="EUR", budget=RAW)
    saved = write(route, data, "PATCH", draft["version"])
    done = write(route + "/complete", {}, version=saved["version"])
    require(done["completed"] and done["planGeneration"] == "not_started", "Configurare incompletă.")
    row, = qa.api._request(owner, "/workspaces")
    require(row["id"] == event["id"] and row["role"] == "couple_owner" and row["eventType"] == "conference"
            and row["status"] == "active" and row["title"] == c.TITLE, "Conferință neașteptată.")
    require({"budget.read", "budget.write", "planning.read", "workspace.update", "expense.read", "payment.read"}
            <= set(row["capabilities"]), "Acces incomplet.")
    return base


def audit(owner, base, configured):
    def read(path):
        return qa.api._request(owner, base + path)

    event = read("/bootstrap")["workspace"]
    require(base == "/workspaces/" + event["id"] and event["currency"] == "EUR", "Monedă sau eveniment greșit.")
    draft = read("/onboarding")
    require(draft["status"] == "ready" and draft["budget"]["currency"] == "EUR"
            and draft["budget"]["confirmed"] is True and draft["budget"]["budget"] == RAW,
            "Estimarea din configurare s-a schimbat.")
    commercial = read("/dashboard")["commercial"]
    require(commercial["currency"] == "EUR" and commercial["budget"]["configured"] is configured
            and commercial["budget"]["targetTotalMinor"] == CENTS, "Sumarul nu corespunde bugetului.")
    data = read("/budget")
    require(data["items"] == data["categories"] == [], "Poziții sau categorii create automat.")
    plan, summary = data["plan"], data["summary"]
    if configured:
        require(plan["workspaceId"] == event["id"] and plan["currency"] == "EUR" and plan["status"] == "ACTIVE"
                and plan["targetTotalMinor"] == summary["targetTotalMinor"] == CENTS
                and summary["allocatedMinor"] == summary["estimatedMinor"] == summary["paidMinor"] == 0,
                "Suma, moneda sau soldul bugetului salvat nu corespunde.")
    else:
        require(plan is None and summary is None, "Buget creat fără confirmare.")
    for path in ("/expenses", "/payments", "/payment-schedules", "/guests"):
        require(read(path)["items"] == [], "Cheltuieli, plăți, scadențe sau participanți neașteptați.")
    w.assert_empty(owner, base)
    c.note("verified", configured=configured, currency="EUR", cents=CENTS, expenses=0, payments=0, invitations=0)
    return data


def offer():
    nodes = c.screen("Preia estimarea", "Button")
    require({"Estimarea din configurare", DISPLAY, "Stabilește bugetul"} <= {n.get("text") for n in nodes},
            "Lipsește estimarea sau opțiunea de completare manuală.")


def editor():
    w.wait_page("Bugetul evenimentului", EXPLANATION)
    require(c.controls("Buget total (EUR)", editor=True).get("text") == EDIT, "Suma precompletată diferă.")


def saved_page():
    nodes = w.wait_page("Buget", "Buget total", DISPLAY)
    require(not {"Stabilește bugetul", "Preia estimarea"}.intersection(n.get("text") for n in nodes),
            "Opțiunea de preluare a rămas după salvare.")


def exercise(owner):
    c.sign_in()
    c.step("Conferință finalizată cu estimare în EUR, fără invitații")
    base = conference(owner)
    initial = audit(owner, base, False)
    w.restore()
    c.click("Buget")
    w.wait_page("Buget", c.TITLE)
    offer()
    c.capture("01-estimate", HEIGHT)
    c.step("Preluarea este opțională")
    c.click("Stabilește bugetul")
    w.wait_page("Bugetul evenimentului", c.TITLE)
    require(c.controls("Buget total (EUR)", editor=True).get("text") == "", "Estimare preluată automat.")
    c.back()
    offer()
    c.click("Preia estimarea")
    editor()
    c.capture("02-prefilled", HEIGHT)
    c.step("Anularea confirmării păstrează formularul fără scriere")
    c.click("Salvează")
    c.screen("Salvezi bugetul?")
    c.dialog_button("Anulează")
    editor()
    require(audit(owner, base, False) == initial, "Anularea a schimbat bugetul.")
    c.back()
    offer()
    require(audit(owner, base, False) == initial, "Ieșirea a schimbat bugetul.")
    c.step("Salvare explicită în EUR")
    c.click("Preia estimarea")
    editor()
    c.click("Salvează")
    c.screen("Salvezi bugetul?")
    c.dialog_button("Salvează")
    saved_page()
    c.capture("03-saved", HEIGHT)
    saved = audit(owner, base, True)
    c.step("Recitire după repornire")
    w.restore()
    c.click("Buget")
    saved_page()
    c.capture("04-restored", HEIGHT)
    c.click("Ajustează bugetul")
    w.wait_page("Bugetul evenimentului", c.TITLE)
    require(c.controls("Buget total (EUR)", editor=True).get("text") == EDIT, "Cenți pierduți după repornire.")
    c.back()
    saved_page()
    require(audit(owner, base, True) == saved, "Bugetul s-a modificat după repornire.")
    w.restore()
    c.click("Schimbă evenimentul")
    w.wait_page("Evenimentele mele", c.TITLE)
    c.click("Deconectare")
    runner.login.welcome()
    runner.login.qa.no_saved_session()


if __name__ == "__main__":
    if len(sys.argv) != 2:
        sys.exit(2)
    c.target = Path(sys.argv[1])
    c.target.mkdir(mode=0o700, parents=True, exist_ok=False)
    signal.signal(signal.SIGTERM, lambda *_: sys.exit(143))
    try:
        runner.run(exercise, HEIGHT)
        print("PASS preluare opțională, anulare, salvare și repornire cu 12.345,67 EUR fără cheltuieli sau invitații.")
    except (Exception, SystemExit) as exc:
        frames = [f.lineno for f in traceback.extract_tb(exc.__traceback__)]
        c.note("failure", error=type(exc).__name__, lines=frames)
        print("FAIL estimare EUR", c.stage, type(exc).__name__, frames)
        sys.exit(1)
    finally:
        (c.target / "audit.json").write_text(json.dumps(c.diagnostics, ensure_ascii=False, indent=2))
