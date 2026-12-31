#!/usr/bin/env python3
"""M151–153. Private Studio, detached opening edits, undo/redo and NestJS readback."""
from importlib.util import module_from_spec, spec_from_file_location
import json
from pathlib import Path
import re
import shlex
import signal
import sys
import traceback

from PIL import Image

sys.dont_write_bytecode = True
spec = spec_from_file_location("opening_catalog", Path(__file__).with_name("android-catalog-flow.py"))
catalog = module_from_spec(spec)
spec.loader.exec_module(catalog)
runner, model, c, w, qa, require = catalog.runner, catalog.model, catalog.c, catalog.w, catalog.qa, catalog.require
SAVED, DIRTY = "Schiță salvată", "Modificări nesalvate"
DURATION = "Durată în milisecunde"
MONOGRAM, MESSAGE = "A&M", "BunVenit"
PANEL, COLOR = "#741B30", "#B78136"
EXPECTED = dict(opening="matched", enabled=True, style="envelope", replay="first_visit",
                texture="cotton", accentColor=COLOR, panelColor=PANEL, backgroundColor="#F7F7F3",
                sealStyle="botanical", monogram=MONOGRAM, frontMessage=MESSAGE,
                durationMs=1000, coverImageUrl=None, coverMediaId=None)


def read(owner, base, number, original=None):
    site = model.draft(owner, base, number)
    draft = site["draft"]
    require(site["publishedAt"] is None and draft["publishedAt"] is None
            and draft["settings"]["template"] == "plan", "Modelul sau publicarea nu corespunde.")
    cover, = draft["document"]["sections"]
    require(cover["type"] == "hero" and cover["content"]["names"] == c.TITLE, "Copertă diferită.")
    versions = qa.api._request(owner, base + "/invitation-site/versions")["items"]
    require(len(versions) == number and all(v["isPublished"] is False and v["publishedAt"] is None
            and v["isCurrentDraft"] == (i == 0) for i, v in enumerate(versions))
            and not versions[-1]["settings"].get("experience")
            and all(versions[0][key] == draft[key] for key in ("id", "document", "settings", "contentHash")),
            "Istoricul deschiderii nu corespunde.")
    if number == 2:
        exp = draft["settings"]["experience"]
        require(exp == EXPECTED,
                "Setările plicului nu s-au păstrat sau preferința locală a fost publicată.")
        require(all(versions[1][k] == original["draft"][k] for k in ("id", "document", "settings", "contentHash")),
                "Versiunea inițială a fost rescrisă.")
    c.note("opening-draft", version=number, published=False)
    return site


def selected(label):
    node = c.controls(label)
    require(node.get("class") == "android.widget.Button" and node.get("selected") == "true",
            "Opțiunea nu este selectată.")


def description(label):
    item, = [n for n in c.rotation.snapshot() if n.get("content-desc") == label]
    return item


def sample(label, selected=False):
    item = description(label)
    require(item.get("clickable") == "true" and item.get("enabled") == "true"
            and item.get("selected") == str(selected).lower(), "Mostră inaccesibilă sau selecție incorectă.")
    return item


def capture_artwork(name):
    views = [n for n in c.rotation.snapshot() if n.get("content-desc") == "Plic, sigiliu botanic, " + MONOGRAM]
    c.note("opening-surface", bounds=[n.get("bounds") for n in views])
    node, = [n for n in views if int(re.findall(r"\d+", n.get("bounds"))[2]) -
             int(re.findall(r"\d+", n.get("bounds"))[0]) >= 430]
    left, top, right, bottom = map(int, re.findall(r"-?\d+", node.get("bounds")))
    require(0 <= left < right <= 500 and 0 <= top < bottom <= 1056 and right-left >= 430 and bottom-top >= 330,
            "Plicul este decupat sau lipsește din cadrul de referință.")
    model.capture(name)
    # Inspect the actual envelope only, excluding any selected buttons and
    # seal swatches below it. A correct label alone cannot prove rendering.
    with Image.open(c.target / (name + ".png")) as screenshot:
        pixels = screenshot.convert("RGB").crop((left, top, right, bottom))
        palette = pixels.getcolors(pixels.width * pixels.height)
    burgundy = sum(count for count, (r, g, b) in palette if r > 70 and r > 2*g and r > b > g)
    gold = sum(count for count, (r, g, b) in palette if r > 120 and r > g + 25 and g > b + 24)
    require(burgundy > 8000 and gold > 1000, "Previzualizare fără plic bordo sau sigiliu auriu.")
    c.note("opening-render", name=name, paper=burgundy, seal=gold)
    return burgundy, gold


