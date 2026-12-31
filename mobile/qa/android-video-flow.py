#!/usr/bin/env python3
"""M150. Usage: android-video-flow.py OUTPUT [poster]. No playback or public links opened."""
from importlib.util import module_from_spec, spec_from_file_location
from pathlib import Path
import json
import re
import signal
import sys
from time import sleep
import traceback
from uuid import UUID

sys.dont_write_bytecode = True
spec = spec_from_file_location("video_fixture", Path(__file__).with_name("android-preflight-flow.py"))
fixture = module_from_spec(spec)
spec.loader.exec_module(fixture)
model = fixture.model
runner, c, w, qa, require = model.runner, model.c, model.w, model.qa, model.require
HEIGHT = 1056
POSTER = sys.argv[2:] == ["poster"]
URL = "https://video.example.test/clip.mp4"
HTTP = "http://video.example.test/clip.mp4"
PHOTO = "https://video.example.test/clip.jpg"
ADDRESS, CHECK, APPLY = "Adresă HTTPS", "Verifică videoclipul", "Gata"
ALT, CAPTION, TITLE = "DouaBenziColorate", "Deschiderea", "InceputulNostru"
SAVED, DIRTY = "Schiță salvată", "Modificări nesalvate"


def enter_link(previous, value):
    require(previous in ("", HTTP, PHOTO) and value in (HTTP, PHOTO, URL), "Adresă de test necunoscută.")
    field = c.controls(ADDRESS, editor=True)
    require(field.get("text", "") == previous or (not previous and field.get("text") == "https://…/film.mp4"),
            "Adresa de pornire diferă.")
    c.local.tap(*c.intents.center(field))
    sleep(.3)
    if previous:
        c.local.shell("input", "keyevent", "KEYCODE_MOVE_END", *(["KEYCODE_DEL"] * len(previous)))
    c.local.shell("input", "text", value)
    sleep(.3)
    if b"mInputShown=true" in c.local.shell("dumpsys", "input_method"):
        c.back()
    require(c.controls(ADDRESS, editor=True).get("text") == value, "Adresa introdusă diferă.")


def reject(action, expected, value):
    c.click(action)
    button, nodes = c.intents.wait_for(c.local, "Button", "Am înțeles", timeout=12)
    require(button.get("resource-id") == "android:id/button1" and expected in {n.get("text") for n in nodes},
            "Eroare diferită la validarea adresei.")
    model.capture("M150-http" if value == HTTP else "M150-format")
    c.rotation.tap(button)
    require(c.controls(ADDRESS, editor=True).get("text") == value, "Validarea a pierdut datele.")


