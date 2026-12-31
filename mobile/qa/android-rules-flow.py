#!/usr/bin/env python3
"""M097–099, private localQa conference. Never execute a rule or create a payment."""
from importlib.util import module_from_spec, spec_from_file_location
from pathlib import Path
from urllib.request import Request
from uuid import UUID
import json
import signal
import sys
import traceback
from time import monotonic, sleep

sys.dont_write_bytecode = True
spec = spec_from_file_location("rules_runner", Path(__file__).with_name("android-budget-flow.py"))
runner = module_from_spec(spec)
spec.loader.exec_module(runner)
c, w, qa, require = runner.c, runner.w, runner.qa, runner.require
RULE = "ControlLocal"
MESSAGE = "Revizuire"
RULES = "/automation-rules"


def replace_number(label, old, new):
    node = c.controls(label, editor=True)
    require(node.get("text") == old, "Valoare inițială neașteptată.")
    c.rotation.tap(node)
    c.local.shell("input", "keyevent", "KEYCODE_MOVE_END", *(["KEYCODE_DEL"] * len(old)))
    c.fill(label, new)


def open_tools():
    w.restore()
    w.enter_more()
    c.click("Instrumente și coordonare")
    w.wait_page("Organizare", "Calculator")


def calculator():
    c.step("M097 validare și calcul în lei")
    c.click("Calculator")
    w.wait_page("Unelte", "Calculator", "Buget", "Persoane")
    c.fill("Buget", "0")
    c.fill("Persoane", "80")
    c.click("Calculează")
    c.screen("0 lei")
    replace_number("Persoane", "80", "0")
    c.click("Calculează")
    count = c.controls("Persoane", editor=True)
    require(count.get("text") == "0" and count.get("focused") == "true"
            and not any(n.get("text", "").endswith(" lei") for n in c.rotation.snapshot()),
            "Rezultat afișat sau câmp nevalidat pentru zero persoane.")
    c.capture("M097-zero")
    replace_number("Persoane", "0", "80")
    replace_number("Buget", "0", "50000")
    c.click("Calculează")
    c.screen("625 lei")
    c.capture("M097")