def field(label, value):
    editor = c.controls(label, editor=True)
    require(editor.get("text", "") == value, "Câmpul nu corespunde · " + label)
    return editor


def type_design(editor, value, erase=0):
    # The ampersand in the reference monogram must reach Android as text.
    require(value in (MONOGRAM, PANEL[1:], "699", "3201"), "Text de test neacceptat.")
    c.rotation.tap(editor)
    c.sleep(.25)
    if erase:
        c.local.shell("input", "keyevent", "KEYCODE_MOVE_END", *(["KEYCODE_DEL"] * erase))
    c.local.shell("input", "text", shlex.quote(value))
    if b"mInputShown=true" in c.local.shell("dumpsys", "input_method"):
        c.back()
    c.sleep(.28)


def opening(mode):
    c.click("Plic")
    selected("Deschidere")
    selected(mode)
    if mode == "Model":
        description("Coperta ilustrată a modelului")


def header():
    # The title is centred above the usual tap zone. Anchor on the back icon
    # instead and scroll only in the right margin, away from form controls.
    for _ in range(5):
        for node in c.rotation.snapshot():
            if node.get("content-desc") == "Înapoi fără aplicare" and c.intents.center(node)[1] >= 30:
                return node
        c.local.shell("input", "swipe", "482", "330", "482", "860", "600")
        c.sleep(.45)
    raise c.rotation.Failure("Antetul deschiderii nu este vizibil.")


def leave():
    c.rotation.tap(header())
    c.screen(SAVED)


def abandon():
    opening("Model")
    c.click("Direct")
    selected("Direct")
    description("Deschidere directă în invitație")
    c.controls("Le poți arăta invitaților conținutul fără plic sau panouri.")
    c.click("Panouri")
    selected("Panouri")
    c.click("Sigiliu")
    selected("Sigiliu")
    c.fill("Monogramă", "QA")
    header()
    description("Două panouri, sigiliu cu monogramă, QA")
    model.capture("panels-local")
    c.click("Folosește inițialele automate · " + c.TITLE[0].upper())
    header()
    description("Două panouri, sigiliu cu monogramă, " + c.TITLE[0].upper())
    field("Monogramă", "")
    leave()


def customize():
    opening("Model")
    c.click("Plic asortat")
    selected("Plic asortat")
    c.controls("Materialul modelului · Hârtie milimetrică")
    sample("Textură · Asortată modelului", True)
    c.rotation.tap(sample("Textură · Hârtie cu petale"))
    sample("Textură · Hârtie cu petale", True)
    c.rotation.tap(sample("Textură · Bumbac presat"))
    c.controls("Bumbac presat")
    sample("Textură · Bumbac presat", True)
    sample("Textură · Hârtie cu petale")
    paper = c.controls("Hârtie", editor=True)
    require(re.fullmatch(r"#[a-fA-F0-9]{6}", paper.get("text", "")), "Hârtia nu are culoare validă.")
    type_design(paper, PANEL[1:], erase=6)
    field("Hârtie", PANEL)
    field("Fundalul deschiderii", EXPECTED["backgroundColor"])
    c.fill("Mesaj pe copertă", MESSAGE)
    header()
    c.click("Sigiliu")
    selected("Sigiliu")
    type_design(field("Monogramă", ""), MONOGRAM)
    field("Monogramă", MONOGRAM)
    c.controls("Culoarea sigiliului")
    c.rotation.tap(sample("Sigiliu roșu"))
    sample("Sigiliu roșu", True)
    field("Culoarea sigiliului", "#941C28")
    c.rotation.tap(sample("Sigiliu auriu"))
    sample("Sigiliu auriu", True)
    sample("Sigiliu roșu")
    field("Culoarea sigiliului", COLOR)
    c.controls("Folosește inițialele automate · " + c.TITLE[0].upper())
    catalog.choose("Stilul sigiliului", "Monogramă", "Botanic")
    header()
    seal = capture_artwork("M152")
    c.click("Deschidere")
    selected("Plic asortat")
    envelope = capture_artwork("M151")
    require(seal[1] > envelope[1], "Sigiliul nu a fost mărit în editor.")
    return seal


def motion():
    # The shared QA emulator has animator_duration_scale=0. This read-only
    # preference must follow Android, even with an explicit positive duration.
    c.controls("Repetă")
    box, = [n for n in c.rotation.snapshot() if n.get("text") == "Redu mișcarea"]
    require(box.get("checked") == "true" and box.get("enabled") == "false",
            "Reducerea mișcării nu respectă setarea telefonului.")
    c.controls("Telefonul a oprit animațiile. Previzualizarea trece direct la invitație.")


