#!/usr/bin/env python3
"""M130–132. Private Bujor draft, transparent ornament upload and native layer controls."""
from copy import deepcopy
from importlib.util import module_from_spec, spec_from_file_location
from io import BytesIO
from pathlib import Path
from time import sleep
from uuid import UUID
import json
import re
import signal
import sys
import traceback

from PIL import Image

sys.dont_write_bytecode = True


def load(name):
    spec = spec_from_file_location(name, Path(__file__).with_name(name + ".py"))
    module = module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


fixture = load("android-preflight-flow")
model = fixture.model
runner, c, w, qa, require = model.runner, model.c, model.w, model.qa, model.require
storage = load("android-documents-flow")
storage.c = c
HEIGHT = 1056
SAVED, DIRTY = "Schiță salvată", "Modificări nesalvate"
FLOWER, COPY = "Bujor", "Bujor · copie"
CANVAS = "Suprafață ornamente"
STACK = "Straturi · din față spre fundal"


def bounds(node):
    return tuple(map(int, re.findall(r"-?\d+", node.get("bounds"))))


def swipe(x, y, end_x, end_y):
    require(all(0 < n < 500 for n in (x, end_x)) and all(40 < n < HEIGHT - 50 for n in (y, end_y)),
            "Gest în afara editorului.")
    c.local.shell("input", "swipe", str(x), str(y), str(end_x), str(end_y), "750")
    sleep(.4)


def described(label, kind="Button", enabled=True, *, nodes=None):
    # The scroll margin is outside the touch-sensitive cover and sliders.
    direction = 1
    previous = None
    for attempt in range(12):
        if attempt or nodes is None:
            nodes = c.rotation.snapshot()
        require(not any(n.get("text") == "Am înțeles" for n in nodes), "Eroare în editor.")
        for n in nodes:
            if n.get("content-desc") != label or not n.get("class", "").endswith("." + kind):
                continue
            _, y, _, bottom = bounds(n)
            if attempt == 0: c.note("control", label=label, bounds=bounds(n), kind=kind)
            if bottom - y >= 48 and 35 < (bottom + y)//2 < HEIGHT - 60:
                require(n.get("enabled") == str(enabled).lower(), "Disponibilitatea controlului diferă.")
                return n
            direction = -1 if y < 50 else 1
        signature = tuple((n.get("content-desc"), n.get("bounds")) for n in nodes)
        if signature == previous:
            direction *= -1
        previous = signature
        swipe(484, 700, 484, 700 - direction * 225)
    c.note("control-missing", label=label, kind=kind)
    raise c.rotation.Failure("Control inaccesibil · " + label)


def tool(label, kind="Button", *, nodes=None):
    c.rotation.tap(described(label, kind, nodes=nodes))


def tab(name, nodes):
    require(c.inspect_controls((name,), nodes)[name].get("selected") == "true", "Fila activă diferă.")


def frame(nodes):
    canvas, = [n for n in nodes if n.get("package") == c.local.PKG and n.get("content-desc") == CANVAS]
    x, y, right, bottom = bounds(canvas)
    require(420 <= right-x <= 450 and 60 < y < 145 and 240 <= bottom-y <= 720, "Copertă incompletă.")
    return x, y, right-x, bottom-y


def rendered(label, px, py, nodes):
    left, top, width, height = frame(nodes)
    x, y = left + round(width * px / 100), top + round(height * py / 100)
    # Check the red petals around the transformed anchor, away from the border and handle.
    for attempt in range(10):
        data = c.local.adb("exec-out", "screencap", "-p")
        with Image.open(BytesIO(data)) as image:
            require(image.size == (500, HEIGHT), "Profil diferit.")
            rgb = image.crop((x - 34, y - 34, x + 34, y + 34)).convert("RGB")
            petals = sum(r > 115 and g < 95 and b < 90 and r > 2 * g for r, g, b in rgb.getdata())
        if petals > 1100:
            c.note("peony", frame=label, pixels=petals)
            # Keep the exact frame that was checked, including the selected outline.
            with (c.target / (label + ".png")).open("xb") as file:
                file.write(data)
            c.note("capture", name=label)
            return
        sleep(.6)
    raise c.rotation.Failure("Bujorul nu este vizibil în poziția salvată.")


def add():
    c.click("Straturi")
    nodes = w.wait_page("Invitația mea", "Ornamente · 0 din 8")
    tabs = c.inspect_controls(("Ornamente", "Poziție", "Straturi"), nodes)
    require(tabs["Ornamente"].get("selected") == "true", "Biblioteca nu este selectată.")
    for title in ("Bujor", "Porumbel", "Frunză", "Colț"):
        described("Adaugă ilustrația " + title, nodes=nodes)
    model.capture("M130")
    tool("Adaugă ilustrația Bujor")
    c.screen("Adaugi ornamentul?")
    c.dialog_button("Anulează")
    nodes = w.wait_page("Invitația mea", "Ornamente · 0 din 8")
    tool("Adaugă ilustrația Bujor", nodes=nodes)
    c.dialog_button("Adaugă")
    nodes = w.wait_page("Invitația mea", "Mărime · 70%")
    tab("Poziție", nodes)
    return frame(nodes)


