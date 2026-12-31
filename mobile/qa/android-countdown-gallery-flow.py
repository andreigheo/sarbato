#!/usr/bin/env python3
"""M137 and M138. Usage: android-countdown-gallery-flow.py OUTPUT [countdown]."""
from datetime import datetime, timedelta
from importlib.util import module_from_spec, spec_from_file_location
import json
from pathlib import Path
import re
import signal
from struct import pack
import sys
from time import sleep
import traceback
from urllib.request import Request
from uuid import uuid4
from zoneinfo import ZoneInfo
from zlib import compress, crc32

from PIL import Image

sys.dont_write_bytecode = True


def load(name):
    spec = spec_from_file_location(name, Path(__file__).with_name(name + ".py"))
    module = module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


fixture = load("android-preflight-flow")
model = fixture.model
moments = load("android-moments-editor-flow")
moments.c = fixture.c
runner, c, w, qa, require = model.runner, model.c, model.w, model.qa, model.require
HEIGHT = 1056
GALLERY = sys.argv[2:] != ["countdown"]
ZONE = ZoneInfo("Europe/Bucharest")
CLOCK, SHOW = "Numărătoare", "Arată orele"
HEADING = "MAI SUNT"
SAVED, DIRTY = "Schiță salvată", "Modificări nesalvate"
PHOTOS = (("Apus", (206, 90, 43)), ("Padure", (42, 116, 73)), ("Cer", (38, 90, 166)))
ORDER = (1, 0, 2)
CAPTION = "LuminaSeara"


