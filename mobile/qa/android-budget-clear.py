#!/usr/bin/env python3
"""M012 · ștergerea unei estimări stocate simultan ca text și număr."""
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
DISPLAY, EDIT = "12.345,68", "12345,68"


def prepare(owner):
    base, draft = summary.prepare(owner)
    budget = dict(draft["budget"], currency="EUR", budget="12345.68", amount=12345.68,
                  priorities=["Muzica"], flexibility="flexibil", contributors="familii", extra={"origin": "localQa"})
    request = Request(qa.api._BASE + base + "/onboarding", method="PATCH",
                      headers={"Content-Type": "application/json", "If-Match": str(draft["version"]),
                               "X-CSRF-Token": qa.workspace.csrf(owner)},
                      data=json.dumps({"budget": budget}).encode())
    with owner.open(request, timeout=16) as response:
        require(response.status == 200, "M012 — pregătirea sumei a eșuat.")
        initial = json.load(response)["data"]
    require(initial == dict(draft, budget=budget, version=draft["version"] + 1, updatedAt=initial["updatedAt"]),
            "M012 — cele două reprezentări ale estimării lipsesc sau restul schiței diferă.")
    decimals.audit(owner, base, initial, "EUR", 1234568)
    return base, initial


def cleared_row(restart=False):
    if restart:
        decimals.resume.restore_setup(summary.prefs.VERIFY)
        button, _ = c.intents.wait_for(c.local, "Button", summary.prefs.VERIFY, timeout=15)
        require(button.get("clickable") == "true", "M012 — reluare indisponibilă.")
        c.rotation.tap(button)
    nodes = c.screen(summary.prefs.SUMMARY)
    row, = [node for node in nodes if node.get("clickable") == node.get("enabled") == "true"
            and [child.get("text") for child in node.iter("node") if child.get("text")]
            == [decimals.PAGE, "Grădină"]]
    require(summary.TITLE in {n.get("text") for n in nodes} and not any(
        DISPLAY in n.get("text", "") for n in nodes), "M012 — rezumat diferit sau estimare rămasă.")
    return row


def exercise(owner):
    c.step("M012 · estimare în EUR păstrată în ambele câmpuri")
    c.sign_in()
    base, initial = prepare(owner)
    c.rotation.tap(decimals.summary_row(DISPLAY, "EUR", restart=True))
    field, _ = decimals.editor(DISPLAY, "EUR")
    c.capture("M012-clear-before")
    c.rotation.tap(field)
    require(decimals.editor(EDIT, "EUR")[0].get("focused") == "true", "M012 — suma nu se poate edita.")

    c.step("M012 · golire fără salvare automată")
    c.local.shell("input", "keyevent", "KEYCODE_MOVE_END", *(["KEYCODE_DEL"] * len(EDIT)))
    decimals.editor("", "EUR")
    c.capture("M012-clear-empty")
    require(qa.api._request(owner, base + "/onboarding") == initial, "M012 — ștergere prematură.")

    c.step("M012 · o singură salvare, fără estimare și fără buget operațional")
    c.click("Continuă")
    cleared_row()
    c.capture("M012-clear-summary")
    saved = qa.api._request(owner, base + "/onboarding")
    remaining = {key: value for key, value in initial["budget"].items() if key not in ("budget", "amount")}
    require(saved == dict(initial, budget=remaining, version=initial["version"] + 1, updatedAt=saved["updatedAt"]),
            "M012 — estimarea persistă, versiunea diferă sau s-au modificat alte preferințe.")
    decimals.audit(owner, base, saved, "EUR", 0)
    c.note("estimate-cleared", version=saved["version"], budgetKey=False, amountKey=False)

    c.step("M012 · repornire, rezumat numai cu stil și sumă goală")
    row = cleared_row(restart=True)
    c.capture("M012-clear-summary-restarted")
    c.rotation.tap(row)
    decimals.editor("", "EUR")
    c.capture("M012-clear-restarted")
    decimals.audit(owner, base, saved, "EUR", 0)
    summary.audit(owner, base, saved)
    c.failure_logout()
    runner.login.qa.no_saved_session()


if __name__ == "__main__":
    if len(sys.argv) != 2:
        sys.exit("Utilizare — android-budget-clear.py OUT")
    c.target = Path(sys.argv[1])
    c.target.mkdir(mode=0o700, parents=True, exist_ok=False)
    signal.signal(signal.SIGTERM, lambda *_: sys.exit(143))
    try:
        runner.run(exercise, summary.HEIGHT)
        print("PASS M012 · ambele sume eliminate, EUR și preferințe păstrate după repornire.")
    except (Exception, SystemExit) as exc:
        frames = [(Path(f.filename).name, f.lineno) for f in traceback.extract_tb(exc.__traceback__)]
        c.note("failure", error=type(exc).__name__, lines=frames)
        print("FAIL M012", c.stage, type(exc).__name__, frames, flush=True)
        sys.exit(1)
    finally:
        (c.target / "audit.json").write_text(json.dumps(c.diagnostics, ensure_ascii=False, indent=2))
