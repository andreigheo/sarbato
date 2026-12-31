"""Probe M034 auxiliare. Folosesc aceeași activitate și aceeași santinelă ca referința."""
from io import BytesIO
import re
from time import sleep

from android_profiles import _access, _layout as ui, profile, talkback

require = ui.require


def layout(p, out, original, guard):
    _, initial, _ = p.frame(original, p.EMPTY)
    require(initial[p.SAVE]["enabled"] == "false", "Salvare activă pe formularul gol.")
    for name in ("compact", "tall", "landscape"):
        p.stage = name
        with profile(name):
            size, density, font, night, tall = ui.PROFILES[name]
            if font != "2.0":
                _access.put("system", "font_scale", "2.0")
                sleep(2)
            require(ui.display() == (size, density, "2.0", night, tall), f"Profil {name} incorect.")
            current = p.activity()
            require(current[0] == original[0], "Procesul s-a schimbat la aplicarea profilului.")
            traverse(p, out, guard, current, name, tuple(map(int, size.split("x"))), tall)
        p.link.quiet(guard)
        restored = p.activity()
        require(restored[0] == original[0] and restored != current, "Recrearea la revenire lipsește.")
        # Parolele nu trebuie restaurate după schimbarea configurației.
        p.frame(restored, p.EMPTY)


