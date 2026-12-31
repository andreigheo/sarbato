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

def keyboard():
    spec = spec_from_file_location("ime", Path(__file__).with_name("android-registration-ime.py"))
    ime = module_from_spec(spec)
    spec.loader.exec_module(ime)
    c.step("M012 · corectarea sumei cu tastatura numerică deschisă")
    saved = ime.shell("settings", "get", "secure", ime.SETTING)
    require(saved == "0" and ime.SERIAL == c.local.SERIAL and ime.PKG == c.local.PKG, "Profil IME incorect.")
    initial = ime.snapshot()
    full = ime.bottom(initial)
    try:
        ime.shell("settings", "put", "secure", ime.SETTING, "1")
        ime.tap(initial, "EditText", "50.000")
        ime.wait_for_ime(full)
        ime.focused("50000", full)
        ime.shell("input", "keyevent", "KEYCODE_MOVE_END", "KEYCODE_PERIOD",
                  "KEYCODE_1", "KEYCODE_2", "KEYCODE_3")
        nodes = ime.focused("50000.123", full)
        ime.tap(nodes, "Button", "Salvează și ieși")
        nodes = ime.focused("50000.123", full)
        issue = ime.find(nodes, "TextView", "Introdu o sumă fără separatori de mii, cu cel mult două zecimale.")
        require(issue and ime.bounds(ime.find(nodes, "EditText"))[3] <= ime.bounds(issue)[1]
                and ime.bounds(issue)[3] <= ime.ime_top(), "Eroarea este sub tastatură.")
        c.note("ime-error", issue=ime.bounds(issue), keyboard=ime.ime_top())
        c.capture("M012-ime-invalid")
        ime.shell("input", "keyevent", "KEYCODE_MOVE_END", *(["KEYCODE_DEL"] * 4))
        nodes = ime.focused("50000", full)
        require(not ime.find(nodes, "TextView", issue["text"]), "Eroarea persistă după corectare.")
        c.capture("M012-ime-corrected")
        ime.shell("input", "keyevent", "KEYCODE_BACK")
        c.sleep(.7)
        ime.ime(False)
        require(ime.bottom(ime.snapshot()) == full, "Formularul nu și-a recuperat înălțimea.")
    finally:
        ime.shell("settings", "put", "secure", ime.SETTING, saved)
        require(ime.shell("settings", "get", "secure", ime.SETTING) == saved, "Setarea IME nu a revenit.")


def paste():
    spec = spec_from_file_location("paste", Path(__file__).with_name("android-magic-paste.py"))
    module = module_from_spec(spec)
    spec.loader.exec_module(module)
    module.clipboard("empty")
    for mode, value in (("negative", "-12,34"), ("exponent", "1e3")):
        c.step("M012 · refuz la lipire · " + mode)
        module.clipboard(mode)
        try:
            field, = c.rotation.fields(c.screen("Pasul 3 din 4"))
            c.rotation.tap(field)
            c.local.shell("input", "keyevent", "KEYCODE_MOVE_END", *(["KEYCODE_DEL"] * 9), "KEYCODE_PASTE")
            pasted, = c.rotation.fields(c.screen("Pasul 3 din 4"))
            require(pasted.get("text") == value, "Lipirea a schimbat suma.")
            resume.save_exit()
            c.screen("Introdu o sumă fără separatori de mii, cu cel mult două zecimale.")
            c.capture("M012-paste-" + mode)
        finally:
            module.clipboard("clear-" + mode)
    module.clipboard("empty")


def exercise(owner):
    import android_budget_profiles
    c.step("M012 · profilurile formularului de nuntă")
    c.sign_in()
    base, saved = summary.prepare(owner)
    c.rotation.tap(summary.reopen()[2])
    c.screen(summary.ROWS[2][0])
    c.click("Tradițional")
    c.sleep(.6)
    c.capture("M012")
    if sys.argv[2:] == ["keyboard"]:
        keyboard()
    elif sys.argv[2:] == ["paste"]:
        paste()
    else:
        android_budget_profiles.check(c)
    require(qa.api._request(owner, base + "/onboarding") == saved, "Salvare prematură.")
    c.failure_logout()
    runner.login.qa.no_saved_session()


if __name__ == "__main__":
    c.target = Path(sys.argv[1])
    c.target.mkdir(parents=True, exist_ok=False)
    signal.signal(signal.SIGTERM, lambda *_: sys.exit(143))
    try:
        runner.run(exercise, 1055)
        label = {"keyboard": "tastatură", "paste": "lipire"}.get(sys.argv[2] if len(sys.argv) > 2 else "", "profiluri și TalkBack")
        print(f"PASS M012 · {label} fără rescriere.")
    except (Exception, SystemExit) as exc:
        frames = [(Path(f.filename).name, f.lineno) for f in traceback.extract_tb(exc.__traceback__)]
        print("FAIL M012", c.stage, type(exc).__name__, frames, flush=True)
        sys.exit(1)
    finally:
        (c.target / "audit.json").write_text(json.dumps(c.diagnostics, ensure_ascii=False, indent=2))
