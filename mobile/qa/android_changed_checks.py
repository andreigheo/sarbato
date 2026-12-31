"""M035 — probe pe formularul deja deschis. Runnerul deține conexiunea și sesiunea."""
from importlib.util import module_from_spec, spec_from_file_location
from pathlib import Path
import re
from time import sleep

from android_profiles import _access, _layout as ui, profile, talkback

spec = spec_from_file_location("new_password", Path(__file__).with_name("android-new-password.py"))
password = module_from_spec(spec)
spec.loader.exec_module(password)
tabs = password.preview.tabs
login, roles, keyboard = tabs.layout, tabs.roles, tabs.ime
editor = password.preview.load("login-keyboard").editor
require = ui.require
ADDRESS = "ana@example.com"
BANNER = "Parola a fost schimbată. Conectează-te din nou."
ORDER = tuple(key for key in login.ORDER if key != ui.SIGNUP)
EXPECTED = {*ORDER, login.TITLE, BANNER, "label-email", "label-password"}

# Copie privată a verificărilor pentru login cu banner. Nu schimbăm confirmed_ui sau runnerul.
confirmed = password.preview.load("confirmed-layout")
confirmed.ADDRESS, confirmed.BANNER = ADDRESS, BANNER
confirmed.ALLOWED = {"", *ORDER, ADDRESS, login.TITLE, BANNER}


def _active(reset, instance=None):
    current = reset.actions.active_entry()
    require(password.windows.foreground() == roles.ENTRY and (instance is None or current == instance),
            "M035 nu mai este în prim-plan în instanța așteptată.")
    return current


def _frame(size=login.SIZE, *, tall=False):
    nodes = ui.snapshot()
    require(all(n["text"] in confirmed.ALLOWED and n["content-desc"] in ("", "Sarbato", *ORDER, BANNER)
                for n in nodes)
            and all(n["text"] != ADDRESS or n["class"] == "android.widget.EditText" for n in nodes),
            "M035 — conținut neașteptat, captură refuzată.")
    observed = {}
    scroll, items = confirmed.frame(nodes, large=size != login.SIZE, observed=observed)
    left, top, right, bottom = ui.bounds(scroll)
    require(0 <= left < right <= size[0] and 0 <= top < bottom < size[1] and (not tall or top > 0),
            f"M035 — zonă sigură incorectă {observed['ScrollView']}.")
    return nodes, scroll, items


def _base(reset, out, *, clear=False, instance=None):
    require(reset.local.PKG == ui.PKG == "ro.sarbato.mobile.localqa"
            and reset.local.SERIAL == ui.SERIAL == "emulator-5580" and ui.display() == tabs.BASE
            and not _access.bound() and _access.get("secure", keyboard.SETTING) == "0",
            "M035 — profilul standard cu tastatură fizică și TalkBack oprit este obligatoriu.")
    instance = _active(reset, instance)
    _, scroll, items = _frame()
    require(items.keys() == EXPECTED and ui.bounds(scroll)[3] == 1025,
            f"M035 incomplet — lipsesc {sorted(EXPECTED - items.keys())}.")
    if clear and any(items[k]["focused"] == "true" for k in ORDER):
        # Back poate lăsa cursorul în editor. Tab spre ochi, apoi atingere neutră ca la M034.
        if any(items[k]["focused"] == "true" for k in (login.EMAIL, login.PASSWORD)):
            roles.key("TAB")
        title = items[login.TITLE]
        require(title["clickable"] == "false", "Titlul nu este o zonă neutră.")
        _active(reset, instance)
        password.local.tap(*password.center(title))
        sleep(.3)
        return _base(reset, out, instance=instance)
    require(not any(items[key]["focused"] == "true" for key in ORDER)
            and not 0 < keyboard.ime_top() < 1025, "Focus sau IME activ pe M035.")
    if "mInputShown=true" in keyboard.shell("dumpsys", "input_method"):
        # A hardware keyboard can leave the gesture strip attached after Tab.
        # Close only a reported IME, then verify the complete form in the same instance.
        roles.key("BACK")
        _active(reset, instance)
        _, scroll, items = _frame()
        require(items.keys() == EXPECTED and ui.bounds(scroll)[3] == 1025
                and not any(items[key]["focused"] == "true" for key in ORDER)
                and not 0 < keyboard.ime_top() < 1025, "Formular M035 schimbat după închiderea IME.")
    keyboard.ime(False)
    out.mkdir(parents=True, exist_ok=True)
    return instance, items


def _save(reset, instance, path, size):
    _active(reset, instance)
    data = password.png(size)
    _active(reset, instance)
    with path.open("xb") as file:
        file.write(data)


def _bottom(reset, out, instance, name, size):
    seen, previous = set(), None
    needed = {ui.LOGIN, login.MAGIC} if name == "ime" else EXPECTED
    for step in range(28):
        _, scroll, items = _frame(size, tall=name == "tall")
        rect = ui.bounds(scroll)
        if name == "ime":
            require(login.GBOARD in keyboard.ime(True) and rect[3] == keyboard.ime_top(),
                    "Gboard a dispărut sau acoperă formularul.")
        geometry = {key: ui.bounds(n) for key, n in items.items()}
        end = scroll["scrollable"] != "true" or (login.MAGIC in items and geometry == previous)
        if not step or end or items.keys() - seen:
            suffix = "bottom" if end else f"{step:02d}"
            _save(reset, instance, out / f"{name}-{suffix}.png", size)
        seen.update(items)
        if end:
            require(login.MAGIC in items and needed <= seen,
                    f"M035 {name} — ultima acțiune sau elemente inaccesibile {sorted(needed - seen)}.")
            print(f"PASS M035 {name} — ținte ≥48 dp, ultima acțiune {geometry[login.MAGIC]}.", flush=True)
            return
        previous = geometry
        password.preview.layout.swipe(rect, up=False)
    raise RuntimeError(f"M035 {name} — derulare fără final stabil.")


