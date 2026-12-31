#!/usr/bin/env python3
"""M091–093 at 500×1055 or M219 at 500×1056. Private decor only, no sharing."""
from hashlib import sha256
from importlib.util import module_from_spec, spec_from_file_location
from io import BytesIO
import json
from pathlib import Path
import re
import signal
import sys
from time import monotonic, sleep
import traceback
from urllib.request import Request
from uuid import uuid4

from PIL import Image, ImageChops, ImageOps, ImageStat

sys.dont_write_bytecode = True
spec = spec_from_file_location("photo_fixture", Path(__file__).with_name("android-preflight-flow.py"))
fixture = module_from_spec(spec)
spec.loader.exec_module(fixture)
runner, c, w, qa, require = fixture.runner, fixture.c, fixture.w, fixture.qa, fixture.require
SHARE = sys.argv[2:] == ["share"]
HEIGHT = 1056 if SHARE else 1055
ROOT = Path(__file__).resolve().parents[1] / "android/src/main/res/drawable-nodpi"
PANELS, BOARD, OTHER = "Panouri de inspirație", "Grădină de vară", "Cină în grădină"
STUDIO, CONCEPT = "Studio de design", "Decorul mesei"
NOTE = "Notă privată de probă"
PALETTE = (("Grenă", "#72111E"), ("In", "#F3E3D0"), ("Salvie", "#999D72"),
           ("Teracotă", "#C66A41"), ("Prună", "#441536"))
# Only the reviewed, unpopulated table settings bundled with the Android app.
FILES = (
    ("Bujori", "Flori", "setup_style_garden.webp", "6369627305123810082cc47deed609df42a7b67061fe4628f7a5e2b309d77779"),
    ("Ramuri de măslin", "Flori", "setup_style_minimal.webp", "38e45ae42d86ae4a9d4fb1a9dc615b9e15bbe5c391a6b68c0762908ac0c54cdb"),
    ("In brodat", "Textile", "setup_style_traditional.webp", "475a633721c1eb7a3a96c4a8af0ad65d1428a0ba8296c67e6eba4a8f1634caf7"),
    ("Hortensii", "Flori", "setup_style_modern.webp", "68ac528bbf743153bffebcd4a7837cf4183ea169486d74bbc477156f3200b114"),
    ("Masă cu lumânări", "Decor", "onboarding_garden.png", "56bec41a08c32c7b38ab66c9d60c3068753205135b21007ae8cabe8180d22a41"),
)


