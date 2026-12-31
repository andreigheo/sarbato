"""M038 — IME, TalkBack, apoi profiluri pe aceeași conectare respinsă."""
import re
from time import sleep

import android_changed_checks as changed
from android_profiles import _access, _layout as ui, profile, talkback

login, keyboard, roles = changed.login, changed.keyboard, changed.roles
ORDER = tuple(k for k in changed.ORDER if k != login.REMEMBER)
ERROR = "Emailul sau parola nu sunt corecte."
TEXTS = (login.TITLE, ERROR, login.EMAIL, login.PASSWORD, "sau")
EXPECTED = {*ORDER, *("text-" + text for text in TEXTS)}
require = ui.require


def _frame(address, length, size=login.SIZE, tall=False):
    nodes = ui.snapshot()
    scroll = ui.find(nodes, "ScrollView")
    require(scroll, "M038 — formular absent.")
    rect = left, top, right, bottom = ui.bounds(scroll)
    require(0 <= left < right <= size[0] and 0 <= top < bottom < size[1] and (not tall or top > 0),
            f"M038 — zonă sigură incorectă {rect}.")
    items, boxes = {}, {}
    for node in nodes:
        kind = node["class"].split(".")[-1]
        text, desc = node["text"], node["content-desc"]
        require(desc in ("", "Sarbato", ERROR, *ORDER), "Descriere M038 neașteptată.")
        if kind == "TextView":
            require(text in TEXTS, "Text M038 neașteptat.")
            key = "text-" + text
        elif kind in login.CONTROLS.values():
            key = desc if kind in ("ImageButton", "EditText") else text
            require(key in ORDER and login.CONTROLS[key] == kind
                    and node["enabled"] == node["focusable"] == node["clickable"] == "true",
                    "Control M038 incorect sau inactiv.")
            if key == login.EMAIL:
                require(text == address and node["password"] == "false", "Adresă M038 schimbată.")
            elif key == login.PASSWORD:
                require(node["password"] == "true" and text in {c * length for c in "•●*"},
                        f"Captură refuzată — masca M038 trebuie să aibă {length} caractere.")
            elif kind == "ImageButton":
                require(not text, "Buton grafic cu text neașteptat.")
        else:
            require(not text and node["clickable"] != "true", "Conținut M038 neașteptat.")
            continue
        require(key not in boxes, "Element M038 duplicat.")
        box = boxes[key] = ui.bounds(node)
        if not roles.inside(node, rect):
            continue
        if key in ORDER:
            reachable = keyboard.reachable(nodes, node) if size == login.SIZE else ui.reachable(node, rect)
            if not reachable:
                print(f"M038 — țintă sub 48 dp, {key} {box}.", flush=True)
                raise RuntimeError("Țintă sub 48 dp.")
        x, y, r, b = box
        for other in items:
            ox, oy, end, lower = boxes[other]
            require({key, other} == {login.PASSWORD, login.EYE}
                    or r <= ox or end <= x or b <= oy or lower <= y, f"Suprapunere M038 — {key}, {other}.")
        items[key] = node
    return nodes, scroll, items


def _base(reset, out, address, length=11, instance=None):
    require(reset.local.PKG == ui.PKG == "ro.sarbato.mobile.localqa"
            and reset.local.SERIAL == ui.SERIAL == "emulator-5580" and address
            and ui.display() == changed.tabs.BASE and not _access.bound()
            and _access.get("secure", keyboard.SETTING) == "0", "Profil inițial M038 incorect.")
    current = changed._active(reset, instance)
    _, scroll, items = _frame(address, length)
    require(items.keys() == EXPECTED and ui.bounds(scroll)[3] == 1025
            and not 0 < keyboard.ime_top() < 1025,
            f"M038 incomplet sau acoperit — lipsesc {sorted(EXPECTED - items.keys())}.")
    out.mkdir(parents=True, exist_ok=True)
    return current, items


def _bottom(reset, out, address, instance, name, size, initial=None):
    typing = name == "ime"
    needed = {ui.LOGIN, "text-sau", login.MAGIC} if typing else EXPECTED
    seen, previous = set(), None
    for step in range(28):
        if not step and initial:
            scroll, items = initial
        else:
            _, scroll, items = _frame(address, 11 if typing else 0, size, name == "tall")
        rect = ui.bounds(scroll)
        if typing:
            require(login.GBOARD in keyboard.ime(True) and rect[3] == keyboard.ime_top(),
                    "Gboard a dispărut sau acoperă M038.")
        geometry = {k: ui.bounds(n) for k, n in items.items()}
        if name == "landscape" and "text-sau" in geometry:
            _, y, _, b = geometry["text-sau"]
            require(b - y <= 120, "Separatorul «sau» depășește un rând la 200%.")
        end = scroll["scrollable"] != "true" or (login.MAGIC in items and geometry == previous)
        if end or (not step and not typing) or (step and items.keys() - seen):
            suffix = "bottom" if end else f"{step:02d}"
            changed._save(reset, instance, out / f"{name}-{suffix}.png", size)
        seen.update(items)
        if end:
            require(login.MAGIC in items and needed <= seen,
                    f"M038 {name} — elemente inaccesibile {sorted(needed - seen)}.")
            print(f"PASS M038 {name} — ținte ≥48 dp, ultima acțiune {geometry[login.MAGIC]}.", flush=True)
            return
        previous = geometry
        changed.password.preview.layout.swipe(rect, up=False)
    raise RuntimeError(f"M038 {name} — derulare fără final stabil.")