def timing():
    c.click("Animație")
    selected("Animație")
    c.click("Normal")
    selected("Normal")
    capture_artwork("M153")
    editor = field(DURATION, "1800")
    type_design(editor, "699", erase=4)
    c.click("Gata")
    field(DURATION, "699")
    model.capture("duration-invalid")
    c.click("Lent")
    selected("Lent")
    type_design(field(DURATION, "2800"), "3201", erase=4)
    c.click("Repetă")
    field(DURATION, "3201")
    c.click("Rapid")
    selected("Rapid")
    field(DURATION, "1000")
    model.capture("M153-rapid")
    motion()
    c.click("Repetă")
    w.wait_page("Previzualizare", "Repetă")
    c.controls(c.TITLE)
    model.capture("reduced-motion")
    c.back()
    selected("Animație")
    selected("Rapid")
    field(DURATION, "1000")


def restored(before):
    opening("Plic asortat")
    c.controls("Bumbac presat")
    c.controls("Hârtie")
    sample("Textură · Bumbac presat", True)
    field("Hârtie", PANEL)
    field("Fundalul deschiderii", EXPECTED["backgroundColor"])
    field("Mesaj pe copertă", MESSAGE)
    header()
    c.click("Sigiliu")
    selected("Sigiliu")
    description("Plic, sigiliu botanic, " + MONOGRAM)
    field("Monogramă", MONOGRAM)
    field("Culoarea sigiliului", COLOR)
    sample("Sigiliu auriu", True)
    c.controls("Botanic")
    header()
    after = capture_artwork("seal-restored")
    require(all(abs(a-b) <= a*.05 for a, b in zip(before, after)),
            "Aspectul plicului diferă după repornire.")
    c.click("Animație")
    selected("Rapid")
    field(DURATION, "1000")
    motion()
    leave()


def exercise(owner):
    c.step("prima schiță privată cu model ilustrat")
    c.sign_in()
    base = catalog.create_event(owner, "conference")
    w.assert_empty(owner, base)
    model.enter_studio()
    model.catalog("Orașul de mâine", "orasul")
    c.click("Folosește acest model")
    c.screen(DIRTY)
    c.click("Salvează schița")
    c.screen(SAVED)
    initial = read(owner, base, 1)
    c.step("abandonul panourilor și al monogramei fără aplicare")
    abandon()
    require(read(owner, base, 1) == initial, "Abandonarea a schimbat schița.")
    c.step("M151–152 · plic asortat, textură, mesaj și sigiliu")
    seal = customize()
    c.step("M153 · durată invalidă, presetări și mișcare redusă")
    timing()
    require(read(owner, base, 1) == initial, "Previzualizarea a modificat serverul.")
    c.step("aplicare, anulare și refacere ca o singură modificare")
    c.click("Gata")
    c.screen(DIRTY)
    c.rotation.tap(description("Anulează modificarea"))
    c.screen(SAVED)
    opening("Model")
    leave()
    require(read(owner, base, 1) == initial, "Anularea a schimbat serverul.")
    c.rotation.tap(description("Refă modificarea"))
    c.screen(DIRTY)
    require(read(owner, base, 1) == initial, "Refacerea a scris fără salvare.")
    c.click("Salvează schița")
    c.screen(SAVED)
    saved = read(owner, base, 2, initial)
    require(saved["id"] == initial["id"] and saved["version"] == initial["version"] + 1
            and saved["draft"]["document"] == initial["draft"]["document"]
            and {k: v for k, v in saved["draft"]["settings"].items() if k != "experience"}
            == initial["draft"]["settings"], "Deschiderea a schimbat restul invitației.")
    c.step("recitire după repornire din UI și NestJS")
    model.enter_studio()
    c.screen(SAVED)
    restored(seal)
    require(read(owner, base, 2, initial) == saved and not qa.api._request(owner, base + "/campaigns")["items"]
            and not qa.api._request(owner, base + "/invitation-recipients")["items"],
            "Altă versiune sau distribuire neașteptată.")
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
        runner.run(exercise, model.HEIGHT)
        print("PASS M151–153 · abandon, previzualizare redusă, anulare, refacere și persistență.")
    except (Exception, SystemExit) as exc:
        frames = [f.lineno for f in traceback.extract_tb(exc.__traceback__)]
        c.note("failure", error=type(exc).__name__, lines=frames)
        print("FAIL deschidere", c.stage, type(exc).__name__, frames)
        sys.exit(1)
    finally:
        (c.target / "audit.json").write_text(json.dumps(c.diagnostics, ensure_ascii=False, indent=2))