def caption(name, suffix, nodes):
    pattern = re.compile(re.escape(name) + r" · (-?\d+)" + re.escape(suffix))
    for node in nodes:
        match = pattern.fullmatch(node.get("text", ""))
        if match:
            return int(match[1])
    raise c.rotation.Failure("Valoare inaccesibilă · " + name)


def move(area):
    x, y, width, height = area
    cx, cy = x + width//2, y + round(.84 * height)
    target_x, target_y = x + round(.30 * width), y + round(.64 * height)
    swipe(cx, cy, target_x, target_y)
    # The 70% ornament is 67px wide at this profile. Resize from its lower right
    # corner before rotating, then check the independent accessible size control.
    swipe(target_x + 34, target_y + 34, target_x + 45, target_y + 45)
    enlarged = caption("Mărime", "%", c.rotation.snapshot())
    require(85 <= enlarged <= 101, "Colțul nu a redimensionat ornamentul.")
    radius = round(enlarged * .48 + 60 * .58)
    swipe(target_x, target_y - radius, target_x + radius, target_y)
    nodes = c.rotation.snapshot()
    angle = caption("Rotire", "°", nodes)
    require(75 <= angle <= 100, "Mânerul nu a rotit ornamentul.")
    bar = described("Mărime", "SeekBar", nodes=nodes)
    left, top, right, bottom = bounds(bar)
    c.local.tap(round(left + .56 * (right-left)), (top+bottom)//2)
    nodes = c.rotation.snapshot()
    size = caption("Mărime", "%", nodes)
    require(105 <= size <= 135, "Mărimea nu s-a actualizat.")
    for alignment in ("Stânga", "Centru pe orizontală", "Dreapta", "Sus", "Jos"):
        left, top, right, bottom = bounds(described(alignment, nodes=nodes))
        require(min(right-left, bottom-top) >= 60, "Aliniere sub 48 dp.")
    tool("Jos", nodes=nodes)
    nodes = c.rotation.snapshot()
    require(described("Jos", nodes=nodes).get("selected") == "true", "Aliniere ignorată.")
    tool("Anulează modificarea", "ImageButton", nodes=nodes)
    nodes = w.wait_page("Invitația mea", f"Mărime · {size}%")
    c.inspect_controls((f"Rotire · {angle}°",), nodes)
    require(described("Jos", nodes=nodes).get("selected") == "false", "Aliniere neanulată.")
    rendered("M131", 30, 64, nodes)
    c.note("transform", angle=angle, size=size)
    c.click("Editează valorile și vizibilitatea")
    nodes = w.wait_page("Ornament", "Etichetă")
    values = {}
    for name in ("Orizontal (%)", "Vertical (%)", "Dimensiune (%)", "Rotire în grade"):
        field = c.visible_control(nodes, name, editor=True)
        if field is None:
            field = c.controls(name, editor=True)
            nodes = []
        values[name] = int(field.get("text"))
    px, py = values["Orizontal (%)"], values["Vertical (%)"]
    require(28 <= px <= 32 and 62 <= py <= 66 and values["Dimensiune (%)"] == size
            and values["Rotire în grade"] == angle, "Colectarea gesturilor sau anularea este incorectă.")
    desktop = c.controls("Calculator")
    require(desktop.get("checked") == "true", "Vizibilitate inițială greșită.")
    c.rotation.tap(desktop)
    c.click("Aplică")
    c.controls(f"Mărime · {size}%")
    return dict(x=px, y=py, scale=size, rotation=angle, opacity=100)


def stack():
    c.click("Straturi")
    nodes = c.screen(STACK)
    tab("Straturi", nodes)
    tab("Telefon", nodes)


def inspect_stack(label):
    # Compare coordinates only within one UI tree, after scrolling to the format tabs.
    c.controls("Telefon")
    nodes = c.rotation.snapshot()
    first, second = (c.visible_control(nodes, title) for title in (FLOWER, COPY))
    require(first is not None and second is not None and bounds(first)[1] < bounds(second)[1], "Ordine inversată.")
    c.inspect_controls(("Vizibil · Blocat", "Ascuns în acest format · Selectează"), nodes)
    described("Deblochează · Bujor", nodes=nodes)
    described("Mută înapoi · Bujor", enabled=False, nodes=nodes)
    described("Arată · " + COPY, nodes=nodes)
    model.capture(label)
    c.click("Calculator")
    tab("Calculator", c.screen("Ascuns în acest format · Blocat"))
    c.click("Telefon")
    nodes = c.screen("Vizibil · Blocat")
    tab("Telefon", nodes)
    c.click(FLOWER)
    nodes = c.screen("Poziție blocată.")
    tab("Poziție", nodes)
    c.inspect_controls(("Deblochează poziția",), nodes)


def leave(status):
    c.click("Gata")
    w.wait_page("Copertă", "Numele secțiunii")
    c.back()
    c.screen(status)


def edit_stack():
    c.click("Duplică ornamentul")
    stack()
    tool("Mută înapoi · " + COPY)
    tool("Ascunde · " + COPY)
    tool("Blochează · Bujor")
    inspect_stack("M132")
    leave(DIRTY)


def verify(owner, base, initial, pose):
    saved = model.draft(owner, base, 2)
    draft = saved["draft"]
    require(saved["id"] == initial["id"] and saved["version"] == initial["version"] + 1
            and not saved["publishedAt"] and not draft["publishedAt"]
            and draft["settings"] == initial["draft"]["settings"], "Schiță sau stil diferit.")
    document = deepcopy(draft["document"])
    layers = document["sections"][0]["content"].pop("decorations")
    require(document == initial["draft"]["document"], "Alte modificări în document.")
    duplicate, original = sorted(layers, key=lambda item: item["zIndex"])
    require(original["label"] == FLOWER and duplicate["label"] == COPY
            and original["id"] != duplicate["id"] and original["locked"] and not original.get("hidden")
            and not duplicate.get("locked") and duplicate["hidden"], "Ordine, blocare sau vizibilitate diferită.")
    media = str(UUID(original["mediaId"]))
    for layer, offset in ((original, 0), (duplicate, 7)):
        require(layer["kind"] == "image" and layer["mediaId"] == media and not layer.get("url")
                and set(layer["visibleOn"]) == {"mobile", "tablet"}
                and all(layer[key] == value + (offset if key in ("x", "y") else 0) for key, value in pose.items()),
                "Poziția, ilustrația sau formatele nu corespund.")
    with owner.open(qa.api._BASE + base + "/invitation-media/" + media, timeout=16) as response:
        require(response.status == 200 and response.headers.get_content_type() == "image/png", "PNG privat absent.")
        with Image.open(BytesIO(response.read(2_000_000))) as image:
            require(image.size == (640, 640) and image.format == "PNG" and image.mode == "RGBA"
                    and image.getchannel("A").getextrema() == (0, 255), "Ilustrația și-a pierdut transparența.")
    versions = qa.api._request(owner, base + model.SITE + "/versions")["items"]
    for entry, version in zip(versions, (draft, initial["draft"]), strict=True):
        require(not entry["isPublished"] and entry["document"] == version["document"], "Istoric greșit.")
    require(not qa.api._request(owner, base + "/campaigns")["items"]
            and not qa.api._request(owner, base + "/invitation-recipients")["items"], "Distribuire neașteptată.")
    c.note("ornaments", version=2, layers=2, locked=1, hidden=1, published=False)
    return saved


def exercise(owner):
    c.TITLE = "Ana & Mihai"
    c.sign_in()
    base, initial = fixture.prepare(owner)
    model.enter_studio()
    c.screen(SAVED)
    c.step("M130 · ilustrație locală, anulare și încărcare transparentă")
    with storage.local_storage():
        area = add()
    c.step("M131 · tragere, rotație, scalare, anulare și valori numerice")
    pose = move(area)
    c.step("M132 · duplicare, reordonare, ascundere și blocare")
    edit_stack()
    require(model.draft(owner, base, 1) == initial, "Scriere înainte de salvare.")
    c.click("Salvează schița")
    c.screen(SAVED)
    saved = verify(owner, base, initial, pose)
    c.step("M132 · repornire și recitire pe telefon și calculator")
    model.enter_studio()
    c.screen(SAVED)
    c.click("Straturi")
    nodes = w.wait_page("Invitația mea", "Poziție blocată.")
    rendered("M131-restored", pose["x"], pose["y"], nodes)
    stack()
    inspect_stack("M132-restored")
    leave(SAVED)
    require(verify(owner, base, initial, pose) == saved, "Schiță modificată la redeschidere.")
    c.back()
    c.controls("PLANUL TĂU")
    c.click("Schimbă evenimentul")
    w.wait_page("Evenimentele mele", c.TITLE)
    c.click("Deconectare")
    runner.login.welcome()
    runner.login.qa.no_saved_session()


if __name__ == "__main__":
    c.target = Path(sys.argv[1])
    c.target.mkdir(parents=True, exist_ok=False)
    signal.signal(signal.SIGTERM, lambda *_: sys.exit(143))
    try:
        runner.run(exercise, HEIGHT)
        print("PASS M130–132 · ornamente, transformări, straturi și persistență privată.")
    except (Exception, SystemExit) as exc:
        frames = [f.lineno for f in traceback.extract_tb(exc.__traceback__)]
        c.note("failure", error=type(exc).__name__, lines=frames)
        print("FAIL ornamente", c.stage, type(exc).__name__, frames)
        sys.exit(1)
    finally:
        (c.target / "audit.json").write_text(json.dumps(c.diagnostics, ensure_ascii=False, indent=2))