def prepare(owner):
    base, first = fixture.prepare(owner)
    route = base + "/creative-state"
    initial = qa.api._request(owner, route)
    require(initial["workspaceId"] == first["workspaceId"] and initial["id"] is None
            and initial["version"] == 0 and not initial["boards"] and not initial["palette"],
            "Eveniment diferit sau decor preexistent.")
    spec = spec_from_file_location("decor_upload", Path(__file__).with_name("android-studio-blocks-flow.py"))
    blocks = module_from_spec(spec)
    spec.loader.exec_module(blocks)
    blocks.qa, blocks.c = qa, c
    sources, items = {}, []
    for label, _, filename, digest in FILES[:3 if SHARE else 5]:
        data = (ROOT / filename).read_bytes()
        require(sha256(data).hexdigest() == digest, "Resursa de decor diferă de cea verificată.")
        with Image.open(BytesIO(data)) as original:
            sources[label] = original.convert("RGB")
            # The existing signed upload fixture expects PNG. Preserve the original pixel grid.
            encoded = BytesIO()
            original.save(encoded, format="PNG")
        blocks.gallery.test_pattern = lambda data=encoded.getvalue(): data
        # This checks the signed loopback destination, CLEAN scan and byte-for-byte authenticated read.
        media = blocks.upload(owner, base)
        items.append(dict(mediaId=media, url="", alt=label, caption=""))
    require(len({item["mediaId"] for item in items}) == len(items), "Fotografii duplicate.")
    draft = first["draft"]
    gallery = dict(id=str(uuid4()), type="custom", visible=True, title="Galerie",
                   content=dict(editorType="gallery", title="Galerie", layout="mosaic", items=items))
    payload = dict(slug=first["slug"], accessPolicy="TOKEN_ONLY", defaultLanguage="ro", availableLanguages=["ro"],
                   settings=draft["settings"], document=dict(sections=[*draft["document"]["sections"], gallery]))
    request = Request(qa.api._BASE + base + fixture.SITE + "/draft", method="PUT", data=json.dumps(payload).encode(),
                      headers={"Content-Type": "application/json", "X-CSRF-Token": qa.workspace.csrf(owner),
                               "If-Match": str(first["version"])})
    with owner.open(request, timeout=16) as response:
        require(response.status == 200, "Schița galeriei nu a fost salvată.")
        site = json.load(response)["data"]
    require(site == fixture.model.draft(owner, base, 2) and site["draft"]["document"] == payload["document"],
            "Fotografiile nu aparțin schiței private.")

    def board(name, indices):
        rows = [dict(id=str(uuid4()), kind="image", label=FILES[i][0], category=FILES[i][1], note=NOTE,
                     mediaId=items[i]["mediaId"], fileName=None, sourceUrl=None, colorHex=None, position=position)
                for position, i in enumerate(indices)]
        return dict(id=str(uuid4()), name=name, items=rows)

    boards = ([board(BOARD, [2, 1, 0])] if SHARE else
              [board(BOARD, [0, 1, 2, 4, 3]), board(OTHER, [4, 0])])
    decor = dict(conceptTitle=CONCEPT, conceptDescription="Bujori grena, in natural și lumânări.",
                 palette=[dict(id=str(uuid4()), name=name, hex=color) for name, color in PALETTE], boards=boards)
    saved = qa.api._request(owner, route, method="PUT", body=decor, csrf=qa.workspace.csrf(owner))
    require(saved["workspaceId"] == first["workspaceId"] and saved["version"] == 1
            and all(saved[key] == value for key, value in decor.items()), "Panourile diferă de pregătire.")
    return base, site, saved, sources


def visible_tiles(frame, labels):
    nodes = c.local.snapshot()
    require(nodes and all(n.get("package") == c.local.PKG for n in nodes), "Altă fereastră peste aplicație.")
    if frame == "M219":
        require(all(NOTE not in value for node in nodes for value in node.attrib.values()),
                "Notiță expusă în previzualizarea accesului.")
    boxes = []
    for name in labels:
        tile, = [n for n in nodes if n.get("content-desc") == name]
        x, y, right, bottom = map(int, re.findall(r"-?\d+", tile.get("bounds")))
        require(0 < x < right < 500 and 0 < y < bottom <= HEIGHT - 30 and min(right-x, bottom-y) >= 60,
                "Fotografie în afara zonei vizibile.")
        boxes.append((x, y, right, bottom))
    return boxes


def capture(frame, sources, labels):
    # StudioPhotoView exposes its label before the bitmap arrives. Confirm the actual
    # centre crop in each tile. Only write the original Android screenshot to disk.
    boxes = visible_tiles(frame, labels)
    c.note("photos", frame=frame, bounds=boxes)
    def preview(source, size):
        if frame == "M217":
            # The idea editor fits the entire photograph instead of cropping a thumbnail.
            return ImageOps.pad(source, size, color=(248, 247, 243))
        return ImageOps.fit(source, size)
    expected = [preview(sources[label], (r-x, b-y)) for label, (x, y, r, b) in zip(labels, boxes)]
    deadline = monotonic() + 18
    while True:
        raw = c.local.adb("exec-out", "screencap", "-p")
        with Image.open(BytesIO(raw)) as image:
            require(image.format == "PNG" and image.size == (500, HEIGHT), "Profil vizual diferit.")
            screen = image.convert("RGB")
        scores = []
        for box, photo in zip(boxes, expected):
            diff = ImageChops.difference(screen.crop(box).resize((32, 32)), photo.resize((32, 32)))
            scores.append(round(max(ImageStat.Stat(diff).mean), 2))
        if max(scores) <= 16:
            require(visible_tiles(frame, labels) == boxes, "Ecran schimbat în timpul capturii.")
            c.note("loaded-images", frame=frame, mean_channel_errors=scores)
            with (c.target / (frame + ".png")).open("xb") as file:
                file.write(raw)
            return
        require(monotonic() < deadline, "Fotografii absente, încă în verificare sau diferite.")
        sleep(.45)


