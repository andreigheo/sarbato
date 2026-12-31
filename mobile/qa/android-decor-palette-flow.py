#!/usr/bin/env python3
"""M125–126. Apply a private event palette in Studio. Usage: android-decor-palette-flow.py OUTPUT"""
from copy import deepcopy
from importlib.util import module_from_spec, spec_from_file_location
import json
from pathlib import Path
import re
import signal
import sys
import traceback
from urllib.request import Request
from uuid import uuid4

from PIL import Image, ImageColor

sys.dont_write_bytecode = True
spec = spec_from_file_location("palette_fixture", Path(__file__).with_name("android-preflight-flow.py"))
fixture = module_from_spec(spec)
spec.loader.exec_module(fixture)
model = fixture.model
runner, c, w, qa, require = model.runner, model.c, model.w, model.qa, model.require
HEIGHT = 1056
SAVED, DIRTY = "Schiță salvată", "Modificări nesalvate"
NAMES = "Ana & Mihai"
CREATIVE = "/creative-state"
COVER, WHOLE = "Doar coperta", "Toată invitația"
TRY = "Încearcă paleta · Din decor"
DECOR = {"Salvie": "#71783D", "Unt": "#F5E2C8", "Teracotă": "#BC623E", "Prună": "#471437"}
DEFAULT, PAPER, ACCENT, INK = DECOR.values()
OPTIONS = ("Fundal uniform", "Culoarea textului", "Ornamente neblocate", "Accentul și paleta documentului")


def seed(owner):
    base, first = fixture.prepare(owner)
    empty = qa.api._request(owner, base + CREATIVE)
    require(empty["id"] is None and empty["version"] == 0 and not empty["palette"]
            and empty["workspaceId"] == first["workspaceId"], "Decor preexistent sau alt eveniment.")
    palette = [dict(id=str(uuid4()), name=name, hex=color) for name, color in DECOR.items()]
    payload = dict(conceptTitle="Salvie și unt", conceptDescription="", palette=palette, boards=[])
    decor = qa.api._request(owner, base + CREATIVE, method="PUT", csrf=qa.workspace.csrf(owner), body=payload)
    require(decor["version"] == 1 and decor["workspaceId"] == first["workspaceId"]
            and all(decor[k] == v for k, v in payload.items()), "Paleta privată nu a fost salvată.")

    # Separate locked and unlocked ornaments on a non-cover section. The
    # cover-only edit must leave both untouched, even when recoloring is on.
    doc = deepcopy(first["draft"]["document"])
    hero, schedule, _ = doc["sections"]
    hero["content"]["names"] = NAMES
    schedule["content"]["decorations"] = [
        dict(id="decor-" + str(uuid4()), kind="monogram", label="Inițiale", text=letter, x=x, y=15,
             scale=40, rotation=0, opacity=100, zIndex=i, color="#8D182B", locked=locked,
             visibleOn=["desktop", "tablet", "mobile"])
        for i, (letter, x, locked) in enumerate((("A", 12, False), ("M", 88, True)), 1)
    ]
    draft = dict(slug=first["slug"], accessPolicy="TOKEN_ONLY", defaultLanguage="ro", availableLanguages=["ro"],
                 settings=first["draft"]["settings"], document=doc)
    req = Request(qa.api._BASE + base + model.SITE + "/draft", method="PUT", data=json.dumps(draft).encode(),
                  headers={"Content-Type": "application/json", "X-CSRF-Token": qa.workspace.csrf(owner),
                           "If-Match": str(first["version"])})
    with owner.open(req, timeout=16) as response:
        require(response.status == 200, "Pregătirea ornamentelor a eșuat.")
        created = json.load(response)["data"]
    site = model.draft(owner, base, 2)
    require(created == site and site["draft"]["document"] == doc and site["draft"]["settings"] == draft["settings"],
            "Schița de pornire diferă.")
    return base, decor, [first, site]


