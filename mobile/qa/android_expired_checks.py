"""M039 — Gboard, TalkBack și profiluri pe formularul deschis de runner."""
import re
from time import sleep

import android_changed_checks as changed
from android_profiles import _access, _layout as ui, profile, talkback

login, roles, keyboard = changed.login, changed.roles, changed.keyboard
keyboard_top = changed.password.preview.load("login-keyboard-profiles").keyboard_top
swipe = changed.password.preview.layout.swipe
require = ui.require
BACK, PASSWORD, EYE = "Înapoi", login.PASSWORD, login.EYE
SWITCH = "Schimbă contul"
CONTROLS = {BACK: "ImageButton", PASSWORD: "EditText", EYE: "ImageButton",
            ui.LOGIN: "Button", SWITCH: "Button"}
ORDER = tuple(CONTROLS)
TITLE = "Sesiunea a expirat"
NOTE = "Conectează-te din nou pentru a reveni la plan."
EXPECTED = {*ORDER, "titlu", "explicație", "nume", "adresă", "etichetă"}
# Puncte din interiorul țintelor P06, nu limitele cernelii sau ale zonelor tactile.
POINTS = {BACK: (47, 49), PASSWORD: (250, 754), EYE: (440, 754),
          ui.LOGIN: (250, 880), SWITCH: (250, 967)}


def _frame(address, name, length, size=login.SIZE, *, tall=False, typing=False):
    nodes = ui.snapshot()
    scrolls = [n for n in nodes if n["class"] == "android.widget.ScrollView"]
    require(len(scrolls) == 1, "M039 — formular absent sau ambiguu.")
    scroll = scrolls[0]
    rect = left, top, right, bottom = ui.bounds(scroll)
    require(0 <= left < right <= size[0] and 0 <= top < bottom < size[1] and (not tall or top > 0),
            f"M039 — zonă sigură incorectă {rect}.")
    edge = keyboard_top(size)
    if typing:
        require(0 < edge == bottom < 1025 - keyboard.TARGET and login.GBOARD in keyboard.ime(True),
                "M039 — Gboard lipsește sau acoperă formularul.")
    else:
        require(not 0 < edge < bottom, "M039 — tastatură peste conținut.")
        if size != login.SIZE:
            require(not edge or edge >= size[1] - ui.MIN_PX, "M039 — IME deschis la 200%.")

    initials = "".join(word[0] for word in name.split()[:2]).upper()
    texts = {TITLE: "titlu", NOTE: "explicație", name: "nume", address: "adresă",
             PASSWORD: "etichetă", initials: "avatar"}
    items, boxes = {}, {}
    for node in nodes:
        kind = node["class"].split(".")[-1]
        text, desc = node["text"], node["content-desc"]
        require(desc in ("", "Sarbato", initials, *texts, *ORDER), "M039 — descriere neașteptată.")
        if kind == "TextView":
            key = texts.get(" ".join(text.split()))
            require(key and node["clickable"] != "true", "M039 — text sau identitate incorectă.")
        elif kind in CONTROLS.values():
            key = text if kind == "Button" else desc
            require(CONTROLS.get(key) == kind and node["clickable"] == node["enabled"]
                    == node["focusable"] == "true", "M039 — control incorect sau inactiv.")
            if kind == "EditText":
                require(node["password"] == "true" and text in {c * length for c in "•●*"},
                        f"M039 — captură refuzată, mască așteptată de {length} caractere.")
            elif kind == "ImageButton":
                require(not text, "M039 — text neașteptat pe pictogramă.")
        else:
            require(not text and node["clickable"] != "true", "M039 — element neașteptat.")
            continue
        require(key not in boxes, "M039 — element duplicat.")
        box = boxes[key] = ui.bounds(node)
        if not roles.inside(node, rect):
            continue
        if key in ORDER:
            reachable = keyboard.reachable(nodes, node) if size == login.SIZE else ui.reachable(node, rect)
            require(reachable, f"M039 — țintă sub 48 dp, {key} {box}.")
        x, y, r, b = box
        for other in items:
            l, t, end, lower = boxes[other]
            require({key, other} == {PASSWORD, EYE} or r <= l or end <= x or b <= t or lower <= y,
                    f"M039 — suprapunere {key} {box} și {other} {boxes[other]}.")
        items[key] = node
    return nodes, scroll, items


def _base(reset, out, address, name, length=11, instance=None):
    require(reset.local.PKG == ui.PKG == "ro.sarbato.mobile.localqa"
            and reset.local.SERIAL == ui.SERIAL == "emulator-5580" and address and name.strip()
            and ui.display() == changed.tabs.BASE and not _access.bound()
            and _access.get("secure", keyboard.SETTING) == "0", "M039 — profil inițial incorect.")
    current = changed._active(reset, instance)
    _, scroll, items = _frame(address, name, length)
    require(reset.actions.active_entry(editor_id=202) == current and ui.bounds(scroll)[3] == 1025
            and EXPECTED <= items.keys(), f"M039 incomplet — lipsesc {sorted(EXPECTED - items.keys())}.")
    for key, (x, y) in POINTS.items():
        l, t, r, b = ui.bounds(items[key])
        require(l <= x < r and t <= y < b, f"M039 — {key} în afara reperului P06 {(l, t, r, b)}.")
    out.mkdir(parents=True, exist_ok=True)
    return current, items


