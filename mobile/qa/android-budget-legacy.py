#!/usr/bin/env python3
"""M012 · confirmarea unei estimări vechi înainte de finalizare, fără generare de plan."""
from importlib.util import module_from_spec, spec_from_file_location
import json
from pathlib import Path
import signal
import sys
import traceback
from urllib.request import Request

sys.dont_write_bytecode = True
spec = spec_from_file_location("decimals", Path(__file__).with_name("android-budget-decimals.py"))
decimals = module_from_spec(spec)
spec.loader.exec_module(decimals)
runner, summary, c, qa, require = decimals.runner, decimals.summary, decimals.c, decimals.qa, decimals.require
DISPLAY = "123,45"
NOTICE = "Confirmă suma pentru a păstra zecimalele."
CONSENT = "Permite serviciului AI să folosească detaliile evenimentului pentru plan"


def prepare(owner):
    base, draft = summary.prepare(owner)
    budget = dict(draft["budget"], currency="EUR", budget=DISPLAY, priorities=["Muzica", 4],
                  flexibility="flexibil", contributors="familii", extra={"origin": "localQa"})
    style = dict(draft["style"], colors=["Verde", "Alb"], avoid=["Rustic", "Boem"], extra=["localQa"])
    request = Request(qa.api._BASE + base + "/onboarding", method="PATCH",
                      headers={"Content-Type": "application/json", "If-Match": str(draft["version"]),
                               "X-CSRF-Token": qa.workspace.csrf(owner)},
                      data=json.dumps(dict(budget=budget, style=style)).encode())
    with owner.open(request, timeout=16) as response:
        require(response.status == 200, "M012 — pregătirea schiței vechi a eșuat.")
        initial = json.load(response)["data"]
    require(initial == dict(draft, budget=budget, style=style, version=draft["version"] + 1,
                            updatedAt=initial["updatedAt"]), "M012 — schița inițială diferă.")
    # Number("123,45") nu produce o sumă finită în proiecția serviciului.
    decimals.audit(owner, base, initial, "EUR", 0)
    return base, initial


def no_consent():
    box = c.controls(CONSENT)
    require(box.get("class") == "android.widget.CheckBox" and box.get("checked") == "false",
            "M012 — consimțământul AI nu este dezactivat.")
    c.note("consent", selected=False)


def exercise(owner):
    c.step("M012 · sumă cu virgulă și liste în schița veche")
    c.sign_in()
    base, initial = prepare(owner)
    decimals.summary_row(DISPLAY, "EUR", restart=True)
    c.capture("M012-legacy-summary")
    no_consent()
    generate = c.controls(summary.GENERATE)
    require(generate.get("class") == "android.widget.Button" and generate.get("clickable") == "true",
            "M012 — acțiunea de generare nu este disponibilă.")
    c.capture("M012-legacy-generate")

    c.step("M012 · revenire la sumă fără finalizare sau salvare")
    c.rotation.tap(generate)
    nodes = c.screen(NOTICE)
    require(any(n.get("text") == "Pasul 3 din 4" for n in nodes), "M012 — confirmarea nu apare în formular.")
    decimals.editor(DISPLAY, "EUR")
    c.capture("M012-legacy-confirm")
    decimals.audit(owner, base, initial, "EUR", 0)
    summary.audit(owner, base, initial)

    c.step("M012 · confirmarea sumei fără modificarea listelor")
    c.click("Continuă")
    decimals.summary_row(DISPLAY, "EUR")
    c.capture("M012-legacy-saved")
    no_consent()
    saved = qa.api._request(owner, base + "/onboarding")
    require(saved == dict(initial, budget=dict(initial["budget"], budget="123.45"),
                          version=initial["version"] + 1, updatedAt=saved["updatedAt"]),
            "M012 — valoare, liste, stare sau versiune incorectă la salvare.")
    decimals.audit(owner, base, saved, "EUR", 12345)
    c.note("confirmed", version=saved["version"], preservedLists=["colors", "avoid", "priorities"])

    c.step("M012 · repornire și recitire fără altă scriere")
    c.rotation.tap(decimals.summary_row(DISPLAY, "EUR", restart=True))
    decimals.editor(DISPLAY, "EUR")
    require(not any(n.get("text") == NOTICE for n in c.screen("Pasul 3 din 4")),
            "M012 — suma deja corectată cere din nou confirmare.")
    c.capture("M012-legacy-restarted")
    decimals.audit(owner, base, saved, "EUR", 12345)
    summary.audit(owner, base, saved)
    c.failure_logout()
    runner.login.qa.no_saved_session()


if __name__ == "__main__":
    if len(sys.argv) != 2:
        sys.exit("Utilizare — android-budget-legacy.py OUT")
    c.target = Path(sys.argv[1])
    c.target.mkdir(mode=0o700, parents=True, exist_ok=False)
    signal.signal(signal.SIGTERM, lambda *_: sys.exit(143))
    try:
        runner.run(exercise, summary.HEIGHT)
        print("PASS M012 · 123,45 EUR și liste păstrate, fără finalizare sau consimțământ AI.")
    except (Exception, SystemExit) as exc:
        frames = [(Path(f.filename).name, f.lineno) for f in traceback.extract_tb(exc.__traceback__)]
        c.note("failure", error=type(exc).__name__, lines=frames)
        print("FAIL M012", c.stage, type(exc).__name__, frames, flush=True)
        sys.exit(1)
    finally:
        (c.target / "audit.json").write_text(json.dumps(c.diagnostics, ensure_ascii=False, indent=2))
