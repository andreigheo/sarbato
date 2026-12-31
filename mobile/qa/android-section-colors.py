#!/usr/bin/env python3
"""M143. Private dress-code palette from the Bujor template. Usage: android-section-colors.py OUTPUT"""
from importlib.util import module_from_spec, spec_from_file_location
import json
from pathlib import Path
import re
import signal
import sys
import traceback
from uuid import uuid4

from PIL import Image, ImageColor

sys.dont_write_bytecode = True
spec = spec_from_file_location("sections", Path(__file__).with_name("android-section-flow.py"))
sections = module_from_spec(spec)
spec.loader.exec_module(sections)
runner, model, qa, w, c, require = sections.runner, sections.model, sections.qa, sections.w, sections.c, sections.require
DRESS, = (item for item in sections.GROUPS["attendance"] if item.frame == "M143")
SAVED = "Schiță salvată"


def seed(owner, base):
    # Leave editorStyle absent so the native palette has to come from the packaged template.
    w.assert_empty(owner, base)
    cover = dict(id="hero", type="hero", title="Copertă", visible=True, content=dict(names=c.TITLE))
    payload = dict(slug="qa-colors-" + uuid4().hex, accessPolicy="TOKEN_ONLY", defaultLanguage="ro",
                   availableLanguages=["ro"], settings=dict(template="bujor"), document=dict(sections=[cover]))
    qa.api._request(owner, base + model.SITE + "/draft", method="PUT", body=payload, csrf=qa.workspace.csrf(owner))
    initial = model.draft(owner, base, 1)
    draft = initial["draft"]
    require(draft["document"] == payload["document"] and draft["settings"]["template"] == "bujor"
            and not draft["settings"].get("editorStyle"), "Schița de pornire este diferită.")
    catalog = Path(__file__).resolve().parents[1] / "android/src/main/assets/catalog.json"
    design, = [row["design"] for row in json.loads(catalog.read_text()) if row["id"] == draft["settings"]["template"]]
    return initial, [code.upper() for code in design["palette"]]


def add(owner, base, initial, palette):
    c.click("Adaugă o secțiune")
    nodes = c.screen("Adaugă o secțiune")
    c.rotation.tap(c.inspect_controls((DRESS.label,), nodes)[DRESS.label])
    nodes = w.wait_page(DRESS.label, "Numele secțiunii")
    name = c.visible_control(nodes, "Numele secțiunii", editor=True)
    require(name is not None and name.get("text") == DRESS.label, "Alt editor de secțiune.")
    for key, value in DRESS.values.items():
        c.fill(sections.LABELS[key], value)
    colors = sections.choose_dress_colors()
    require(colors == [palette[0], palette[2]], "Culorile sugerate nu provin din modelul Bujor.")
    nodes = c.rotation.snapshot()
    c.inspect_controls(tuple("Elimină " + color for color in colors), nodes)
    model.capture("M143-colors")
    c.click("Aplică modificările")
    nodes = c.screen("Modificări nesalvate")
    require(model.draft(owner, base, 1) == initial, "Scriere înainte de salvare.")
    c.rotation.tap(c.inspect_controls(("Salvează schița",), nodes)["Salvează schița"])
    c.screen(SAVED)
    return colors


def verify(owner, base, initial, colors):
    saved = model.draft(owner, base, 2)
    draft = saved["draft"]
    require(saved["id"] == initial["id"] and saved["version"] == initial["version"] + 1
            and draft["settings"] == initial["draft"]["settings"]
            and not saved["publishedAt"] and not draft["publishedAt"], "Altă invitație, publicare sau model schimbat.")
    cover, row = draft["document"]["sections"]
    require(cover == initial["draft"]["document"]["sections"][0] and cover["id"] != row["id"]
            and row["type"] == DRESS.kind and row["title"] == DRESS.label and row["visible"] is True
            and all(row["content"].get(k) == v for k, v in dict(DRESS.values, colors=colors).items()),
            "Coperta, ținuta sau ordinea culorilor diferă.")
    current, previous = qa.api._request(owner, base + model.SITE + "/versions")["items"]
    for entry, version in ((current, draft), (previous, initial["draft"])):
        require(entry["isCurrentDraft"] == (entry is current) and not entry["isPublished"] and not entry["publishedAt"]
                and all(entry[k] == version[k] for k in ("id", "document", "settings", "contentHash")),
                "Istoricul schiței este diferit.")
    require(not qa.api._request(owner, base + "/invitation-recipients")["items"]
            and not qa.api._request(owner, base + "/campaigns")["items"]
            and qa.api._request(owner, base + "/rsvp-form") is None, "Distribuire sau formular neașteptat.")
    c.note("draft-verified", version=2, template="bujor", colors=colors, published=False)
    return saved