def pattern(rgb):
    # Three distinct 3:2 calibration images. The centre remains stable under a centred crop.
    def chunk(tag, data):
        return pack(">I", len(data)) + tag + data + pack(">I", crc32(tag + data))
    pixels = b"".join(b"\0" + bytes(ch + y // 2 - 30 for ch in rgb) * 180 for y in range(120))
    return (b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", pack(">IIBBBBB", 180, 120, 8, 2, 0, 0, 0))
            + chunk(b"IDAT", compress(pixels)) + chunk(b"IEND", b""))


def gallery_seed(owner, base, site):
    blocks = load("android-studio-blocks-flow")
    blocks.qa, blocks.c = qa, c
    items = []
    for label, color in PHOTOS:
        image = pattern(color)
        blocks.gallery.test_pattern = lambda data=image: data
        media = blocks.upload(owner, base)
        items.append(dict(mediaId=media, url="", alt=label, caption=""))
    require(len({item["mediaId"] for item in items}) == 3, "Imaginile nu sunt distincte.")
    draft = site["draft"]
    section = dict(id=str(uuid4()), type="custom", visible=True, title="Galerie",
                   content=dict(editorType="gallery", title="Galerie", layout="mosaic", items=items))
    payload = dict(slug=site["slug"], accessPolicy="TOKEN_ONLY", defaultLanguage="ro", availableLanguages=["ro"],
                   settings=draft["settings"], document=dict(sections=[*draft["document"]["sections"], section]))
    request = Request(qa.api._BASE + base + model.SITE + "/draft", method="PUT", data=json.dumps(payload).encode(),
                      headers={"Content-Type": "application/json", "X-CSRF-Token": qa.workspace.csrf(owner),
                               "If-Match": str(site["version"])})
    with owner.open(request, timeout=16) as response:
        require(response.status == 200, "Galeria nu a fost salvată.")
        created = json.load(response)["data"]
    saved = model.draft(owner, base, 2)
    require(created == saved and saved["draft"]["document"] == payload["document"], "Schiță diferită.")
    return saved


def clock_value():
    return datetime.fromisoformat(fixture.DATE + "T16:00:00").replace(tzinfo=ZONE)


def days():
    now = int(c.local.shell("date", "+%s").strip())
    counts = {max(0, int((clock_value().timestamp()-now+margin)//86400)) for margin in (-3, 0, 90)}
    return {f"{count:02d} " + ("zi" if count == 1 else "zile") for count in counts}


def countdown():
    c.step("M137 · numărătoare și anularea unei secțiuni noi")
    c.click("Adaugă o secțiune")
    c.screen("Adaugă o secțiune")
    c.click(CLOCK)
    c.screen(CLOCK)
    c.fill("Titlu", "Abandon")
    c.back()
    c.screen("Adaugă o secțiune")
    c.back()
    c.screen(SAVED)
    c.click("Adaugă o secțiune")
    c.screen("Adaugă o secțiune")
    c.click(CLOCK)
    c.screen(CLOCK)
    title = c.controls("Titlu", editor=True)
    require(not title.get("text"), "Titlul nu era gol la revenire.")
    c.rotation.tap(title)
    sleep(.25)
    c.local.shell("input", "text", "MAI%sSUNT")
    if b"mInputShown=true" in c.local.shell("dumpsys", "input_method"):
        c.back()
    require(c.controls("Titlu", editor=True).get("text") == HEADING, "Titlu diferit.")
    require(c.controls("Data", editor=True).get("text") == fixture.DATE, "Data evenimentului diferă.")
    moments.calendar_input("Ora", "16:00")
    show = c.controls(SHOW)
    require(show.get("checked") == "true", "Orele nu sunt afișate implicit.")
    c.rotation.tap(show)
    require(c.controls(SHOW).get("checked") == "false", "Afișarea orelor nu s-a schimbat.")
    for _ in range(5):
        nodes = c.rotation.snapshot()
        if days() & {n.get("text") for n in nodes} and any(n.get("text") == CLOCK for n in nodes):
            break
        c.local.shell("input", "swipe", "482", "370", "482", "850", "500")
        sleep(.35)
    else:
        raise c.rotation.Failure("Numărul de zile sau antetul nu corespunde ecranului de editare.")
    require(c.visible_control(nodes, "Data", editor=True) is not None
            and c.visible_control(nodes, "Ora", editor=True) is not None,
            "Data și ora nu se văd simultan cu previzualizarea.")
    model.capture("M137")
    c.click("Gata")
    c.screen(DIRTY)


def verify(owner, base, previous):
    saved = model.draft(owner, base, previous["draft"]["versionNumber"] + 1)
    draft = saved["draft"]
    require(saved["id"] == previous["id"] and saved["publishedAt"] is None and draft["publishedAt"] is None
            and draft["settings"] == previous["draft"]["settings"], "Publicare sau schimbare de stil.")
    rows = draft["document"]["sections"]
    original = previous["draft"]["document"]["sections"]
    require(rows[:3] == original[:3] and len(rows) == len(original) + 1
            and len({row["id"] for row in rows}) == len(rows), "Ordine sau secțiuni incorecte.")
    last = rows[-1]
    timer = last["content"]
    when = datetime.fromisoformat(timer["date"])
    require(last["type"] == "countdown" and last["visible"] and timer["title"] == HEADING
            and timer["timezone"] == ZONE.key and when == clock_value()
            and when.utcoffset() == clock_value().utcoffset() and timer["showHours"] is False,
            "Data, ora, fusul sau unitățile numărătorii diferă.")
    if GALLERY:
        photo = rows[3]
        content = photo["content"]
        require(photo["id"] == original[3]["id"] and photo["type"] == "custom" and photo["visible"]
                and content["editorType"] == "gallery" and content["layout"] == "mosaic",
                "Galeria nu mai are aranjarea aleasă.")
        for row, index in zip(content["items"], ORDER, strict=True):
            expected = original[3]["content"]["items"][index]
            require(row["mediaId"] == expected["mediaId"] and row["alt"] == expected["alt"]
                    and row["caption"] == (CAPTION if index == 0 else "") and not row.get("url"),
                    "Ordinea sau legenda galeriei nu corespunde.")
    require(qa.api._request(owner, base + "/rsvp-form") is None
            and all(not qa.api._request(owner, base + path)["items"] for path in ("/invitation-recipients", "/campaigns")),
            "Formular sau distribuire neașteptată.")
    c.note("verified-draft", version=draft["versionNumber"], photos=3 if GALLERY else 0, published=False)
    return saved


def thumbnail(action, number):
    c.controls("Fotografii · 3")
    marker = f"{action} fotografia {number} din 3"
    for _ in range(3):
        controls = [n for n in c.rotation.snapshot() if n.get("content-desc") == marker]
        if controls:
            match, = controls
            x, y, right, bottom = map(int, re.findall(r"\d+", match.get("bounds")))
            if bottom-y >= 48 and right-x >= 48:
                require(match.get("clickable") == "true", "Miniatura nu are acțiunea așteptată.")
                c.rotation.tap(match)
                return
        c.local.shell("input", "swipe", "482", "760", "482", "600", "440")
        sleep(.35)
    raise c.rotation.Failure("Acțiunea miniaturii nu a devenit vizibilă.")


def layout(label):
    c.click(label)
    require(c.controls(label).get("selected") == "true", "Aranjarea nu a fost selectată.")


def open_gallery():
    c.click("Galerie")
    c.click("Fotografii")
    c.screen("Galerie")
    c.controls("Fotografii · 3")


def mosaic(label):
    nodes = c.rotation.snapshot()
    rectangles = []
    for position, index in enumerate(ORDER, 1):
        marker = f"Editează fotografia {position} · {PHOTOS[index][0]}"
        photo, = [n for n in nodes if n.get("content-desc") == marker]
        rectangles.append(tuple(map(int, re.findall(r"\d+", photo.get("bounds")))))
    a, b, d = rectangles
    require(a[2] <= b[0] == d[0] and b[3] <= d[1] and a[1] == b[1] and a[3] > d[1],
            "Mozaicul nu conține un panou în stânga și două în dreapta.")
    sleep(.6)
    model.capture(label)
    with Image.open(c.target / (label + ".png")) as source:
        rgb = source.convert("RGB")
    for rect, index in zip(rectangles, ORDER, strict=True):
        x, y, right, bottom = rect
        pixel = rgb.getpixel(((x+right)//2, (y+bottom)//2))
        require(max(abs(a-b) for a, b in zip(pixel, PHOTOS[index][1])) < 18,
                "Fotografia nu corespunde poziției sau descrierii.")


def edit_gallery():
    c.step("M138 · anularea ștergerii, ordinea, legenda și aranjarea galeriei")
    open_gallery()
    thumbnail("Elimină", 2)
    c.screen("Elimini fotografia?")
    c.dialog_button("Anulează")
    thumbnail("Editează", 1)
    w.wait_page("Fotografia 1 din 3", "Legendă", "Descriere accesibilă")
    require(c.controls("Descriere accesibilă", editor=True).get("text") == PHOTOS[0][0], "Altă fotografie.")
    c.fill("Legendă", CAPTION)
    c.click("Mută fotografia mai jos")
    c.controls("Fotografii · 3")
    layout("Grilă")
    layout("Carusel")
    layout("Mozaic")
    # Reopen at the top after UI scrolling down to the layout controls.
    c.click("Gata")
    c.click("Fotografii")
    c.screen("Fotografii · 3")
    mosaic("M138")
    c.click("Gata")
    c.click("Aplică modificările")
    c.screen(DIRTY)


def exercise(owner):
    c.TITLE = "Ana & Mihai"
    # Preserve the reference date while it is in the future.
    today = datetime.now(ZONE).date()
    if clock_value().date() <= today:
        fixture.DATE = (today + timedelta(days=258)).isoformat()
    c.sign_in()
    c.step("Schiță Bujor privată și imagini sintetice locale")
    base, initial = fixture.prepare(owner)
    if GALLERY:
        initial = gallery_seed(owner, base, initial)
    model.enter_studio()
    c.screen(SAVED)
    countdown()
    if GALLERY:
        edit_gallery()
    require(model.draft(owner, base, initial["draft"]["versionNumber"]) == initial, "Scriere înainte de salvare.")
    c.step("Salvare și recitire privată")
    c.click("Salvează schița")
    c.screen(SAVED)
    saved = verify(owner, base, initial)
    c.step("Verificare după repornire")
    model.enter_studio()
    c.screen(SAVED)
    c.click(CLOCK)
    require(c.controls("Data", editor=True).get("text") == fixture.DATE
            and c.controls("Ora", editor=True).get("text") == "16:00"
            and c.controls(SHOW).get("checked") == "false", "Numărătoare schimbată după repornire.")
    model.capture("M137-restored")
    c.back()
    c.screen(SAVED)
    if GALLERY:
        open_gallery()
        mosaic("M138-restored")
        thumbnail("Editează", 2)
        w.wait_page("Fotografia 2 din 3", "Legendă", "Descriere accesibilă")
        require(c.controls("Legendă", editor=True).get("text") == CAPTION and
                c.controls("Descriere accesibilă", editor=True).get("text") == PHOTOS[0][0],
                "Legenda și descrierea nu au urmat fotografia.")
        c.back()
        c.click("Gata")
        c.back()
        c.screen(SAVED)
    c.click("Previzualizează")
    c.screen("Previzualizare")
    c.controls(HEADING)
    c.controls("Verifică textul și ordinea secțiunilor. Imaginile externe și efectele pot diferi pe pagina publică.")
    require(days() & {n.get("content-desc") for n in c.rotation.snapshot()},
            "Numărătoarea din previzualizare nu afișează exclusiv zilele.")
    model.capture("M137-preview")
    c.back()
    c.screen(SAVED)
    require(verify(owner, base, initial) == saved, "Schiță modificată la recitire.")
    c.back()
    c.controls("PLANUL TĂU")
    c.click("Schimbă evenimentul")
    w.wait_page("Evenimentele mele", c.TITLE)
    c.click("Deconectare")
    runner.login.welcome()
    runner.login.qa.no_saved_session()


if __name__ == "__main__":
    if len(sys.argv) < 2 or sys.argv[2:] not in ([], ["countdown"]):
        sys.exit(__doc__)
    c.target = Path(sys.argv[1])
    c.target.mkdir(parents=True, exist_ok=False)
    signal.signal(signal.SIGTERM, lambda *_: sys.exit(143))
    try:
        runner.run(exercise, HEIGHT)
        print("PASS M137 · numărătoare, repornire și schiță privată" + (" · M138 galerie" if GALLERY else ""))
    except (Exception, SystemExit) as exc:
        frames = [f.lineno for f in traceback.extract_tb(exc.__traceback__)]
        c.note("failure", error=type(exc).__name__, lines=frames)
        print("FAIL numărătoare și galerie", c.stage, type(exc).__name__, frames)
        sys.exit(1)
    finally:
        (c.target / "audit.json").write_text(json.dumps(c.diagnostics, ensure_ascii=False, indent=2))
