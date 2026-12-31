#!/usr/bin/env python3
"""Private conference, 500 × 1054. Reassess a risk and edit its unactivated plan."""
from importlib.util import module_from_spec, spec_from_file_location
from pathlib import Path
import json
import signal
import sys
import traceback

sys.dont_write_bytecode = True
HEIGHT = 1054
spec = spec_from_file_location("private_runner", Path(__file__).with_name("android-budget-flow.py"))
runner = module_from_spec(spec)
spec.loader.exec_module(runner)
c, w, qa, require = runner.c, runner.w, runner.qa, runner.require
RISK, REASON = "PloaieForum", "AvertizareMeteo"
PLAN, SUMMARY = "MutareSala", "SalaAcoperita"
TASK, DETAIL, EXTRA = "MutaScaune", "PrimulEtaj", "VerificaEcran"
NEW_ACTIONS = "Sarcini de rezervă, câte una pe rând"
HIGH, CRITICAL = "Risc ridicat · 12/25", "Risc critic · 20/25"


def open_risks():
    w.restore()
    w.enter_more()
    c.click("Instrumente și coordonare")
    w.wait_page("Organizare", "Calculator")
    c.click("Riscuri")


def choose(label, current, choice):
    c.click(f"{label} · {current}")
    c.click(str(choice))
    c.controls(f"{label} · {choice}")


def field(label, value):
    require(c.controls(label, editor=True).get("text") == value, "Câmp nerecuperat · " + label)


def history(capture=False):
    c.click("Istoricul evaluărilor (2)")
    nodes = w.wait_page("Istoricul evaluărilor", RISK, CRITICAL, HIGH)
    texts = [n.get("text", "").strip() for n in nodes]
    require(texts.index(CRITICAL) < texts.index(HIGH) and
            any(REASON in text and "Probabilitate 5 · Impact 4" in text
                for text in texts[texts.index(CRITICAL)+1:texts.index(HIGH)]),
            "Ordinea sau motivul reevaluării este incorect.")
    if capture:
        c.capture("M220-history", HEIGHT)
    c.back()
    w.wait_page(RISK, "Scor 20/25")