def audit(owner, base, decor, history):
    require(model.draft(owner, base, len(history)) == history[-1], "Altă schiță sau scriere necerută.")
    versions = qa.api._request(owner, base + model.SITE + "/versions")["items"]
    for row, site in zip(versions, reversed(history), strict=True):
        require(not row["isPublished"] and not row["publishedAt"] and not site["publishedAt"]
                and row["isCurrentDraft"] == (site is history[-1])
                and all(row[k] == site["draft"][k] for k in ("id", "document", "settings", "contentHash")),
                "Istoric sau publicare neașteptată.")
    require(qa.api._request(owner, base + CREATIVE) == decor
            and not qa.api._request(owner, base + "/campaigns")["items"]
            and not qa.api._request(owner, base + "/invitation-recipients")["items"]
            and qa.api._request(owner, base + "/rsvp-form") is None,
            "Decor modificat, formular sau distribuire neașteptată.")
    c.note("palette-draft", version=len(history), published=False, recipients=0)


def palettes(frame=None):
    c.click("Palete")
    nodes = w.wait_page("Palete", "Din decor")
    require(any(n.get("content-desc") == "Coperta invitației · " + NAMES for n in nodes),
            "Paleta nu este asociată copertei curente.")
    if frame:
        c.capture(frame, HEIGHT)
    samples = {}
    for value in DECOR.values():
        # A saved document palette may repeat the same colors below the event palette.
        tile = next(n for n in nodes if n.get("content-desc") == "Alege culoarea " + value)
        x, y, right, bottom = map(int, re.findall(r"-?\d+", tile.get("bounds")))
        require(tile.get("clickable") == "true" and tile.get("enabled") == "true"
                and tile.get("selected") == str(value == DEFAULT).lower()
                and right-x >= 48 and bottom-y >= 48, "Mostră inaccesibilă.")
        if frame:
            with Image.open(c.target / (frame + ".png")) as image:
                colors = image.convert("RGB").crop((x, y, right, bottom)).getcolors((right-x)*(bottom-y))
                expected = ImageColor.getrgb(value)
                require(sum(count for count, rgb in colors if max(abs(a-b) for a, b in zip(rgb, expected)) < 4)
                        > 500, "Culoarea afișată diferă de cea salvată în decor.")
        samples[value] = tile
    return samples


def scope(whole=False):
    nodes = w.wait_page("Invitația mea", "Aplică paleta", COVER, WHOLE)
    require(any(n.get("content-desc") == "Coperta invitației · " + NAMES for n in nodes),
            "Previzualizarea copertei lipsește.")
    for label, checked in ((COVER, not whole), (WHOLE, whole)):
        radio, = [n for n in nodes if n.get("text") == label and n.get("class") == "android.widget.RadioButton"]
        require(radio.get("checked") == str(checked).lower() and radio.get("enabled") == "true",
                "Domeniul paletei diferă.")
    return nodes


def controls(accent, whole, uniform=True):
    c.controls(f"Fundal {PAPER} · Text {INK} · Accent {accent}")
    c.controls(OPTIONS[2])
    for attempt in range(3):
        nodes = c.rotation.snapshot()
        boxes = {n.get("text"): n for n in nodes if n.get("class") == "android.widget.CheckBox"}
        if all(label in boxes for label in OPTIONS):
            break
        if OPTIONS[-1] in boxes:
            break
        c.local.shell("input", "swipe", "482", "770", "482", "555", "500")
    require(all(label in boxes and boxes[label].get("checked") == "true" for label in OPTIONS[1:3])
            and OPTIONS[-1] in boxes and boxes[OPTIONS[-1]].get("enabled") == str(whole).lower()
            and (not whole or boxes[OPTIONS[-1]].get("checked") == "true"), "Opțiunile paletei diferă.")
    paper = c.controls(OPTIONS[0])
    if paper.get("checked") != str(uniform).lower():
        c.rotation.tap(paper)
        require(c.controls(OPTIONS[0]).get("checked") == str(uniform).lower(), "Fundalul ales nu s-a păstrat.")