def check_strip(nodes, colors, label):
    description = "Culori recomandate · " + ", ".join(colors)
    strip, = [node for node in nodes if node.get("content-desc") == description]
    x, y, right, bottom = map(int, re.findall(r"-?\d+", strip.get("bounds")))
    require(0 <= x < right <= 500 and 0 <= y < bottom <= model.HEIGHT and bottom-y >= 40,
            "Paleta nu este complet vizibilă.")
    model.capture(label)
    with Image.open(c.target / (label + ".png")) as capture:
        image = capture.convert("RGB")
        # dressSwatches centers two 35px circles with 4px margins on each side.
        for color, offset in zip(colors, (-22, 22), strict=True):
            actual = image.getpixel(((x+right)//2 + offset, (y+bottom)//2))
            expected = ImageColor.getrgb(color)
            require(max(abs(a-b) for a, b in zip(actual, expected)) <= 3, "Culoarea redată diferă de paletă.")
    c.note("rendered", frame=label, swatches=len(colors))


def exercise(owner):
    c.sign_in()
    base, grants = w.prepare(owner, dated=True)
    require({"invitation.read", "invitation.write", "invitation.manage_recipients", "rsvp.read", "campaign.read"}
            <= grants, "Acces Studio incomplet.")
    initial, palette = seed(owner, base)
    c.step("M143 · trei culori din Bujor și eliminarea celei din mijloc")
    model.enter_studio()
    c.screen(SAVED)
    colors = add(owner, base, initial, palette)
    saved = verify(owner, base, initial, colors)
    c.step("M143 · recitirea și afișarea paletei după repornire")
    model.enter_studio()
    c.screen(SAVED)
    c.click(DRESS.label)
    nodes = w.wait_page(DRESS.label, "Numele secțiunii", DRESS.preview)
    check_strip(nodes, colors, "M143")
    c.back()
    nodes = c.screen(SAVED)
    preview, = [n for n in nodes if n.get("content-desc") == "Previzualizează"
                and n.get("class") == "android.widget.ImageButton" and n.get("clickable") == "true"]
    c.rotation.tap(preview)
    c.screen("Previzualizare")
    # Scroll to the footer below the final section so the swatches cannot
    # be clipped when only the first line of the section has entered view.
    c.controls("Verifică textul și ordinea secțiunilor. Imaginile externe și efectele pot diferi pe pagina publică.")
    nodes = c.rotation.snapshot()
    require(c.visible_control(nodes, DRESS.preview) is not None, "Textul ținutei lipsește din previzualizare.")
    check_strip(nodes, colors, "M143-restored")
    require(verify(owner, base, initial, colors) == saved, "Schița s-a schimbat după repornire.")
    c.back()
    c.screen(SAVED)
    c.back()
    c.controls("PLANUL TĂU")
    c.click("Schimbă evenimentul")
    w.wait_page("Evenimentele mele", c.TITLE)
    c.click("Deconectare")
    runner.login.welcome()
    runner.login.qa.no_saved_session()


if __name__ == "__main__":
    if len(sys.argv) != 2:
        sys.exit(__doc__)
    c.target = Path(sys.argv[1])
    c.target.mkdir(parents=True, exist_ok=False)
    signal.signal(signal.SIGTERM, lambda *_: sys.exit(143))
    try:
        runner.run(exercise, model.HEIGHT)
        print("PASS M143 · paleta Bujor, schiță privată, repornire și previzualizare.")
    except (Exception, SystemExit) as exc:
        frames = [f.lineno for f in traceback.extract_tb(exc.__traceback__)]
        c.note("failure", error=type(exc).__name__, lines=frames)
        print("FAIL M143", c.stage, type(exc).__name__, frames)
        sys.exit(1)
    finally:
        (c.target / "audit.json").write_text(json.dumps(c.diagnostics, ensure_ascii=False, indent=2))
