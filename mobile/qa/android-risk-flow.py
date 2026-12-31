#!/usr/bin/env python3
"""Private conference: simulate and activate one contingency task."""
from importlib.util import module_from_spec, spec_from_file_location
from pathlib import Path
import json
import signal
import sys
import traceback

sys.dont_write_bytecode = True
HEIGHT = 1054 if sys.argv[2:] == ["detail"] else 1055
spec = spec_from_file_location("private_runner", Path(__file__).with_name("android-budget-flow.py"))
runner = module_from_spec(spec)
spec.loader.exec_module(runner)
c, w, qa, require = runner.c, runner.w, runner.qa, runner.require
RISK = "AvarieSunet"
PLAN = "SunetRezerva"
TASK = "SchimbaMicrofonul"


def exercise(owner):
    c.sign_in()
    base, grants = w.prepare(owner)
    require("risk.write" not in grants, "Gratuit nu trebuie să permită editarea.")
    grants = runner.test_plan(owner, base, "PRO")
    require({"risk.read","risk.write","contingency.read","contingency.write","contingency.approve",
             "contingency.activate","task.read","task.write"} <= grants, "Drepturi incomplete.")
    def get(path):
        return qa.api._request(owner, base + path)
    def no_task():
        require(not get("/tasks")["items"],"Sarcină creată înainte de activare.")
    no_task()
    require(not get("/risks")["items"],"Riscuri preexistente.")
    w.restore()
    w.enter_more()
    c.click("Instrumente și coordonare")
    w.wait_page("Organizare","Calculator")
    c.click("Riscuri")
    c.screen("Nu sunt înregistrate riscuri.")
    c.step("risc pentru evenimentul sintetic")
    c.click("Risc nou")
    c.fill("Titlu",RISK)
    c.fill("Descriere","DefectTehnic")
    c.capture("risk-form", HEIGHT)
    c.click("Verifică scorul")
    c.screen("Scor 1/25")
    require(not get("/risks")["items"],"Salvare înainte de confirmare.")
    c.dialog_button("Salvează")
    w.wait_page(RISK,"Scor 1/25")
    risk, = get("/risks")["items"]
    require(risk["title"] == RISK and risk["score"] == 1,"Scor greșit.")
    c.back()
    c.controls(RISK)
    c.capture("M100", HEIGHT)
    c.click(RISK)
    c.click("Plan de rezervă")
    c.fill("Titlu",PLAN)
    c.fill("Rezumat","RezervaTehnica")
    c.fill("Sarcini de rezervă, câte una pe rând",TASK)
    c.capture("M221", HEIGHT)
    c.click("Salvează planul")
    w.wait_page(PLAN,"Sarcini de rezervă · 1")
    plan, = get("/contingency-plans")["items"]
    resource = "/contingency-plans/" + plan["id"]
    saved = get(resource)
    require(saved["riskId"] == risk["id"] and saved["actions"][0]["title"] == TASK
            and not saved["activations"],"Plan greșit.")
    c.capture("M101", HEIGHT)
    c.step("simulare fără creare de sarcini")
    c.click("Simulează")
    c.screen(PLAN)
    c.controls("Aprobă")
    require(len(get(resource)["simulations"]) == 1,"Simulare absentă.")
    no_task()
    c.fill("Motivul deciziei","TestareSimulare")
    c.click("Aprobă")
    c.dialog_button("Aprobă")
    c.controls("Activează")
    no_task()
    c.step("anulare și o singură activare confirmată")
    c.fill("Motivul deciziei","DefectConfirmat")
    c.click("Activează")
    c.screen("Activează planul?")
    c.capture("confirm-activation", HEIGHT)
    c.dialog_button("Anulează")
    no_task()
    c.click("Activează")
    c.dialog_button("Activează")
    c.read_label("Sarcini create · 1 din 1")
    c.click("Vezi sarcina 1")
    c.screen(TASK)
    w.restore()
    tasks = get("/tasks")["items"]
    require(len(tasks) == 1 and tasks[0]["title"] == TASK and len(get(resource)["activations"]) == 1,
            "Activare sau sarcină absentă ori duplicată.")
    w.assert_empty(owner,base)
    c.click("Schimbă evenimentul")
    w.wait_page("Evenimentele mele",c.TITLE)
    c.click("Deconectare")
    runner.login.welcome()
    runner.login.qa.no_saved_session()


if __name__ == "__main__":
    c.target = Path(sys.argv[1])
    c.target.mkdir(parents=True, exist_ok=False)
    signal.signal(signal.SIGTERM, lambda *_: sys.exit(143))
    try:
        runner.run(exercise, HEIGHT)
        print("PASS risc, simulare, aprobare, anulare, activare și recitire.")
    except (Exception, SystemExit) as exc:
        frames = [f.lineno for f in traceback.extract_tb(exc.__traceback__)]
        c.note("failure", error=type(exc).__name__, lines=frames)
        print("FAIL risc", c.stage, type(exc).__name__, frames)
        sys.exit(1)
    finally:
        (c.target / "audit.json").write_text(json.dumps(c.diagnostics, ensure_ascii=False, indent=2))
