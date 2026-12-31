"""M062 on the synthetic wedding already opened by android-canvas-flow.py."""
import json
import re
from time import sleep

from android_profiles import _access, _layout as ui, profile, talkback


BACK = "Înapoi fără aplicare"
AI = "AI Pro, atelier de invitații. Generarea grafică nu este disponibilă."
ORDER = (BACK, "Revino la textul din schiță", "Previzualizează", "Text", "Stil", "Plic", AI,
         "Nume", "Micșorează", "Standard", "Mărește", "Stânga", "Centru", "Dreapta", "Gata")
KINDS = ("ImageButton",) * 3 + ("Button",) * 4 + ("EditText",) + ("Button",) * 3 + ("ImageButton",) * 3 + ("Button",)
REFERENCE = ("500x1055", "200", "1.0", "no", False)


def viewport(c, name, size, minimum):
    nodes = ui.snapshot()
    scroll = ui.find(nodes, "ScrollView")
    ui.require(scroll, "Fără zonă derulabilă M062.")
    left, top, right, bottom = ui.bounds(scroll)
    ui.require(0 <= left < right <= size[0] and 0 <= top < bottom <= size[1] and (name != "tall" or top > 0),
               "Editor în afara zonei sigure.")
    visible = {}
    for node in nodes:
        kind = node["class"].split(".")[-1]
        if kind not in KINDS:
            continue
        if kind == "EditText":
            ui.require(node["text"] == c.TITLE and node["password"] == "false", "Valoare neașteptată.")
            label = "Nume"
        else:
            label = node["content-desc"].strip() or node["text"].strip()
        ui.require(label in ORDER and KINDS[ORDER.index(label)] == kind and label not in visible,
                   "Comandă ambiguă sau neetichetată.")
        ui.require(all(node[k] == "true" for k in ("enabled", "focusable", "clickable")),
                   "Comandă inactivă sau fără focus.")
        if label in ("Stânga", "Centru", "Dreapta"):
            ui.require((node["selected"] == "true") == (label == "Centru"), "Aliniere schimbată.")
        x, y, r, b = ui.bounds(node)
        if y < top or b > bottom or b - y < minimum:
            continue  # A partially clipped row must be measured again after scrolling.
        ui.require(left <= x < r <= right and r - x >= minimum, "Țintă sub 48 dp.")
        ui.require(all(r <= ox or end <= x or b <= oy or lower <= y
                       for ox, oy, end, lower in visible.values()), "Suprapunere de comenzi.")
        visible[label] = x, y, r, b
    c.note("viewport-M062", profile=name, viewport=(left, top, right, bottom), controls=visible)
    return (left, top, right, bottom), visible


def reference(c, field):
    ui.require(ui.display() == REFERENCE and not _access.bound(), "Profil de bază nerestabilit.")
    c.screen(field)
    bounds, controls = viewport(c, "reference", (500, 1055), 60)
    ui.require(tuple(controls) == ORDER, "Comenzi lipsă sau ordine incorectă la 500 × 1055.")
    return bounds, controls