def cancel_external(preview=False):
    if preview:
        c.inspect_controls((TITLE, CAPTION))
        poster, = [n for n in c.rotation.snapshot() if n.get("content-desc") == TITLE + " · " + ALT]
        x, y, right, bottom = map(int, re.findall(r"\d+", poster.get("bounds")))
        require(poster.get("clickable") == "true" and min(right - x, bottom - y) >= 60,
                "Previzualizarea video nu este accesibilă.")
        sleep(.6)
        model.capture("M150-preview")
        if POSTER:
            from PIL import Image
            with Image.open(c.target / "M150-preview.png") as screen:
                rgb = screen.convert("RGB")
            for fraction, expected in ((.25, (117, 62, 101)), (.75, (255, 182, 151))):
                sample = rgb.getpixel((round(x + (right-x) * fraction), (y+bottom)//2))
                require(max(abs(a-b) for a, b in zip(sample, expected)) < 22, "Coperta nu redă imaginea salvată.")
        c.rotation.tap(poster)
    else:
        c.click(CHECK)
    button, nodes = c.intents.wait_for(c.local, "Button", "Anulează", timeout=12)
    require(button.get("resource-id") == "android:id/button2" and button.get("clickable") == "true",
            "Acțiunea negativă nu poate fi identificată.")
    try:
        labels = {n.get("text", "") for n in nodes}
        require("Vei deschide un link extern către video.example.test." in labels
                and not any("://" in text or "@" in text for text in labels),
                "Dialogul nu identifică exclusiv gazda.")
        model.capture("M150-preview-cancel" if preview else "M150-cancel")
    finally:
        c.rotation.tap(button)
    if preview:
        c.controls(CAPTION)
    else:
        require(c.controls(ADDRESS, editor=True).get("text") == URL, "Anularea a schimbat adresa.")


def fields(poster):
    nodes = c.rotation.snapshot()
    for label, expected in (("Titlu", TITLE), (ADDRESS, URL), ("Descriere accesibilă", ALT), ("Legendă", CAPTION)):
        node = c.visible_control(nodes, label, editor=True)
        if node is None:
            node = c.controls(label, editor=True)
            nodes = []
        require(node.get("text") == expected, "Valoare diferită la " + label)
    c.controls("Înlocuiește coperta" if poster else "Imagine de copertă")
    if poster:
        c.controls("Elimină coperta")


def add_poster():
    # Reuse the local PNG fixture and exact-URI cleanup. No picker screenshots or camera use.
    spec = spec_from_file_location("video_gallery", Path(__file__).with_name("android-gallery-flow.py"))
    gallery = module_from_spec(spec)
    spec.loader.exec_module(gallery)
    gallery.storage.c = c
    picker = gallery.load("android-scan-flow")
    picker.c = picker.media.c = c
    picker.OPEN = "Imagine de copertă"
    picker.media.make_png = gallery.test_pattern
    image = gallery.test_pattern()
    with gallery.storage.local_storage(), picker.media.local_png() as name:
        source = picker.source_uri(name, image)
        try:
            picker.choose(name)
            c.screen("Încadrare")
            c.click("Încarcă în schiță")
            c.controls("Înlocuiește coperta")
            fields(True)
            picker.source_uri(name, image, source)
        finally:
            picker.close_picker()


def verify(owner, base, initial):
    saved = model.draft(owner, base, 2)
    draft = saved["draft"]
    require(saved["publishedAt"] is None and draft["publishedAt"] is None
            and draft["settings"] == initial["draft"]["settings"], "Publicare sau schimbare de stil.")
    rows = draft["document"]["sections"]
    require(rows[:-1] == initial["draft"]["document"]["sections"]
            and len({row["id"] for row in rows}) == len(rows), "Alte secțiuni modificate.")
    row = rows[-1]
    content = row["content"]
    expected = dict(blockKind="video", title=TITLE, url=URL, alt=ALT, caption=CAPTION)
    require(row["type"] == "custom" and row["visible"] is True and row["title"] == "Video"
            and all(content.get(k) == v for k, v in expected.items()) and not content.get("posterUrl"),
            "Conținut video diferit sau copertă externă.")
    if POSTER:
        require(str(UUID(content["posterMediaId"])) == content["posterMediaId"]
                and content["posterFileName"] == "Fotografie", "Copertă locală lipsă.")
    else:
        require(not content.get("posterMediaId") and not content.get("posterFileName"), "Copertă neașteptată.")
    history = qa.api._request(owner, base + model.SITE + "/versions")["items"]
    for entry, version in zip(history, (draft, initial["draft"]), strict=True):
        require(not entry["isPublished"] and all(entry[key] == version[key]
                for key in ("id", "document", "settings", "contentHash")), "Istoricul schiței diferă.")
    require(qa.api._request(owner, base + "/rsvp-form") is None
            and not qa.api._request(owner, base + "/campaigns")["items"]
            and not qa.api._request(owner, base + "/invitation-recipients")["items"],
            "Formular, campanie sau destinatari neașteptați.")
    c.note("video-readback", version=2, poster=POSTER, published=False)
    return saved


def exercise(owner):
    c.TITLE = "Ana & Mihai"
    c.sign_in()
    c.step("M150 · schiță privată Bujor și anularea unei secțiuni noi")
    base, initial = fixture.prepare(owner)
    model.enter_studio()
    c.screen(SAVED)
    c.click("Adaugă o secțiune")
    c.screen("Adaugă o secțiune")
    c.click("Video")
    c.fill("Titlu", "Abandon")
    c.back()
    c.screen("Adaugă o secțiune")
    c.back()
    c.screen(SAVED)
    require(model.draft(owner, base, 1) == initial, "Anularea a scris în schiță.")
    c.step("M150 · validare locală, confirmarea gazdei și anularea deschiderii")
    c.click("Adaugă o secțiune")
    c.screen("Adaugă o secțiune")
    c.click("Video")
    c.fill("Titlu", TITLE)
    enter_link("", HTTP)
    reject(APPLY, "Introdu un link video HTTPS valid.", HTTP)
    enter_link(HTTP, PHOTO)
    reject(CHECK, "Alege un videoclip MP4 sau WebM.", PHOTO)
    enter_link(PHOTO, URL)
    c.fill("Descriere accesibilă", ALT)
    caption = c.controls("Legendă", editor=True)
    require(caption.get("text", "") in ("", "Subtitrare sau context"), "Legendă neașteptată.")
    c.local.type_at(*c.intents.center(caption), CAPTION)
    cancel_external()
    fields(False)
    if POSTER:
        c.step("M150 · copertă sintetică în stocarea locală")
        add_poster()
    c.controls(APPLY)
    model.capture("M150")
    c.click(APPLY)
    c.screen(DIRTY)
    require(model.draft(owner, base, 1) == initial, "Scriere înainte de salvare.")
    c.step("M150 · salvare și recitire după repornire")
    c.click("Salvează schița")
    c.screen(SAVED)
    saved = verify(owner, base, initial)
    model.enter_studio()
    c.screen(SAVED)
    c.click("Video")
    fields(POSTER)
    model.capture("M150-restored")
    c.back()
    c.screen(SAVED)
    c.click("Previzualizează")
    c.screen("Previzualizare")
    cancel_external(preview=True)
    c.back()
    c.screen(SAVED)
    require(verify(owner, base, initial) == saved, "Previzualizarea sau repornirea a schimbat schița.")
    c.back()
    c.controls("PLANUL TĂU")
    c.click("Schimbă evenimentul")
    w.wait_page("Evenimentele mele", c.TITLE)
    c.click("Deconectare")
    runner.login.welcome()
    runner.login.qa.no_saved_session()


if __name__ == "__main__":
    if len(sys.argv) < 2 or sys.argv[2:] not in ([], ["poster"]):
        sys.exit(__doc__)
    c.target = Path(sys.argv[1])
    c.target.mkdir(parents=True, exist_ok=False)
    signal.signal(signal.SIGTERM, lambda *_: sys.exit(143))
    try:
        runner.run(exercise, HEIGHT)
        print("PASS M150 · validare video, anulare, repornire, schiță privată, copertă", POSTER)
    except (Exception, SystemExit) as exc:
        frames = [f.lineno for f in traceback.extract_tb(exc.__traceback__)]
        c.note("failure", error=type(exc).__name__, lines=frames)
        print("FAIL M150", c.stage, type(exc).__name__, frames)
        sys.exit(1)
    finally:
        (c.target / "audit.json").write_text(json.dumps(c.diagnostics, ensure_ascii=False, indent=2))