def events():
    runner.login.stop_localqa()
    c.launch()
    c.rotation.tap(runner.login.welcome())
    w.wait_page("Evenimentele mele", c.TITLE)


def exercise(owner):
    c.TITLE = "Decor Test Mobil"
    c.sign_in()
    c.step("Decor privat · fotografii locale din aceeași schiță")
    base, site, decor, sources = prepare(owner)
    labels = [idea["label"] for idea in decor["boards"][0]["items"]]
    events()
    c.click(c.TITLE)
    c.read_label("PLANUL TĂU")
    w.enter_more()
    c.click("Instrumente și coordonare")
    w.wait_page("Organizare", "Calculator")
    c.click("Inspirație și decor")
    w.wait_page(PANELS, "Panourile mele", BOARD)
    if not SHARE:
        c.step("M091 · două panouri cu coperți")
        capture("M091", sources, [board["items"][0]["label"] for board in decor["boards"]])
    c.click(BOARD)
    w.wait_page(BOARD, "Paletă")
    if SHARE:
        c.step("M219 · trei fotografii, fără note sau distribuire")
        c.click("Partajare panou")
        w.wait_page("Partajare panou", BOARD, "Acces în echipă", "Acces extern")
        capture("M219", sources, labels)
        c.click("Înapoi la panou")
        w.wait_page(BOARD, "Paletă")
        c.step("M217 · fotografia din schiță, fără salvare")
        c.click("Fotografie din invitație")
        c.screen("Alege o fotografie")
        c.click("Galerie · 1")
        w.wait_page("Idee nouă", "Titlu", BOARD)
        c.fill("Titlu", "Mese în grădină")
        c.local.shell("input", "swipe", "482", "250", "482", "920", "450")
        sleep(.7)
        description = "Fotografie din invitația evenimentului"
        capture("M217", {description: sources[FILES[0][0]]}, [description])
    else:
        c.step("M092 · cinci fotografii și paletă")
        capture("M092", sources, labels)
        c.back()
        w.wait_page(PANELS, BOARD)
        c.step("M093 · copertă și concept")
        c.click(STUDIO)
        w.wait_page(STUDIO, "Concept", CONCEPT, "Descriere")
        capture("M093", sources, labels[:1])
    require(qa.api._request(owner, base + "/creative-state") == decor
            and fixture.model.draft(owner, base, 2) == site
            and not qa.api._request(owner, base + "/invitation-recipients")["items"]
            and not qa.api._request(owner, base + "/campaigns")["items"],
            "Modificare sau distribuire neașteptată.")
    events()
    c.click("Deconectare")
    runner.login.welcome()
    runner.login.qa.no_saved_session()


if __name__ == "__main__":
    if len(sys.argv) not in (2, 3) or sys.argv[2:] not in ([], ["share"]):
        raise SystemExit("Utilizare: android-decor-images-size.py OUTPUT [share]")
    c.target = Path(sys.argv[1])
    c.target.mkdir(parents=True, exist_ok=False)
    signal.signal(signal.SIGTERM, lambda *_: sys.exit(143))
    try:
        runner.run(exercise, HEIGHT)
        print("PASS capturi cu fotografii", "M219 și M217" if SHARE else "M091–M093")
    except (Exception, SystemExit) as exc:
        lines = [f.lineno for f in traceback.extract_tb(exc.__traceback__)]
        c.note("failure", error=type(exc).__name__, lines=lines)
        print("FAIL decor", c.stage, type(exc).__name__, lines)
        sys.exit(1)
    finally:
        (c.target / "audit.json").write_text(json.dumps(c.diagnostics, ensure_ascii=False, indent=2))