def name_clearance(c, name, path):
    """Measure ink only between the two purple edges of a fully visible selection."""
    from PIL import Image
    with Image.open(path) as source:
        image = source.convert("RGB")
    width, height = image.size
    # Find both continuous horizontal strokes on the cream stationery.
    def purple(rgb):
        red, green, blue = rgb
        return 95 <= red <= 140 and green < 60 and 85 <= blue <= 130
    rows = [y for y in range(height) if all(purple(image.getpixel((x, y)))
            for x in (width//3, width//2, 2*width//3))]
    if not rows or rows[-1] - rows[0] < 70:
        return False
    y = (rows[-1] + rows[0]) // 2
    strokes = [x for x in range(width) if purple(image.getpixel((x, y)))]
    left = max(x for x in strokes if x < width//2)
    right = min(x for x in strokes if x > width//2)
    def red_ink(rgb):
        red, green, blue = rgb
        return red > 100 and green < 75 and blue < 75
    ink = [x for x in range(left+1, right) if any(red_ink(image.getpixel((x, row)))
           for row in range(rows[0]+5, rows[-1]-4))]
    ui.require(ink, "Numele lipsește din selecția vizibilă.")
    margins = (min(ink)-left-1, right-max(ink)-1)
    c.note("ink-margins", profile=name, capture=path.name, pixels=margins)
    ui.require(min(margins) > 0, "Literele ating conturul selecției.")
    return True


def layout(c, name):
    with profile(name):
        size = tuple(map(int, ui.PROFILES[name][0].split("x")))
        c.note("profile", name=name, settings=ui.PROFILES[name])
        c.screen("Invitația mea")
        seen = set()
        checked = False
        previous = None
        for index in range(20):
            rect, controls = viewport(c, name, size, ui.MIN_PX)
            path = c.target / f"M062-{name}-{index:02d}.png"
            ui.capture(path, *size)
            if not checked:
                checked = name_clearance(c, name, path)
            seen.update(controls)
            c.note("profile-progress", profile=name, capture=path.name, measured=len(seen))
            checkpoint = c.target / "progress.tmp"
            checkpoint.write_text(json.dumps(c.diagnostics, ensure_ascii=False, indent=2))
            checkpoint.replace(c.target / "progress.json")
            if "Gata" in controls and seen == set(ORDER):
                ui.require(checked, "Nu am putut măsura numele în selecție.")
                return
            ui.require(controls != previous or not controls, "Nu se poate ajunge la toate comenzile M062.")
            previous = controls
            left, top, right, bottom = rect
            x = str(left + (right - left) // 32)
            delta = (bottom - top) // 3
            ui.shell("input", "swipe", x, str(bottom - delta), x, str(top + delta), "650")
            sleep(.6)
    raise RuntimeError("Derularea nu a ajuns la Gata.")


def focus(reader):
    # UiAutomation suspends TalkBack. Inspect the active control from the native view hierarchy.
    dump = reader.shell("dumpsys", "activity", _access.ENTRY)
    ui.require("mResumed=true" in dump and "View Hierarchy:" in dump, "Editor inactiv.")
    rows = re.findall(r"^\s*android\.widget\.(Button|ImageButton|EditText)\{[\da-fA-F]+\s+V\S+\s+(\S+)",
                      dump.split("View Hierarchy:", 1)[1], re.M)
    ui.require(tuple(kind for kind, _ in rows) == KINDS, "Ierarhie nativă neașteptată.")
    selected = [i for i, (_, state) in enumerate(rows) if state[1:2] == "F"]
    ui.require(len(selected) <= 1, "Focus ambiguu.")
    return selected[0] if selected else None


def accessibility(c):
    with talkback() as reader:
        seen = []
        for index in range(len(ORDER) + 4):
            reader.tab()
            active = focus(reader)
            if "mInputShown=true" in reader.shell("dumpsys", "input_method"):
                reader.shell("input", "keyevent", "KEYCODE_BACK")
                sleep(.8)
                ui.require("mInputShown=false" in reader.shell("dumpsys", "input_method")
                           and focus(reader) == active, "Tastatura a schimbat focusul.")
            reader.check()
            ui.capture(c.target / f"M062-tab-{index:02d}.png", 500, 1055)
            if active is None and not seen:
                continue
            c.note("talkback-tab", index=index, control=None if active is None else ORDER[active])
            ui.require(active is not None and (not seen or active == (seen[-1] + 1) % len(ORDER)),
                       "Ordine Tab incorectă.")
            seen.append(active)
            if len(seen) == len(ORDER):
                return
    raise RuntimeError("Tab nu a atins toate comenzile din editor.")


def check(mode, c, field, step):
    reference(c, field)
    if mode == "profiles":
        for name in ("compact", "tall", "landscape"):
            step("M062 · " + name)
            layout(c, name)
            reference(c, field)
    elif mode == "talkback":
        step("M062 · TalkBack și Tab")
        accessibility(c)
        reference(c, field)
    elif mode == "tabs":
        step("M062 · Stil, Plic, atelier și revenire manuală")
        tabs(c, field)
        reference(c, field)
    else:
        raise ValueError(mode)


def tabs(c, field):
    """Follow all three navigation tabs without applying a change or publishing."""
    for name in ("Stil", "Plic", AI):
        _, controls = reference(c, field)
        x, y, right, bottom = controls[name]
        ui.shell("input", "tap", str((x+right)//2), str((y+bottom)//2))
        if name == "Stil":
            c.screen("Stil")
        elif name == "Plic":
            nodes = c.screen("Invitația mea")
            ui.require(any(node.get("class") == "android.widget.ImageButton" and
                           node.get("content-desc") == "Previzualizează deschiderea" for node in nodes),
                       "Plicul nu s-a deschis.")
        else:
            c.screen("Atelier de invitații")
            c.controls("Generarea grafică nu este disponibilă, inclusiv în pachetul Pro. Nu se consumă credite.")
        ui.capture(c.target / ("M062-" + ("atelier" if name == AI else name.lower()) + ".png"), 500, 1055)
        if name == AI:
            c.click("Continuă manual")
        else:
            c.back()
        c.screen("Modificări nesalvate")
        title = c.controls(c.TITLE)
        ui.require(title.get("class") == "android.widget.TextView" and title.get("clickable") == "true",
                   "Titlul nu se poate selecta la revenire.")
        c.rotation.tap(title)
        ui.require(c.controls(field, editor=True).get("text") == c.TITLE, "Titlu schimbat după navigare.")
        c.note("tab-return", label=name, unchanged=True)