def traverse(p, out, guard, current, name, size, tall):
    lengths = p.EMPTY

    def read():
        return p.frame(current, lengths, size, tall=tall)

    def seek(target):
        for _ in range(24):
            scroll, items, bounds = read()
            if target in items:
                return items[target]
            rect = ui.bounds(scroll)
            up = target == p.BACK or (target in bounds and bounds[target][1] <= rect[1])
            require(scroll["scrollable"] == "true", f"{name} — control inaccesibil — {target}.")
            p.preview.layout.swipe(rect, up=up)
        raise RuntimeError(f"{name} — nu am ajuns la {target}.")

    value = p.secret()
    for field in p.EYES:
        p.stage = f"{name} — {field}"
        p.roles.click(seek(field))
        p.hide_ime(current)
        _, items, _ = read()
        require(field in items and items[field]["focused"] == "true", f"Focus incorect — {field}.")
        p.type_focused(value)
        lengths = (10, 0) if field == p.FIRST else p.FILLED
        p.hide_ime(current)
    del value
    p.stage = f"{name} — formular mascat"
    p.roles.key("TAB")
    p.hide_ime(current)
    scroll, items, _ = read()
    l, t, r, b = ui.bounds(scroll)
    point = (l + (r - l) // 48, (t + b) // 2)
    require(all(point[0] < ui.bounds(n)[0] for n in items.values() if n["clickable"] == "true"),
            "Margine de atingere indisponibilă.")
    p.local.tap(*point)
    seek(p.BACK)

    def checked():
        scroll, items, bounds = read()
        p.ime.ime(False)
        require(not any(n["focused"] == "true" for n in items.values()), "Control focalizat în captură.")
        # Fiecare ochi ocupă capătul propriului editor. Celelalte rânduri sunt distincte.
        rows = ((p.BACK, p.BRAND), ("text:" + p.TITLE,), ("text:" + p.FIRST,),
                (p.FIRST, p.EYES[p.FIRST]), *(("text:" + rule,) for rule in p.RULES),
                ("text:" + p.SECOND,), (p.SECOND, p.EYES[p.SECOND]), ("text:" + p.NOTE,), (p.SAVE,))
        edge = ui.bounds(scroll)[1]
        for row in rows:
            boxes = [bounds[key] for key in row if key in items]
            if boxes:
                require(min(box[1] for box in boxes) >= edge, f"{name} — suprapunere la {row[0]}.")
                edge = max(box[3] for box in boxes)
        return size, ui.bounds(scroll), scroll["scrollable"] == "true", set(items), bounds

    seen, previous = set(), None
    for step in range(28):
        state = _, rect, scrollable, visible, bounds = checked()
        end = not scrollable or (p.SAVE in visible and state == previous)
        if not step or end or visible - seen:
            suffix = "bottom" if end else str(step)
            require(p.capture(out / f"{name}-{suffix}.png", current, guard, checked) == state,
                    "Formular deplasat la captură.")
        seen.update(visible)
        if end:
            require(seen == p.EXPECTED and p.SAVE in visible,
                    f"{name} — lipsesc {sorted(p.EXPECTED - seen)} sau salvarea este inaccesibilă.")
            print(f"PASS M034 {name} 200% — toate elementele vizibile prin derulare, "
                  f"ținte ≥48 dp, salvare {bounds[p.SAVE]}.", flush=True)
            return
        previous = state
        p.preview.layout.swipe(rect, up=False)
    raise RuntimeError(f"{name} — derulare fără final stabil.")


def native_focus(p, reader):
    dump = reader.shell("dumpsys", "activity", p.link.TARGET)
    require("mResumed=true" in dump and "View Hierarchy:" in dump, "Activitate M034 indisponibilă.")
    rows = re.findall(r"^\s*android\.widget\.(ImageButton|EditText|Button)\{[\da-fA-F]+\s+V\S+\s+(\S+)",
                      dump.split("View Hierarchy:", 1)[1], re.M)
    require([kind for kind, _ in rows] == ["ImageButton", "EditText", "ImageButton",
                                           "EditText", "ImageButton", "Button"],
            "Controale native M034 incorecte.")
    focus = [key for key, (_, flags) in zip(p.ORDER, rows) if flags[1:2] == "F"]
    require(len(focus) <= 1, "Focus nativ ambiguu.")
    return focus[0] if focus else None


def accessibility(p, out, original, guard):
    from PIL import Image

    p.fill(original)
    _, items, before = p.frame(original, p.FILLED)
    targets = {label: ui.bounds(items[label]) for label in p.ORDER}
    p.link.quiet(guard)
    pictures = []
    # Numai Tab. Nu deschidem ochii și nu suspendăm TalkBack cu UI Automator.
    with talkback() as reader:
        for _ in range(2 * len(targets) + 2):
            reader.tab()
            label = native_focus(p, reader)
            if "mInputShown=true" in reader.shell("dumpsys", "input_method"):
                p.hide_ime(original)
                require(native_focus(p, reader) == label, "Focus schimbat la închiderea IME.")
            if not pictures and label != p.BACK:
                continue
            require(label == p.ORDER[len(pictures)], f"Ordine Tab incorectă la oprirea {len(pictures) + 1}.")
            p.stage = f"TalkBack — {label}"
            reader.check()
            p.foreground(original)
            data = p.png(p.SIZE)
            reader.check()
            require(native_focus(p, reader) == label, "Focus schimbat în timpul capturii.")
            with Image.open(BytesIO(data)) as image:
                def green(x, y):
                    red, g, blue = image.getpixel((x, y))[:3]
                    return g > max(red, blue) + 45
                rings = [key for key, (x, y, r, b) in targets.items()
                         if all(any(green(edge + d, (y + b) // 2) for d in range(5))
                                for edge in (x, r - 5))]
            require(rings == [label], f"Focus {label}, inel TalkBack observat pe {rings}.")
            pictures.append(data)
            if len(pictures) == len(targets):
                break
    require(len(pictures) == len(targets) and not _access.bound()
            and p.frame(original, p.FILLED)[2] == before, "Traseu Tab incomplet sau formular modificat.")
    p.link.quiet(guard)
    for step, (label, data) in enumerate(zip(p.ORDER, pictures), 1):
        with (out / f"tab-{step:02d}.png").open("xb") as file:
            file.write(data)
        print(f"PASS M034 Tab {step} — {label} {targets[label]}.", flush=True)


def editor(p, original, lengths, label, identifier, action):
    scroll, items, bounds = p.frame(original, lengths, keyboard=True)
    require(label in items and p.EYES[label] in items and items[label]["focused"] == "true",
            f"Editor sau ochi acoperit ori focus absent — {label}.")
    state = p.ime.ime(True)
    require(p.preview.tabs.layout.GBOARD in state, "Gboard nu este activ.")
    # Identificatorul numeric există în EditorInfo. În arbore folosim doar descrierea.
    number = r"(0x[\da-fA-F]+|\d+)"
    for block in state.split("imeOptions=")[1:]:
        options = re.match(number, block)
        field = re.search(r"\bfieldId=" + number, block)
        package = re.search(r"\bpackageName=(\S+)", block)
        if options and field and package and package[1] == ui.PKG:
            require(int(field[1], 0) == identifier and int(options[1], 0) & 255 == action,
                    f"Editor sau acțiune IME incorectă — {label}.")
            return p.SIZE, ui.bounds(scroll), bounds
    raise RuntimeError(f"EditorInfo lipsă — {label}.")


def ime(p, out, original, guard):
    # Exercităm afișarea și reascunderea numai pe câmpuri goale, fără capturi.
    for field, eye in p.EYES.items():
        p.stage = f"comutare pe gol — {eye}"
        _, items, _ = p.frame(original, p.EMPTY)
        p.roles.click(items[eye])
        p.hide_ime(original)
        _, shown, _ = p.frame(original, p.EMPTY, revealed=field)
        p.roles.click(shown[eye])
        p.hide_ime(original)
        p.frame(original, p.EMPTY)
    require(_access.get("secure", "default_input_method").startswith(p.preview.tabs.layout.GBOARD),
            "Gboard nu este implicit.")
    with p.password.setting("secure", p.ime.SETTING, "1"):
        p.stage = "Gboard — parola nouă"
        _, items, _ = p.frame(original, p.EMPTY)
        p.roles.click(items[p.FIRST])
        p.ime.wait_for_ime(1025)
        editor(p, original, p.EMPTY, p.FIRST, 341, 5)
        value = p.secret()
        p.type_focused(value)
        partial = (10, 0)
        first = p.capture(out / "ime-first.png", original, guard,
                          lambda: editor(p, original, partial, p.FIRST, 341, 5))
        p.stage = "Gboard — Next spre confirmare"
        require(first[1][3] < 1025 - p.ime.TARGET, "Tasta Next nu se află în zona tastaturii.")
        p.ime.shell("input", "tap", "460", str(1025 - 36))
        p.ime.wait_for_ime(1025)
        editor(p, original, partial, p.SECOND, 342, 6)
        p.type_focused(value)
        del value
        p.capture(out / "ime-confirm.png", original, guard,
                  lambda: editor(p, original, p.FILLED, p.SECOND, 342, 6))
        p.hide_ime(original)
        p.frame(original, p.FILLED)
    print("PASS M034 — ambii ochi pe gol, Gboard Next 341 → 342, Gata disponibil și neapăsat.", flush=True)
