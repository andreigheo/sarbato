#!/usr/bin/env python3
"""Android final checklist and export cancellation on a new private event."""
from importlib.util import module_from_spec, spec_from_file_location
from pathlib import Path
import json
import signal
import sys
import traceback

sys.dont_write_bytecode = True
from android_conference_closing import open_row

spec = spec_from_file_location("private_runner", Path(__file__).with_name("android-budget-flow.py"))
runner = module_from_spec(spec)
spec.loader.exec_module(runner)
c, w, qa, require = runner.c, runner.w, runner.qa, runner.require

TASK = "RestituireEcusoane"

def enter():
    w.restore()
    w.enter_more(c.TITLE, "După eveniment")
    c.click("După eveniment")
    return w.wait_page("După eveniment",c.TITLE,"Lista finală")


def choose(label):
    open_row(c, w.wait_page("După eveniment", c.TITLE), label)


def archive_status(owner):
    from runpy import run_path
    measure = run_path(str(Path(__file__).with_name("review-closing.py")))["banner"]
    reference = measure(Path(__file__).resolve().parents[2] / "docs/mobile/referinte/M228.png")
    c.sign_in()
    base, _ = w.prepare(owner, dated=True)
    path = "/me/data-subject-requests"
    initial = qa.api._request(owner, path)["items"]
    for attempt in range(2):
        c.step("M228 · starea serverului " + ("după repornire" if attempt else "înainte de export"))
        open_row(c, enter(), "Arhivă")
        w.wait_page("Arhivă", c.TITLE)
        c.click("Starea evenimentului")
        for refresh in range(2):
            nodes = w.wait_page("Arhivare", c.TITLE, "Eveniment activ")
            require(any(n.get("text", "").startswith("Arhivarea evenimentului nu este disponibilă")
                        for n in nodes), "Lipsește limita serviciului.")
            if not refresh:
                name = "M228-restored" if attempt else "M228"
                c.capture(name, 1056)
                measured = measure(c.target / (name + ".png"))
                c.note("archive-photo", **measured)
                require(all(abs(measured[key] - reference[key]) <= 3 for key in ("top", "bottom"))
                        and measured["bottomMedian"] < 125,
                        "M228 — fotografia depășește antetul sau fundalul întunecat.")
                require(measured["bottomStdDev"] > 2,
                        "M228 — banda de sub text este uniformă. Verifică dacă fotografia este vizibilă.")
                c.click("Verifică starea")
        c.click("Înapoi la exporturi")
        w.wait_page("Arhivă", c.TITLE)
        event, = qa.api._request(owner, "/workspaces")
        require(event["status"] == "active" and base == "/workspaces/" + event["id"]
                and qa.api._request(owner, path)["items"] == initial, "Stare modificată sau export nesolicitat.")
    w.restore()
    w.assert_empty(owner, base)
    c.click("Schimbă evenimentul")
    w.wait_page("Evenimentele mele", c.TITLE)
    c.click("Deconectare")
    runner.login.welcome()
    runner.login.qa.no_saved_session()


def exercise(owner):
    c.sign_in()
    base, grants = w.prepare(owner)
    require({"task.write","task.read"} <= grants, "Rol greșit.")
    enter()
    c.capture("M106")
    c.step("Sarcină nouă în lista finală")
    choose("Lista finală")
    w.wait_page("Lista finală","Nu ai sarcini pentru perioada de după eveniment.")
    c.click("Adaugă la lista finală")
    c.screen("Sarcină după eveniment")
    c.fill("Titlu",TASK)
    c.click("Creează sarcina")
    c.screen("Sarcină")
    c.controls(TASK)
    c.click("Marchează ca finalizată")
    c.controls("Redeschide sarcina")
    c.back()
    w.wait_page("Lista finală","Finalizate · 1 din 1",TASK)
    c.capture("completed")
    task, = qa.api._request(owner,base + "/tasks")["items"]
    require(task["category"] == "post_wedding" and task["status"] == "completed" and task["title"] == TASK,
            "Sarcină diferită.")
    c.step("Recitire după repornire și verificare eligibilitate")
    nodes = enter()
    require({TASK, "Finalizate · 1 din 1"} <= {node.get("text") for node in nodes},
            "Progres absent din sumarul listei finale.")
    c.capture("M106-restored")
    open_row(c, nodes, "Lista finală")
    w.wait_page("Lista finală","Finalizate · 1 din 1",TASK)
    c.back()
    w.wait_page("După eveniment",c.TITLE)
    if "review.read" in grants:
        require(not qa.api._request(owner,base + "/review-eligibilities")["items"],"Rezervare neașteptată.")
        choose("Recenzii")
        w.wait_page("Recenzii","Nu ai încă rezervări eligibile.")
        c.capture("ineligible")
        c.back()
    c.step("M108 · exportul datelor se anulează înainte de trimitere")
    choose("Arhivă")
    w.wait_page("Arhivă",c.TITLE)
    c.capture("M108")
    path = "/me/data-subject-requests"
    initial = qa.api._request(owner,path)["items"]
    c.click("Copie a datelor")
    w.wait_page("Copie a datelor",c.TITLE)
    c.click("Solicită o copie")
    c.dialog_button("Anulează")
    w.wait_page("Copie a datelor",c.TITLE,"Solicită o copie")
    require(qa.api._request(owner,path)["items"] == initial,"Export neașteptat după anulare.")
    c.back()
    w.wait_page("Arhivă",c.TITLE)
    require(qa.api._request(owner,path)["items"] == initial,"Export neașteptat.")
    c.click("Starea evenimentului")
    w.wait_page("Arhivare",c.TITLE)
    c.capture("archive-status")
    require(qa.api._request(owner,base + "/tasks")["items"] == [task],"Sarcina a fost rescrisă.")
    w.restore()
    w.assert_empty(owner, base)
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
        if sys.argv[2:] == ["archive"]:
            runner.run(archive_status, 1056)
            print("PASS M228 · stare activă recitită fără export. Arhivarea nu este disponibilă.")
        else:
            runner.run(exercise)
            print("PASS lista finală, persistență și anulare export.")
    except (Exception, SystemExit) as exc:
        frames = [f.lineno for f in traceback.extract_tb(exc.__traceback__)]
        c.note("failure", error=type(exc).__name__, lines=frames)
        print("FAIL plan", c.stage, type(exc).__name__, frames)
        sys.exit(1)
    finally:
        (c.target / "audit.json").write_text(json.dumps(c.diagnostics, ensure_ascii=False, indent=2))