def _traverse(reset, out, address, name, instance, mode, size, initial=None):
    typing = mode == "ime"
    needed = {PASSWORD, EYE, ui.LOGIN, SWITCH} if typing else EXPECTED

    def read():
        return _frame(address, name, 11 if typing else 0, size, tall=mode == "tall", typing=typing)

    state = initial or read()
    if not typing:
        # Ultimul Tab poate lăsa formularul derulat la Schimbă contul.
        for _ in range(12):
            _, scroll, items = state
            if BACK in items or scroll["scrollable"] != "true":
                break
            swipe(ui.bounds(scroll), up=True)
            state = read()
        require(BACK in state[2], f"M039 {mode} — antet inaccesibil.")
    previous, seen = None, set()
    for step in range(28):
        _, scroll, items = state
        geometry = {key: ui.bounds(node) for key, node in items.items()}
        end = scroll["scrollable"] != "true" or (SWITCH in items and geometry == previous)
        if end or not step or items.keys() - seen:
            suffix = "bottom" if end else "password" if typing and not step else f"{step:02d}"
            changed._save(reset, instance, out / f"{mode}-{suffix}.png", size)
        seen.update(items)
        if end:
            require(SWITCH in items and needed <= seen,
                    f"M039 {mode} — elemente inaccesibile {sorted(needed - seen)}.")
            print(f"PASS M039 {mode} — ținte ≥48 dp, {SWITCH} {geometry[SWITCH]}.", flush=True)
            return
        previous = geometry
        swipe(ui.bounds(scroll), up=False)
        state = read()
    raise RuntimeError(f"M039 {mode} — derulare fără final stabil.")


def ime(reset, out, address, name):
    instance, items = _base(reset, out, address, name)
    require(_access.get("secure", "default_input_method").startswith(login.GBOARD), "Gboard nu este implicit.")
    with changed.password.password.setting("secure", keyboard.SETTING, "1"):
        roles.click(items[PASSWORD])
        keyboard.wait_for_ime(1025)
        state = _frame(address, name, 11, typing=True)
        changed.editor(state[0], PASSWORD)  # EditorInfo 202, fără apăsarea tastei Gata.
        require({PASSWORD, EYE} <= state[2].keys(), "M039 — editor sau ochi acoperit.")
        _traverse(reset, out, address, name, instance, "ime", login.SIZE, state)
        changed._active(reset, instance)
        require(0 < keyboard.ime_top() < 1025 - keyboard.TARGET, "M039 — Gboard absent înainte de Înapoi.")
        roles.key("BACK")
        keyboard.ime(False)
    _base(reset, out, address, name, instance=instance)
    changed._save(reset, instance, out / "ime-restored.png", login.SIZE)


def _focus(reader, instance):
    blocks = re.split(r"(?m)^[ \t]*ACTIVITY[ \t]+", reader.shell("dumpsys", "activity", roles.ENTRY))[1:]
    active = [b for b in blocks if "mResumed=true" in b and f"Local Activity {instance.decode()} State:" in b]
    require(len(active) == 1, "M039 — instanță TalkBack ambiguă.")
    rows = re.findall(r"^\s*android\.widget\.(ImageButton|EditText|Button|CheckBox)\{[\da-fA-F]+\s+V\S+\s+(\S+)",
                      active[0].partition("View Hierarchy:")[2], re.M)
    require([kind for kind, _ in rows] == list(CONTROLS.values()), "M039 — structură nativă incorectă.")
    focused = [key for key, (_, flags) in zip(ORDER, rows) if flags[1:2] == "F"]
    require(len(focused) <= 1, "M039 — focus ambiguu.")
    return focused[0] if focused else None


def accessibility(reset, out, address, name):
    instance, items = _base(reset, out, address, name)
    targets = {key: ui.bounds(items[key]) for key in ORDER}
    pictures = []
    # Fără UI Automator în timpul explorării. Validăm din nou masca înainte de scriere.
    with talkback() as reader:
        for _ in range(2 * len(ORDER) + 2):
            reader.tab()
            label = _focus(reader, instance)
            if not pictures and label != BACK:
                continue
            require(label == ORDER[len(pictures)], f"M039 — ordine incorectă la Tab {len(pictures) + 1}.")
            require(not 0 < keyboard.ime_top() < 1025, "M039 — tastatura acoperă formularul în TalkBack.")
            reader.check()
            data = changed.password.png(login.SIZE)
            reader.check()
            require(_focus(reader, instance) == label, "M039 — focus schimbat în timpul capturii.")
            changed.tabs.inspect_png(data, targets, label)
            pictures.append(data)
            if len(pictures) == len(ORDER):
                break
    require(len(pictures) == len(ORDER), "M039 — traseu TalkBack incomplet.")
    _, restored = _base(reset, out, address, name, instance=instance)
    require(all(ui.bounds(restored[k]) == targets[k] for k in ORDER), "M039 — geometrie schimbată după Tab.")
    for step, (key, data) in enumerate(zip(ORDER, pictures), 1):
        with (out / f"tab-{step:02d}.png").open("xb") as file:
            file.write(data)
        print(f"PASS M039 Tab {step} — {key} {targets[key]}.", flush=True)


def layout(reset, out, address, name):
    original, _ = _base(reset, out, address, name)
    for mode in ("compact", "tall", "landscape"):
        with profile(mode) as display:
            size, density, font, night, tall = display.PROFILES[mode]
            if font != "2.0":
                _access.put("system", "font_scale", "2.0")
                sleep(2)
            require(display.display() == (size, density, "2.0", night, tall), f"M039 {mode} — profil 200% incorect.")
            current = changed._active(reset)
            require(current != original and reset.actions.active_entry(editor_id=202) == current,
                    f"M039 {mode} — recreare sau editor absent.")
            _traverse(reset, out, address, name, current, mode, tuple(map(int, size.split("x"))))
        original, _ = _base(reset, out, address, name, length=0)
        require(original != current, f"M039 {mode} — recreare absentă la revenire.")
