"""M041 — profiluri cu text mărit, orientare, tastatură fizică și TalkBack."""
from io import BytesIO
import re
from time import sleep

from android_profiles import _access, _layout as ui, profile, talkback

BASE = ("500x1055", "200", "1.0", "no", False)
COMPACT = ("640x1136", "320", "1.5", "yes", False)
COMPACT_SIZE = (640, 1136)
ENTRY = ui.PKG + "/ro.sarbato.mobile.EntryActivity"
require = ui.require


def frame(title, info, retry, size, tall=False, *, pending=None):
    nodes = ui.snapshot() if pending is None else [n.attrib for n in pending]
    scroll, = [n for n in nodes if n["class"] == "android.widget.ScrollView"]
    rect = left, top, right, bottom = ui.bounds(scroll)
    require(0 <= left < right <= size[0] and 0 <= top < bottom < size[1] and (not tall or top > 0),
            "Margini de sistem M041 incorecte.")
    expected = {"Sarbato": "ImageView", title: "TextView", info: "TextView", retry: "Button"}
    boxes = {}
    for node in nodes:
        key = " ".join((node["text"] or node["content-desc"]).split())
        kind = node["class"].split(".")[-1]
        require(kind != "EditText" and (node["clickable"] != "true" or key == retry),
                "Editor sau acțiune suplimentară la M041.")
        if not key:
            continue
        require(expected.get(key) == kind and key not in boxes, "Element M041 duplicat sau străin.")
        x, y, r, b = ui.bounds(node)
        if key == retry:
            if pending is None:
                require(node["focusable"] == node["clickable"] == node["enabled"] == "true",
                        "Buton M041 inactiv.")
            else:
                require(node["enabled"] == "false", "Reîncercare activă în timpul citirii.")
        if left <= x < r <= right and top < y < b < bottom:
            require(key != retry or min(r-x, b-y) >= (60 if size == (500, 1055) else 96), "Țintă M041 sub 48 dp.")
            require(all(other[3] <= y for other in boxes.values()), "Suprapunere M041.")
            boxes[key] = (x, y, r, b)
    require("mInputShown=true" not in ui.shell("dumpsys", "input_method"), "IME peste M041.")
    return scroll, boxes


def compact_button(title, info, retry):
    require(ui.display() == COMPACT and not _access.bound(), "Profil compact M041 incorect.")
    seen = set()
    for _ in range(8):
        scroll, boxes = frame(title, info, retry, COMPACT_SIZE)
        seen.update(boxes)
        if retry in boxes and {"Sarbato", title, info} <= seen:
            return boxes[retry]
        require(scroll["scrollable"] == "true", "Conținut M041 incomplet la 150%.")
        l, t, r, b = ui.bounds(scroll)
        start, stop = b - (b-t)//3, t + (b-t)//3
        if "Sarbato" not in seen:
            start, stop = stop, start
        x = str((l+r)//2)
        ui.shell("input", "swipe", x, str(start), x, str(stop), "650")
        sleep(.4)
    raise RuntimeError("Reîncercarea M041 nu se vede integral la 150%.")


def compact_tap(box):
    # rotation.tap limitează apăsările la profilul de referință de 500 px.
    x, y, r, b = box
    require(0 <= x < r <= COMPACT_SIZE[0] and 0 <= y < b <= COMPACT_SIZE[1]
            and min(r-x, b-y) >= 96, "Țintă compactă M041 incorectă.")
    ui.shell("input", "tap", str((x+r)//2), str((y+b)//2))


def accessibility(out, title, info, retry):
    from PIL import Image

    require(ui.display() == BASE and not _access.bound(), "Profil inițial M041 incorect.")
    _, boxes = frame(title, info, retry, (500, 1055))
    require(tuple(boxes) == ("Sarbato", title, info, retry), "Ordine M041 incorectă.")
    l, t, r, b = boxes[retry]
    with talkback() as reader:
        reader.tab()
        dump = reader.shell("dumpsys", "activity", ENTRY)
        rows = re.findall(r"^\s*android\.widget\.(Button|ImageButton|EditText|CheckBox)\{[\da-fA-F]+\s+V\S+\s+(\S+)",
                          dump.partition("View Hierarchy:")[2], re.M)
        require(len(rows) == 1 and rows[0][0] == "Button" and rows[0][1][1:2] == "F",
                "Focus nativ absent după Tab.")
        reader.check()
        data = reader.adb("exec-out", "screencap", "-p")
        reader.check()
        with Image.open(BytesIO(data)) as image:
            require(image.size == (500, 1055), "Captură TalkBack incorectă.")

            def green(x):
                red, green, blue = image.getpixel((x, (t + b) // 2))[:3]
                return green > max(red, blue) + 45

            require(all(any(green(x + d) for d in range(5)) for x in (l, r-5)),
                    "Lipsește inelul TalkBack pe buton.")
    require(not _access.bound() and frame(title, info, retry, (500, 1055))[1] == boxes,
            "M041 modificat după TalkBack.")
    with (out / "tab-01.png").open("xb") as file:
        file.write(data)
    print(f"PASS M041 — TalkBack și Tab pe {retry} {boxes[retry]}, fără IME.", flush=True)


def layout(out, title, info, retry):
    from PIL import Image

    require(ui.display() == BASE and not _access.bound(), "Profil inițial M041 incorect.")
    for mode in ("compact", "tall", "landscape"):
        with profile(mode) as display:
            resolution, density, font, night, tall = display.PROFILES[mode]
            if font != "2.0":
                _access.put("system", "font_scale", "2.0")
                sleep(2)
            require(display.display() == (resolution, density, "2.0", night, tall),
                    "Profil M041 la 200% incorect.")
            size = tuple(map(int, resolution.split("x")))
            seen, previous = set(), None
            for step in range(24):
                scroll, boxes = frame(title, info, retry, size, tall)
                l, t, r, b = ui.bounds(scroll)
                top = "Sarbato" in seen or "Sarbato" in boxes
                end = scroll["scrollable"] != "true" or (retry in boxes and previous == boxes and top)
                if end or step == 0 or boxes.keys() - seen:
                    suffix = "bottom" if end else f"{step:02d}"
                    data = ui.adb("exec-out", "screencap", "-p")
                    with Image.open(BytesIO(data)) as image:
                        require(image.format == "PNG" and image.size == size, "Profil M041 incorect.")
                    with (out / f"{mode}-{suffix}.png").open("xb") as file:
                        file.write(data)
                seen.update(boxes)
                if end:
                    require({"Sarbato", title, info, retry} <= seen and retry in boxes,
                            "Conținut M041 inaccesibil.")
                    print(f"PASS M041 — {mode} 200%, {resolution}, țintă ≥48 dp {boxes[retry]}.", flush=True)
                    break
                x, delta = str((l+r)//2), (b-t)//3
                start, stop = (b-delta, t+delta) if top else (t+delta, b-delta)
                ui.shell("input", "swipe", x, str(start), x, str(stop), "650")
                sleep(.4)
                previous = boxes
            else:
                raise RuntimeError("M041 fără capăt de derulare stabil.")
        require(ui.display() == BASE, "Profilul de referință nu a fost restaurat.")
