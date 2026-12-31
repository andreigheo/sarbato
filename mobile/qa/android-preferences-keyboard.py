"""M013 · actual on-screen keyboard, alternative choices, explicit save-and-exit."""
from importlib.util import module_from_spec, spec_from_file_location
import json
from pathlib import Path
import signal
import sys
import traceback

sys.dont_write_bytecode = True


def load(name):
    spec = spec_from_file_location(name, Path(__file__).with_name("android-" + name + ".py"))
    module = module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


p, ime = load("setup-preferences"), load("registration-ime")
c, qa, require = p.c, p.qa, p.require
ANSWER = "FamiliaTest"
EXTRAS = ("Videograf ales", "Organizator contractat", "Invitații create")
OPTIONS = (("Notificări", "Săptămânal", "Doar ce e important"),
           ("Asistent AI", "La cerere", "Proactiv"),
           ("Prioritate", "Bugetul", "Timpul", "Participanții", "Ziua evenimentului"))


def keyboard():
    c.step("M013 · editarea ajutorului cu tastatura deschisă")
    field = c.controls(p.HELPERS, editor=True)
    require(not field.get("text"), "Câmpul trebuie să fie gol.")
    previous = ime.shell("settings", "get", "secure", ime.SETTING)
    require(previous == "0" and ime.SERIAL == c.local.SERIAL and ime.PKG == c.local.PKG, "Profil IME incorect.")
    full = ime.bottom(ime.snapshot())
    try:
        ime.shell("settings", "put", "secure", ime.SETTING, "1")
        ime.tap(ime.snapshot(), "EditText", None)
        ime.wait_for_ime(full)
        ime.shell("input", "text", ANSWER + "x")
        ime.focused(ANSWER + "x", full)
        ime.shell("input", "keyevent", "KEYCODE_DEL")
        nodes = ime.focused(ANSWER, full)
        bounds = ime.bounds(ime.find(nodes, "EditText", ANSWER))
        require(bounds[3] <= ime.ime_top(), "Răspuns acoperit de tastatură.")
        c.note("keyboard", field=bounds, ime=ime.ime_top())
        c.capture("M013-keyboard")
        ime.shell("input", "keyevent", "KEYCODE_BACK")
        c.sleep(.7)
        ime.ime(False)
        require(ime.bottom(ime.snapshot()) == full, "Formular micșorat după închidere.")
    finally:
        ime.shell("settings", "put", "secure", ime.SETTING, previous)
        require(ime.shell("settings", "get", "secure", ime.SETTING) == previous, "Setare IME nerestaurată.")


def exercise(owner):
    c.step("M013 · variantele lungi de răspuns")
    c.sign_in()
    base, initial = p.prepare(owner)
    p.resume.restore_setup(p.RESUME)
    c.click(p.RESUME)
    nodes = p.page(False)
    for label, before, *answers in OPTIONS:
        for answer in answers:
            nodes = p.select((label, before, answer), nodes)
            p.choice(label, answer, nodes)
            before = answer
    c.capture("M013-long")
    c.click("Alte detalii")
    for label in EXTRAS:
        c.rotation.tap(p.check_box(c.controls(label), False))
        p.check_box(c.controls(label), True)
    p.select((p.TIME[0], p.TIME[1], "1–3 ore"))
    keyboard()
    require(qa.api._request(owner, base + "/onboarding") == initial, "Scriere înainte de confirmare.")
    for _ in range(8):
        nodes = c.local.snapshot()
        collapse = c.visible_control(nodes, "Ascunde detaliile")
        if collapse is not None:
            c.rotation.tap(collapse)
            break
        c.local.shell("input", "swipe", "482", "260", "482", "860", "600")
    else:
        raise AssertionError("Secțiunea nu se poate închide.")
    c.sleep(.7)
    c.step("M013 · salvare și ieșire din configurare")
    p.resume.save_exit()
    p.w.wait_page(c.TITLE, p.VERIFY)
    saved = qa.api._request(owner, base + "/onboarding")
    require(saved["version"] == initial["version"] + 1 and saved["status"] == "draft"
            and all(saved[k] == initial[k] for k in p.FIRST)
            and all(saved["existingProgress"].get(k) is True for k in ("video", "planner", "invitations"))
            and not saved["existingProgress"].get("guestList")
            and all(saved["planningPreferences"].get(k) == v for k,v in
                    dict(notifFreq="important", aiLevel="proactiv", concern="ziua",
                         weeklyTime="1-3", helpers=ANSWER).items()), "Alte răspunsuri după salvare.")
    p.resume.restore_setup(p.VERIFY)
    button, _ = c.intents.wait_for(c.local, "Button", p.VERIFY, timeout=15)
    c.rotation.tap(button)
    c.screen(p.SUMMARY)
    c.click(p.GROUP)
    c.screen(p.PAGE)
    for row in OPTIONS:
        p.choice(row[0], row[-1])
    c.capture("M013-long-restored")
    c.click("Alte detalii")
    for label in EXTRAS:
        p.check_box(c.controls(label), True)
    p.choice(p.TIME[0], "1–3 ore")
    require(c.controls(p.HELPERS, editor=True).get("text") == ANSWER, "Răspuns schimbat.")
    c.capture("M013-extras-restored")
    require(qa.api._request(owner, base + "/onboarding") == saved, "A doua scriere la reluare.")
    c.failure_logout()
    c.login.qa.no_saved_session()


if __name__ == "__main__":
    c.target = Path(sys.argv[1])
    c.target.mkdir(mode=0o700, parents=True, exist_ok=False)
    signal.signal(signal.SIGTERM, lambda *_: sys.exit(143))
    try:
        p.runner.run(exercise, p.HEIGHT)
        print("PASS M013 · tastatură, răspunsuri lungi, salvare și reluare.")
    except (Exception, SystemExit) as exc:
        frames = [(Path(f.filename).name, f.lineno) for f in traceback.extract_tb(exc.__traceback__)]
        print("FAIL M013", c.stage, type(exc).__name__, frames, flush=True)
        sys.exit(1)
    finally:
        (c.target / "audit.json").write_text(json.dumps(c.diagnostics, ensure_ascii=False, indent=2))
