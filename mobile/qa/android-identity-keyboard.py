"""M010 · edit both new-event forms with the docked keyboard, without saving."""
from importlib.util import module_from_spec, spec_from_file_location
import json
from pathlib import Path
import signal
import sys
import traceback

sys.dont_write_bytecode = True


def load(name):
    spec = spec_from_file_location(name, Path(__file__).with_name(f"android-{name}.py"))
    module = module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


types, ime = load("event-types"), load("registration-ime")
c, require = types.c, types.require
FORMS = (
    ("Nuntă", "wedding", (("Primul partener", "AnaQA"), ("Al doilea partener", "MihaiQA"),
                         ("Titlul nunții", "AtelierQA"))),
    ("Conferință", "conference", (("Organizator", "AsociatiaQA"), ("Titlul evenimentului", "AtelierQA"))),
)


def editor(nodes, label):
    field = c.visible_control(nodes, label, editor=True)
    require(ime.reachable(nodes, field), "Editor inaccesibil sau decupat.")
    return field


def focused(value, full):
    nodes = ime.focused(value, full)
    ime.ime(True)
    top = ime.ime_top()
    box = ime.bounds(ime.find(nodes, "EditText", value))
    require(box[3] <= ime.bottom(nodes) <= top < full, "Editor acoperit de tastatură.")
    return nodes, box


def swipe(bottom, *, up):
    # Stay in the ScrollView's right margin, outside editors, checkboxes and actions.
    start, end = 3 * bottom // 4, bottom // 4
    if not up:
        start, end = end, start
    ime.shell("input", "swipe", "482", str(start), "482", str(end), "650")
    c.sleep(.55)


def form(kind, name, fields):
    c.step("M010 · tastatură și derulare · " + kind)
    c.click(kind)
    c.click("Continuă")
    c.screen("Numele și data")
    initial = ime.snapshot()
    full = ime.bottom(initial)
    original = [ime.bounds(editor(initial, label)) for label, _ in fields]
    require(len(c.rotation.fields(initial)) == len(fields), "Formular nepotrivit tipului.")
    c.capture(f"M010-{name}-entry")
    for index, (label, value) in enumerate(fields):
        field = editor(ime.snapshot(), label)
        # Switching the type may retain the common title in this unsaved draft.
        current = field["text"]
        require(not current or (name == "conference" and label == "Titlul evenimentului"
                                and current == value), "Conținut inițial neașteptat.")
        c.rotation.tap(field)
        ime.wait_for_ime(full)
        ime.shell("input", "keyevent", "KEYCODE_MOVE_END")
        ime.shell("input", "text", "x" if current else value + "x")
        focused(value + "x", full)
        ime.shell("input", "keyevent", "KEYCODE_DEL")
        nodes, box = focused(value, full)
        c.note("editor", label=label, bounds=box, bottom=ime.bottom(nodes), keyboard=ime.ime_top())
        c.capture(f"M010-{name}-keyboard-{index + 1}")

    title = fields[-1][1]
    before = box[1]
    scrollable = ime.find(nodes, "ScrollView")["scrollable"] == "true"
    if scrollable:
        swipe(ime.bottom(nodes), up=True)
        nodes, box = focused(title, full)
        require(box[1] < before, "Derularea nu a deplasat formularul.")
    for role, text in (("Button", "Alege data"), ("CheckBox", "Încă nu știm data"),
                       ("Button", "Momentele zilei"), ("Button", "Continuă")):
        require(ime.reachable(nodes, ime.find(nodes, role, text)), "Comandă acoperită la finalul formularului.")
    c.note("scroll", required=scrollable, movement=before - box[1], bottom=ime.bottom(nodes),
           action=ime.bounds(ime.find(nodes, "Button", "Continuă")))
    if scrollable:
        c.capture(f"M010-{name}-keyboard-bottom")
        swipe(ime.bottom(nodes), up=False)
        nodes, restored = focused(title, full)
        require(restored[1] == before and ime.find(nodes, "TextView", "Pasul 1 din 4"),
                "Nu s-a revenit la începutul formularului.")
    ime.shell("input", "keyevent", "KEYCODE_BACK")
    c.sleep(.7)
    ime.ime(False)
    c.screen("Numele și data")
    nodes = ime.snapshot()
    require(ime.bottom(nodes) == full, "Formularul nu și-a recuperat înălțimea.")
    for (label, value), expected in zip(fields, original):
        field = editor(nodes, label)
        require(field["text"] == value and ime.bounds(field) == expected, "Text sau poziție schimbată.")
    c.capture(f"M010-{name}-closed")
    c.back()
    types.picker(kind)
    return scrollable


def exercise(owner):
    types.no_workspace(owner)
    c.sign_in()
    c.click("Creează un eveniment")
    types.picker("Nuntă")
    saved = ime.shell("settings", "get", "secure", ime.SETTING)
    require(saved == "0" and ime.SERIAL == c.local.SERIAL and ime.PKG == c.local.PKG, "Profil IME incorect.")
    try:
        ime.shell("settings", "put", "secure", ime.SETTING, "1")
        scrolled = [form(*case) for case in FORMS]
        require(any(scrolled), "Niciun formular nu a necesitat derulare.")
    finally:
        ime.shell("settings", "put", "secure", ime.SETTING, saved)
        require(ime.shell("settings", "get", "secure", ime.SETTING) == saved, "Setare IME nerestaurată.")
    c.back()
    c.screen(c.login.EMPTY)
    types.no_workspace(owner)
    c.click("Deconectare")
    c.login.welcome()
    c.login.qa.no_saved_session()


if __name__ == "__main__":
    c.target = Path(sys.argv[1])
    c.target.mkdir(parents=True, exist_ok=False)
    signal.signal(signal.SIGTERM, lambda *_: sys.exit(143))
    types.mode = "identity-keyboard"
    try:
        types.run(exercise, "M010")
    except (Exception, SystemExit) as exc:
        frames = [(Path(f.filename).name, f.lineno) for f in traceback.extract_tb(exc.__traceback__)]
        print("FAIL M010", c.stage, type(exc).__name__, frames, flush=True)
        sys.exit(1)
    finally:
        (c.target / "audit.json").write_text(json.dumps(c.diagnostics, ensure_ascii=False, indent=2))