def ime(reset, out, address):
    instance, items = _base(reset, out, address)
    require(_access.get("secure", "default_input_method").startswith(login.GBOARD), "Gboard nu este implicit.")
    with changed.password.password.setting("secure", keyboard.SETTING, "1"):
        roles.click(items[login.EMAIL])
        for key, name in ((login.EMAIL, "email"), (login.PASSWORD, "password")):
            keyboard.wait_for_ime(1025)
            nodes, scroll, items = _frame(address, 11)
            changed.editor(nodes, key)
            require(key in items and (key == login.EMAIL or login.EYE in items),
                    f"M038 — editor sau ochi acoperit la {key}.")
            changed._save(reset, instance, out / f"ime-{name}.png", login.SIZE)
            if key == login.EMAIL:
                require(keyboard.ime_top() == ui.bounds(scroll)[3] < 1025 - keyboard.TARGET,
                        "Gboard deplasat înainte de Next.")
                ui.shell("input", "tap", "460", str(1025 - 36))
        _bottom(reset, out, address, instance, "ime", login.SIZE, (scroll, items))
        changed._active(reset, instance)
        require(0 < keyboard.ime_top() < 1025 - keyboard.TARGET, "Gboard absent înainte de Înapoi.")
        roles.key("BACK")
        keyboard.ime(False)
    _base(reset, out, address, instance=instance)
    changed._save(reset, instance, out / "ime-restored.png", login.SIZE)


def _focus(reader, instance):
    # Butonul de înscriere poate avea flagul V sub un rând GONE. Ignorăm subarborele întreg.
    blocks = re.split(r"(?m)^[ \t]*ACTIVITY[ \t]+", reader.shell("dumpsys", "activity", roles.ENTRY))[1:]
    active = [b for b in blocks if "mResumed=true" in b and f"Local Activity {instance.decode()} State:" in b]
    require(len(active) == 1, "M038 — instanță TalkBack ambiguă.")
    rows = re.findall(r"^([ \t]*)([\w.$]+)\{[\da-fA-F]+\s+([VIG])\S+\s+(\S+)",
                      active[0].partition("View Hierarchy:")[2], re.M)
    controls, hidden = [], None
    for indent, name, visibility, flags in rows:
        depth = len(indent.expandtabs())
        if hidden is not None and depth > hidden:
            continue
        hidden = depth if visibility != "V" else None
        if hidden is None and name in {"android.widget." + k for k in login.CONTROLS.values()}:
            controls.append((name.split(".")[-1], flags[1:2] == "F"))
    require([kind for kind, _ in controls] == [login.CONTROLS[k] for k in ORDER],
            "M038 — structură nativă diferită de cele șapte controale.")
    focused = [key for key, (_, active) in zip(ORDER, controls) if active]
    require(len(focused) <= 1, "Focus M038 ambiguu.")
    return focused[0] if focused else None


def accessibility(reset, out, address):
    instance, items = _base(reset, out, address)
    targets = {k: ui.bounds(items[k]) for k in ORDER}
    pictures = []
    # Focusul poate rămâne pe Parolă după IME. Aliniem ciclul la Înapoi fără a edita.
    with talkback() as reader:
        for _ in range(2 * len(ORDER) + 2):
            reader.tab()
            label = _focus(reader, instance)
            if not pictures and label != ORDER[0]:
                continue
            require(label == ORDER[len(pictures)], f"M038 — ordine incorectă la Tab {len(pictures) + 1}.")
            require(not 0 < keyboard.ime_top() < 1025, "Tastatura acoperă M038 în TalkBack.")
            reader.check()
            data = changed.password.png(login.SIZE)
            reader.check()
            require(_focus(reader, instance) == label, "Focus schimbat în timpul capturii.")
            changed.tabs.inspect_png(data, targets, label)
            pictures.append(data)
            if len(pictures) == len(ORDER):
                break
    require(len(pictures) == 7, "Traseu TalkBack M038 incomplet.")
    _, restored = _base(reset, out, address, instance=instance)
    require(all(ui.bounds(restored[k]) == targets[k] for k in ORDER), "Geometrie schimbată după TalkBack.")
    for i, (key, data) in enumerate(zip(ORDER, pictures), 1):
        with (out / f"tab-{i:02d}.png").open("xb") as file:
            file.write(data)
        print(f"PASS M038 Tab {i} — {key} {targets[key]}.", flush=True)


def layout(reset, out, address):
    original, _ = _base(reset, out, address)
    for name in ("compact", "tall", "landscape"):
        with profile(name):
            size, density, font, night, tall = ui.PROFILES[name]
            if font != "2.0":
                _access.put("system", "font_scale", "2.0")
                sleep(2)
            require(ui.display() == (size, density, "2.0", night, tall), f"Profil {name} 200% incorect.")
            current = changed._active(reset)
            require(current != original, "M038 nu s-a recreat la schimbarea profilului.")
            _bottom(reset, out, address, current, name, tuple(map(int, size.split("x"))))
        original, _ = _base(reset, out, address, 0)
        require(original != current, "M038 nu s-a recreat la revenire.")