def apply(owner, base, history, whole):
    c.click("Aplică")
    c.screen(DIRTY)
    previous = history[-1]
    require(model.draft(owner, base, len(history)) == previous, "Aplicarea a salvat fără confirmare.")
    c.click("Salvează schița")
    c.screen(SAVED)
    saved = model.draft(owner, base, len(history) + 1)
    expected = deepcopy(previous["draft"]["document"])
    settings = deepcopy(previous["draft"]["settings"])
    sections = expected["sections"]
    if whole:
        for section in sections:
            section["content"]["sectionStyle"] = dict(tone="custom", backgroundMode="solid",
                                                       backgroundColor=PAPER, textColor=INK)
        sections[1]["content"]["decorations"][0]["color"] = ACCENT
        for key in ("colors", "editorStyle"):
            settings[key].update(background=PAPER, surface=PAPER, text=INK, accent=ACCENT)
        settings["editorStyle"]["palette"] = [ACCENT, DEFAULT, PAPER, INK]
    else:
        # A text-only cover change must not turn the illustrated paper into a solid fill.
        sections[0]["content"]["sectionStyle"] = dict(textColor=INK)
    require(saved["version"] == previous["version"] + 1 and saved["id"] == previous["id"]
            and saved["slug"] == previous["slug"] and saved["draft"]["document"] == expected
            and saved["draft"]["settings"] == settings, "Aplicarea a modificat alte elemente sau nu a păstrat selecția.")
    history.append(saved)


def exercise(owner):
    c.sign_in()
    base, decor, history = seed(owner)
    c.step("M125 · paletă privată și model Bujor")
    model.enter_studio()
    c.screen(SAVED)
    palettes("M125")
    c.click(TRY)
    scope()
    c.step("M126 · previzualizare și renunțare fără versiune nouă")
    c.click(WHOLE)
    scope(True)
    controls(DEFAULT, True, uniform=False)
    c.click("Previzualizează")
    w.wait_page("Previzualizare", "Telefon")
    c.controls(NAMES)
    c.capture("M126-preview", HEIGHT)
    c.back()
    scope(True)
    c.capture("M126", HEIGHT)
    c.click("Renunță")
    c.screen(SAVED)
    audit(owner, base, decor, history)

    c.step("M126 · numai coperta, fără modificarea programului și a paletei globale")
    palettes()
    c.click(TRY)
    scope()
    c.capture("M126-cover", HEIGHT)
    controls(DEFAULT, False, uniform=False)
    apply(owner, base, history, False)
    audit(owner, base, decor, history)

    c.step("M126 · accent ales din decor și aplicare în toate secțiunile")
    samples = palettes()
    c.rotation.tap(samples[ACCENT])
    scope()
    c.click(WHOLE)
    scope(True)
    controls(ACCENT, True)
    apply(owner, base, history, True)
    c.step("M125 · repornire și recitire fără publicare")
    model.enter_studio()
    c.screen(SAVED)
    palettes("M125-restored")
    c.controls("Din schiță")
    c.click("Încearcă paleta · Din schiță")
    scope()
    c.controls(f"Fundal {PAPER} · Text {INK} · Accent {ACCENT}")
    c.click("Renunță")
    c.screen(SAVED)
    audit(owner, base, decor, history)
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
        print("PASS M125–126 · decor, copertă, invitație, ornamente blocate și repornire.")
    except (Exception, SystemExit) as exc:
        frames = [f.lineno for f in traceback.extract_tb(exc.__traceback__)]
        c.note("failure", error=type(exc).__name__, lines=frames)
        print("FAIL palete", c.stage, type(exc).__name__, frames)
        sys.exit(1)
    finally:
        (c.target / "audit.json").write_text(json.dumps(c.diagnostics, ensure_ascii=False, indent=2))