def exercise(owner):
    c.sign_in()
    base, grants = w.prepare(owner)
    require("risk.write" not in grants, "Gratuit nu trebuie să permită editarea.")
    grants = runner.test_plan(owner, base, "PRO")
    require({"risk.read", "risk.write", "risk.assess", "contingency.read",
             "contingency.write", "task.read"} <= grants, "Drepturi incomplete.")

    def get(path):
        return qa.api._request(owner, base + path)

    def no_task():
        require(not get("/tasks")["items"], "Ciorna a creat sarcini fără activare.")

    no_task()
    require(not get("/risks")["items"] and not get("/contingency-plans")["items"],
            "Evenimentul are riscuri sau planuri preexistente.")
    open_risks()
    c.screen("Nu sunt înregistrate riscuri.")
    c.step("M220 · risc meteo și scor calculat înainte de salvare")
    c.click("Risc nou")
    c.fill("Titlu", RISK)
    choose("Categorie", "Logistică", "Vreme")
    c.fill("Descriere", "Prognoza")
    choose("Probabilitate din 5", 1, 3)
    choose("Impact din 5", 1, 4)
    c.controls(HIGH)
    c.capture("M220", HEIGHT)
    c.click("Verifică scorul")
    c.screen("Scor 12/25")
    require(not get("/risks")["items"], "Salvare înainte de confirmare.")
    c.dialog_button("Salvează")
    w.wait_page(RISK, "Scor 12/25")
    risk, = get("/risks")["items"]
    risk_path = "/risks/" + risk["id"]
    initial = get(risk_path)
    first, = initial["assessments"]
    require(initial["title"] == RISK and initial["category"] == "weather"
            and initial["status"] == "open" and initial["version"] == 1
            and not initial["contingencyPlans"], "Risc inițial greșit.")
    for row in (initial, first):
        require((row["probability"], row["impact"], row["score"], row["level"].lower())
                == (3, 4, 12, "high"), "Scor inițial greșit.")

    c.step("M220 · anulare, reevaluare și istoricul celor două scoruri")
    c.click("Reevaluează")
    c.controls("Impact din 5 · 4")
    c.controls(HIGH)
    c.fill("Motivul reevaluării", REASON)
    choose("Probabilitate din 5", 3, 5)
    c.controls(CRITICAL)
    c.click("Verifică scorul")
    c.screen("Scor 20/25")
    c.dialog_button("Anulează")
    field("Motivul reevaluării", REASON)
    require(get(risk_path) == initial, "Anularea a schimbat riscul.")
    c.click("Verifică scorul")
    c.screen("Scor 20/25")
    c.dialog_button("Salvează")
    w.wait_page(RISK, "Scor 20/25")
    assessed = get(risk_path)
    latest, original = assessed["assessments"]
    require(assessed["version"] == 2 and latest["reason"] == REASON and original == first
            and latest["riskId"] == first["riskId"] == risk["id"], "Istoric greșit.")
    for row in (assessed, latest):
        require((row["probability"], row["impact"], row["score"], row["level"].lower())
                == (5, 4, 20, "critical"), "Reevaluare greșită.")
    history(capture=True)

    c.step("M221 · ciornă asociată riscului și editare anulată")
    c.click("Plan de rezervă")
    c.fill("Titlu", PLAN)
    c.fill("Rezumat", SUMMARY)
    c.fill(NEW_ACTIONS, TASK)
    c.click("Salvează planul")
    w.wait_page(PLAN, "Sarcini de rezervă · 1")
    plan, = get("/contingency-plans")["items"]
    resource = "/contingency-plans/" + plan["id"]
    saved = get(resource)
    action, = saved["actions"]
    trigger, = saved["triggers"]
    require(saved["version"] == 1 and saved["status"] == "draft" and saved["riskId"] == risk["id"]
            and action["title"] == TASK and not action["description"] and action["position"] == 0
            and trigger["triggerType"] == "MANUAL" and not saved["activations"]
            and not saved["simulations"], "Ciornă inițială greșită.")
    no_task()
    c.click("Editează ciorna")
    field("Titlu", PLAN)
    field("Rezumat", SUMMARY)
    field("Sarcina 1", TASK)
    c.fill("Detalii pentru sarcina 1", DETAIL)
    c.fill(NEW_ACTIONS, EXTRA)
    c.controls("Sarcini noi · 1")
    c.capture("M221", HEIGHT)
    c.click("Salvează planul")
    c.screen("Actualizezi ciorna?")
    c.dialog_button("Anulează")
    field(NEW_ACTIONS, EXTRA)
    require(get(resource) == saved, "Anularea a modificat ciorna.")
    no_task()

    c.step("M221 · actualizare confirmată fără simulare sau activare")
    c.click("Salvează planul")
    c.screen("Actualizezi ciorna?")
    c.dialog_button("Salvează")
    w.wait_page(PLAN, "Sarcini de rezervă · 2")
    c.inspect_controls([TASK, DETAIL, EXTRA])
    updated = get(resource)
    require(updated["version"] == 2 and updated["status"] == "draft"
            and all(updated[key] == saved[key] for key in ("id", "riskId", "title", "summary", "triggers"))
            and not updated["simulations"] and not updated["activations"]
            and [(a["position"], a["title"], a["description"]) for a in updated["actions"]]
            == [(0, TASK, DETAIL), (1, EXTRA, None)], "Editarea nu a păstrat planul sau sarcinile.")
    no_task()

    c.step("M220 și M221 · istoric și ciornă după repornire")
    open_risks()
    w.wait_page("Riscuri", RISK)
    c.click(RISK)
    w.wait_page(RISK, "Scor 20/25")
    history()
    c.click(PLAN)
    w.wait_page(PLAN, "Sarcini de rezervă · 2")
    c.click("Editează ciorna")
    field("Sarcina 1", TASK)
    field("Detalii pentru sarcina 1", DETAIL)
    field("Sarcina 2", EXTRA)
    c.capture("M221-restored", HEIGHT)
    c.click("Păstrează sarcina 1")
    c.click("Salvează planul")
    nodes = c.screen("Actualizezi ciorna?")
    require(any("1 eliminat" in n.get("text", "") for n in nodes),
            "Eliminarea nu apare în sumar.")
    c.dialog_button("Anulează")
    c.controls("Salvează planul")
    c.back()
    w.wait_page(PLAN, "Sarcini de rezervă · 2")
    require(get(resource) == updated and get(risk_path)["assessments"] == assessed["assessments"]
            and [r["id"] for r in get("/risks")["items"]] == [risk["id"]]
            and [p["id"] for p in get("/contingency-plans")["items"]] == [plan["id"]],
            "Date pierdute sau duplicate după repornire.")
    no_task()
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
        runner.run(exercise, HEIGHT)
        print("PASS M220–221 istoric, ciornă, anulare și recitire fără activare.")
    except (Exception, SystemExit) as exc:
        frames = [f.lineno for f in traceback.extract_tb(exc.__traceback__)]
        c.note("failure", error=type(exc).__name__, lines=frames)
        print("FAIL M220–221", c.stage, type(exc).__name__, frames)
        sys.exit(1)
    finally:
        (c.target / "audit.json").write_text(json.dumps(c.diagnostics, ensure_ascii=False, indent=2))