def layout(reset, out):
    _base(reset, out)
    for name in ("compact", "tall", "landscape"):
        with profile(name):
            size, density, font, night, tall = ui.PROFILES[name]
            if font != "2.0":
                _access.put("system", "font_scale", "2.0")
                sleep(2)
            require(ui.display() == (size, density, "2.0", night, tall), f"Profil {name} 200% incorect.")
            _bottom(reset, out, _active(reset), name, tuple(map(int, size.split("x"))))
        _base(reset, out)


def _focus(reader, instance):
    dump = reader.shell("dumpsys", "activity", roles.ENTRY)
    blocks = [b for b in re.split(r"(?m)^[ \t]*ACTIVITY[ \t]+", dump)[1:]
              if "mResumed=true" in b and f"Local Activity {instance.decode()} State:" in b]
    require(len(blocks) == 1, "M035 — instanță TalkBack ambiguă.")
    rows = re.findall(r"^\s*android\.widget\.(ImageButton|EditText|CheckBox|Button)\{[\da-fA-F]+\s+V\S+\s+(\S+)",
                      blocks[0].partition("View Hierarchy:")[2], re.M)
    require([kind for kind, _ in rows] == [login.CONTROLS[k] for k in ORDER],
            "M035 — structură nativă diferită de cele opt controale.")
    focused = [key for key, (_, flags) in zip(ORDER, rows) if flags[1:2] == "F"]
    require(len(focused) <= 1, "Focus nativ ambiguu.")
    return focused[0] if focused else None


def accessibility(reset, out):
    instance, items = _base(reset, out)
    targets = {key: ui.bounds(items[key]) for key in ORDER}
    pictures = []
    # Fără UI Automator în timpul explorării. Păstrăm cadrele în RAM până reverificăm formularul.
    with talkback() as reader:
        for _ in range(2 * len(ORDER) + 2):
            reader.tab()
            label = _focus(reader, instance)
            if not pictures and label != ORDER[0]:
                continue
            require(label == ORDER[len(pictures)], f"M035 — focus incorect la Tab {len(pictures) + 1}.")
            # Bara tastaturii fizice poate apărea ca IME activ fără să acopere ecranul.
            if 0 < keyboard.ime_top() < 1025:
                _active(reset, instance)
                roles.key("BACK")
                keyboard.ime(False)
            reader.check()
            data = password.png(login.SIZE)
            reader.check()
            require(_focus(reader, instance) == label, "Focus schimbat în timpul capturii.")
            tabs.inspect_png(data, targets, label)
            pictures.append(data)
            if len(pictures) == len(ORDER):
                break
    require(len(pictures) == 8, "Traseu TalkBack incomplet.")
    _, restored = _base(reset, out, clear=True, instance=instance)
    require(all(ui.bounds(restored[k]) == targets[k] for k in ORDER), "Geometrie schimbată după TalkBack.")
    for i, (key, data) in enumerate(zip(ORDER, pictures), 1):
        with (out / f"tab-{i:02d}.png").open("xb") as file:
            file.write(data)
        print(f"PASS M035 Tab {i} — {key} {targets[key]}.", flush=True)


def ime(reset, out):
    instance, initial = _base(reset, out)
    require(_access.get("secure", "default_input_method").startswith(login.GBOARD), "Gboard nu este implicit.")
    with password.password.setting("secure", keyboard.SETTING, "1"):
        roles.click(initial[login.EMAIL])
        for label, name in ((login.EMAIL, "email"), (login.PASSWORD, "password")):
            keyboard.wait_for_ime(1025)
            nodes, scroll, items = _frame()
            editor(nodes, label)  # Verifică EditorInfo 201/Next și 202/Done.
            require(label in items and (label != login.PASSWORD or login.EYE in items),
                    f"M035 — editor sau ochi acoperit la {label}.")
            _save(reset, instance, out / f"ime-{name}.png", login.SIZE)
            if label == login.EMAIL:
                require(keyboard.ime_top() == ui.bounds(scroll)[3] < 1025 - keyboard.TARGET,
                        "Gboard deplasat înainte de Next.")
                ui.shell("input", "tap", "460", str(1025 - 36))
        _bottom(reset, out, instance, "ime", login.SIZE)
        _active(reset, instance)
        require(0 < keyboard.ime_top() < 1025 - keyboard.TARGET, "Gboard absent înainte de Înapoi.")
        roles.key("BACK")
        keyboard.ime(False)
    # Back may leave focus in the password field. Check the restored form
    # before any further key can move the scroll view or reopen the IME.
    _active(reset, instance)
    _, scroll, items = _frame()
    require(items.keys() == EXPECTED and ui.bounds(scroll)[3] == 1025
            and not 0 < keyboard.ime_top() < 1025, "Formular incomplet la revenirea din Gboard.")
    _save(reset, instance, out / "ime-restored.png", login.SIZE)
    roles.click(items[login.REMEMBER])
    nodes, _, checkbox = reset.actions.form(remember=False, address=ADDRESS)
    require(reset.rotation.fields(nodes)[1].get("text") == "", "Parolă prezentă după revenire.")
    reset.rotation.tap(checkbox)
    _base(reset, out, instance=instance)
    _save(reset, instance, out / "ime-clear.png", login.SIZE)
    print("PASS M035 — Gboard Next, Parolă goală, Gata neapăsat, profil restaurat.", flush=True)
