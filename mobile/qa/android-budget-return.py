"""M012 · inspect a private wedding on all profiles without writing."""
from importlib.util import module_from_spec, spec_from_file_location
from pathlib import Path
import json
import signal
import sys
import traceback

sys.dont_write_bytecode = True
spec = spec_from_file_location("summary", Path(__file__).with_name("android-setup-summary.py"))
summary = module_from_spec(spec)
spec.loader.exec_module(summary)
runner, resume, c, w, qa, require = summary.runner, summary.resume, summary.c, summary.w, summary.qa, summary.require
spec = spec_from_file_location("setup_budget", Path(__file__).with_name("android-setup-budget.py"))
setup_budget = module_from_spec(spec)
spec.loader.exec_module(setup_budget)

def exercise(owner):
    c.step("M012 · stil suplimentar și revenire cu lista de monede deschisă")
    c.sign_in()
    base, saved = summary.prepare(owner)
    c.rotation.tap(summary.reopen()[2])
    c.screen(summary.ROWS[2][0])
    c.click("Tradițional")
    c.click("Mai multe opțiuni")
    setup_budget.check_budget_label(c, "Alte stiluri")
    c.click("Clasic")
    c.fill("Culori preferate", "Verde")
    c.local.shell("input", "keyevent", "KEYCODE_HOME")
    c.sleep(2)
    require(b"Status: ok" in c.local.shell("am", "start", "-W", *runner.login.roles.LAUNCH), "Reluare eșuată.")
    c.sleep(4)
    c.capture("M012-return")
    require(qa.api._request(owner, base + "/onboarding") == saved, "Salvare prematură.")
    require(any(n.get("text") == summary.ROWS[2][0] for n in c.rotation.snapshot()), "Formular pierdut.")
    require(c.controls("Clasic").get("checked") == "true" and
            c.controls("Culori preferate", editor=True).get("text") == "Verde", "Preferințe pierdute.")
    c.capture("M012-options")
    c.controls("Mai puține opțiuni")
    c.click("Mai puține opțiuni")
    c.sleep(1)
    c.step("M012 · schimbarea monedei după revenire")
    setup_budget.check_budget_label(c, "Pasul 3 din 4")
    nodes = c.screen(summary.ROWS[2][0])
    button, = [n for n in nodes if n.get("content-desc") == "Monedă · RON"]
    c.rotation.tap(button)
    c.screen("Monedă")
    c.local.shell("input", "keyevent", "KEYCODE_HOME")
    c.sleep(2)
    require(b"Status: ok" in c.local.shell("am", "start", "-W", *runner.login.roles.LAUNCH), "Reluare eșuată.")
    c.sleep(4)
    c.capture("M012-dialog")
    rows = c.screen("Monedă")
    euro, = [n for n in rows if n.get("text") == "EUR"]
    c.rotation.tap(euro)
    nodes = c.screen(summary.ROWS[2][0])
    c.capture("M012-euro")
    require(any(n.get("content-desc") == "Monedă · EUR" for n in nodes)
            and [n.get("text") for n in c.rotation.fields(nodes)] == ["50.000"]
            and [n.get("text") for n in nodes if n.get("checked") == "true"] == ["Grădină", "Tradițional"],
            "Sumă, monedă sau selecție incorectă.")
    c.click("Continuă")
    c.screen(summary.prefs.SUMMARY)
    result = qa.api._request(owner, base + "/onboarding")
    require(result["version"] == saved["version"]+1 and
            result["budget"] == dict(saved["budget"], currency="EUR") and
            result["style"] == dict(saved["style"], styles=["garden","traditional","classic"], colors="Verde"),
            "Preferințe salvate incorect.")
    summary.audit(owner, base, result)
    c.failure_logout()
    runner.login.qa.no_saved_session()


if __name__ == "__main__":
    c.target = Path(sys.argv[1])
    c.target.mkdir(parents=True, exist_ok=False)
    signal.signal(signal.SIGTERM, lambda *_: sys.exit(143))
    try:
        runner.run(exercise, 1055)
        print("PASS M012 · revenire, stil, culoare și monedă fără conversie.")
    except (Exception, SystemExit) as exc:
        frames = [(Path(f.filename).name, f.lineno) for f in traceback.extract_tb(exc.__traceback__)]
        print("FAIL M012", c.stage, type(exc).__name__, frames, flush=True)
        sys.exit(1)
    finally:
        (c.target / "audit.json").write_text(json.dumps(c.diagnostics, ensure_ascii=False, indent=2))