def exercise(owner):
    c.sign_in()
    base, grants = w.prepare(owner)
    require("automation.write" not in grants, "Acces neașteptat pe planul gratuit.")
    grants = runner.test_plan(owner, base, "PRO")
    require({"automation.read", "automation.write", "automation.activate", "automation.pause",
             "automation.view_executions", "budget.read", "payment.read"} <= grants,
            "Drepturi incomplete pentru test.")

    def get(path):
        return qa.api._request(owner, base + path)

    def verify_empty():
        guests = get("/guests")
        require(not guests["items"] and guests["summary"]["totalGuests"] == 0
                and not get("/payment-schedules")["items"] and not get("/payments")["items"]
                and not get("/tasks")["items"], "Evenimentul nu este gol.")
        w.assert_empty(owner, base)

    verify_empty()
    # Both automatic notices are projected asynchronously after event creation.
    deadline = monotonic() + 50
    while True:
        baseline = get("/notifications")["items"]
        if {"onboarding", "workspace"} <= {n["kind"] for n in baseline}:
            break
        require(monotonic() < deadline, "Notificările de configurare nu au fost procesate.")
        sleep(.8)
    notifications = {n["id"] for n in baseline}
    c.note("baseline", notices=len(notifications))
    require(not get(RULES)["items"] and get("/budget")["plan"] is None, "Date preexistente.")
    open_tools()
    calculator()
    c.step("M099 memento existent doar la crearea unei tranșe")
    c.click("Automatizări")
    w.wait_page("Automatizări", "Memento de plată", "Nu ai reguli configurate.")
    c.click("Memento de plată")
    w.wait_page("Termene de plată", "Cu 24 de ore înainte de scadență")
    c.capture("M099")
    c.controls("Nu ai tranșe de plată.")
    require(not get(RULES)["items"] and not get("/payment-schedules")["items"],
            "Mementoul a creat o regulă sau o tranșă.")
    c.back()
    nodes = w.wait_page("Automatizări", "Nu ai reguli configurate.")
    c.step("M098 regulă manuală fără execuții")
    require(any(n.get("content-desc") == "Creează automatizare" and n.get("clickable") == "true"
                and n.get("enabled") == "true" for n in nodes), "Lipsește comanda din antet.")
    create = c.visible_control(nodes, "Creează automatizare")
    require(create is not None and create.get("clickable") == "true", "Butonul de jos nu este vizibil.")
    c.rotation.tap(create)
    w.wait_page("Regulă nouă", "Nume", "Mesaj")
    c.fill("Nume", RULE)
    c.fill("Mesaj", MESSAGE)
    c.controls("Când · La cerere")
    c.controls("Acțiune · Notificare pentru cel care execută")
    c.click("Salvează")
    w.wait_page(RULE, "Ciornă", "La cerere", "Notificare", MESSAGE)
    c.inspect_text("Execuția necesită aprobare.")
    row, = get(RULES)["items"]
    rule_id = str(UUID(row["id"]))
    route = RULES + "/" + rule_id

    def verify(status, version):
        listed, = get(RULES)["items"]
        rule = get(route)
        action, = rule["actions"]
        require(rule == listed and rule["id"] == rule_id and rule["name"] == RULE
                and rule["status"] == status and rule["version"] == version
                and rule["triggerType"] == "MANUAL" and not rule["conditions"]
                and rule["requiresApproval"] is True and rule["lastExecutedAt"] is None
                and action["workspaceId"] == base.split("/")[-1] and action["ruleId"] == rule_id
                and action["actionType"] == "CREATE_NOTIFICATION" and action["position"] == 0
                and action["configuration"]["title"] == MESSAGE and not get(route + "/executions")["items"],
                "Stare, versiune sau acțiune neașteptată.")
        c.note("verified", status=status, version=version, executions=0)

    def stop_if_interrupted():
        rule = get(route)
        if rule["status"] != "active":
            return
        require(rule["id"] == rule_id and rule["name"] == RULE and rule["triggerType"] == "MANUAL",
                "Identitatea regulii nu corespunde.")
        version = rule["version"]
        request = Request(qa.api._BASE + base + "/automations/" + rule_id + "/pause",
                          method="POST", data=json.dumps({"version": version}).encode(),
                          headers={"Content-Type": "application/json", "If-Match": str(version),
                                   "X-CSRF-Token": qa.workspace.csrf(owner)})
        with owner.open(request, timeout=16) as response:
            require(response.status in (200, 201), "Oprirea de rezervă a eșuat.")
        verify("paused", version + 1)
        c.note("cleanup-pause")

    version = row["version"]
    verify("draft", version)
    c.capture("M098-draft")
    runner.current_fixture[2].callback(stop_if_interrupted)
    for button, before, after, label in (
            ("Activează", "draft", "active", "Activ"),
            ("Oprește", "active", "paused", "Oprit")):
        c.step(button + " numai după confirmare")
        c.click(button)
        c.screen(button + " regula")
        c.dialog_button("Anulează")
        c.controls(button)
        verify(before, version)
        c.click(button)
        c.dialog_button(button)
        w.wait_page(RULE, label, "La cerere")
        version += 1
        verify(after, version)
        if after == "active":
            c.back()
            w.wait_page("Automatizări", RULE)
            c.capture("M098")
            c.click(RULE)
            w.wait_page(RULE, "Activ", "La cerere")

    c.step("recitire după repornire")
    open_tools()
    c.click("Reguli automate")
    w.wait_page("Automatizări", RULE)
    c.capture("M098-paused")
    c.click(RULE)
    w.wait_page(RULE, "Oprit", "La cerere")
    c.inspect_text("Istoricul execuțiilor · 0")
    verify("paused", version)
    verify_empty()
    budget = get("/budget")
    require(budget["plan"] is None and not budget["items"], "Buget modificat.")
    after = {n["id"] for n in get("/notifications")["items"]}
    c.note("notice-check", added=len(after - notifications), removed=len(notifications - after))
    require(notifications == after, "Lista notificărilor diferă.")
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
        runner.run(exercise, 1055)
        print("PASS calculator, memento, ciornă, activare, oprire și recitire fără execuții.")
    except (Exception, SystemExit) as exc:
        frames = [f.lineno for f in traceback.extract_tb(exc.__traceback__)]
        c.note("failure", error=type(exc).__name__, lines=frames)
        print("FAIL reguli", c.stage, type(exc).__name__, frames)
        sys.exit(1)
    finally:
        (c.target / "audit.json").write_text(json.dumps(c.diagnostics, ensure_ascii=False, indent=2))
