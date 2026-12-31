#!/usr/bin/env python3
"""M141. Exercise invitation map editing on a private Bujor draft, without opening Maps."""
from importlib.util import module_from_spec, spec_from_file_location
from pathlib import Path
from time import sleep
import json
import re
import signal
import sys
import traceback

sys.dont_write_bytecode = True


def load(name):
    spec = spec_from_file_location(name, Path(__file__).with_name(name + ".py"))
    module = module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


fixture = load("android-preflight-flow")
moments = load("android-moments-editor-flow")
model = fixture.model
runner, c, w, qa, require = model.runner, model.c, model.w, model.qa, model.require
HEIGHT = 1056
moments.c, moments.HEIGHT = c, HEIGHT
SECTION, MAP = "Locații", "Hartă"
TITLE, NAME, ADDRESS = "Ceremonia", "GradinaTest", "AleeaFlorilor12"
OPEN = "Hartă · " + NAME
LAT, LON = "Latitudine", "Longitudine"
PIN, ROUTE = "Mută pinul", "Arată traseul"
POINT = ADDRESS + "\nPin · 45.61 / 25.58"
DESTINATION = "https://www.google.com/maps/dir/?api=1&destination=45.61%2C25.58"
SAVED, DIRTY = "Schiță salvată", "Modificări nesalvate"


def field(label, value):
    editor = c.controls(label, editor=True)
    require(editor.get("text", "") == value, "Valoare neașteptată pentru " + label)
    return editor


def hide_keyboard():
    if b"mInputShown=true" in c.local.shell("dumpsys", "input_method"):
        c.back()
        sleep(.3)


def coordinate(label, value, previous=""):
    require(label in (LAT, LON) and re.fullmatch(r"-?\d{1,3}([.,]\d{1,6})?", value),
            "Coordonată de test neacceptată.")
    c.rotation.tap(field(label, previous))
    sleep(.25)
    if previous:
        c.local.shell("input", "keyevent", "KEYCODE_MOVE_END", *(["KEYCODE_DEL"] * len(previous)))
    c.local.shell("input", "text", value)
    sleep(.3)
    hide_keyboard()
    field(label, value)


def reject(label, value, frame):
    c.click("Aplică pinul")
    hide_keyboard()
    require(field(label, value).get("focused") == "true", "Validarea nu a indicat câmpul greșit.")
    c.inspect_controls(("Aplică pinul", "Renunță la mutare"))
    moments.capture(frame)


def pin_form():
    c.click(PIN)
    sleep(.3)
    hide_keyboard()
    c.inspect_controls((LAT, LON, "Aplică pinul", "Renunță la mutare"))


def route(checked):
    node = c.controls(ROUTE)
    require(node.get("checkable") == "true" and node.get("checked") == str(checked).lower(),
            "Comutatorul de traseu este incorect.")


def open_location(frame):
    c.click(OPEN)
    w.wait_page(MAP, NAME)
    c.controls(POINT)
    moments.capture(frame)
    field("Nume", NAME)
    field("Adresă", ADDRESS)
    route(True)
    c.inspect_controls(("Folosește adresa în locul pinului", "Linkul deschide indicațiile de orientare în Google Maps."))


def section_values():
    w.wait_page(SECTION, "Numele secțiunii")
    field("Titlu", TITLE)
    field("Nume", NAME)
    field("Adresă", ADDRESS)
    field("Adresă HTTPS", DESTINATION)
    c.controls(OPEN)


def create():
    if sys.argv[2:] == ["save"]:
        c.step("M141 · validare separată deja executată, salvare pin și traseu")
        moments.add_section(SECTION)
        c.fill("Titlu", TITLE)
        c.click("Adaugă locație")
        w.wait_page(MAP, "Nume", "Adresă")
        c.fill("Nume", NAME)
        c.fill("Adresă", ADDRESS)
        c.click(PIN)
        hide_keyboard()
        coordinate(LAT, "45,610")
        coordinate(LON, "25.580")
        c.click("Aplică pinul")
        c.click(ROUTE)
        route(True)
        c.step("M141 · anularea unei mutări nu înlocuiește pinul")
        c.click(PIN)
        hide_keyboard()
        coordinate(LON, "26.5", "25.58")
        c.click("Renunță la mutare")
        c.click("Gata")
        field("Adresă HTTPS", DESTINATION)
    else:
        c.step("M141 · abandonarea unei locații noi")
        moments.add_section(SECTION)
        c.fill("Titlu", TITLE)
        c.click("Adaugă locație")
        w.wait_page(MAP, "Nume", "Adresă")
        c.fill("Nume", "Abandon")
        c.back()
        w.wait_page(SECTION, "Numele secțiunii")
        field("Titlu", TITLE)
        c.click("Adaugă locație")
        w.wait_page(MAP, "Nume", "Adresă")
        c.fill("Nume", NAME)
        c.click("Gata")
        hide_keyboard()
        require(field("Adresă", "").get("focused") == "true", "Lipsa destinației a fost acceptată.")
        c.fill("Adresă", ADDRESS)
        c.step("M141 · latitudine și longitudine în afara domeniilor")
        pin_form()
        coordinate(LAT, "90.01")
        coordinate(LON, "-180.1")
        reject(LAT, "90.01", "M141-latitude")
        coordinate(LAT, "45,610", "90.01")
        reject(LON, "-180.1", "M141-longitude")
        coordinate(LON, "25.580", "-180.1")
        c.click("Gata")
        c.screen("Aplică pinul sau renunță la mutare.")
        c.dialog_button("Am înțeles")
        c.click("Aplică pinul")
        c.controls("Linkul deschide coordonatele în Google Maps.")
        route(False)
        c.click(ROUTE)
        route(True)
        c.step("M141 · abandonarea altei mutări păstrează pinul aplicat")
        pin_form()
        field(LAT, "45.61")
        coordinate(LON, "26.5", "25.58")
        c.click("Renunță la mutare")
        route(True)
        c.click("Gata")
        section_values()
    c.click("Verifică destinația 1 pe hartă")
    prompt = c.screen("Verifici destinația?")
    require(any("www.google.com" in n.get("text", "") for n in prompt),
            "Dialogul nu identifică destinația externă.")
    moments.capture("M141-confirm-link")
    c.dialog_button("Anulează")
    field("Adresă HTTPS", DESTINATION)
    open_location("M141")
    c.click("Elimină locația")
    c.screen("Elimini locația?")
    c.dialog_button("Anulează")
    c.click("Folosește adresa în locul pinului")
    c.click("Gata")
    c.screen("Înlocuiești linkul hărții?")
    c.dialog_button("Anulează")
    route(True)
    c.back()
    section_values()
    c.click("Aplică modificările")
    c.screen(DIRTY)


def exercise(owner):
    c.TITLE = "Ana & Mihai"
    c.sign_in()
    base, initial = fixture.prepare(owner)
    workspace = qa.api._request(owner, base + "/bootstrap")["workspace"]
    events = qa.api._request(owner, base + "/rsvp-dashboard")["events"]

    def verify():
        site = model.draft(owner, base, 2)
        draft = site["draft"]
        require(site["id"] == initial["id"] and site["version"] == initial["version"] + 1
                and draft["settings"] == initial["draft"]["settings"]
                and site["publishedAt"] is None and draft["publishedAt"] is None, "Stil sau stare neașteptată.")
        rows = draft["document"]["sections"]
        require(rows[:-1] == initial["draft"]["document"]["sections"]
                and len({row["id"] for row in rows}) == len(rows), "S-au modificat alte secțiuni.")
        section = rows[-1]
        require(section["type"] == "locations" and section["title"] == SECTION and section["visible"] is True
                and section["content"]["title"] == TITLE and section["content"]["items"] == [
                    dict(name=NAME, address=ADDRESS, url=DESTINATION)], "Adresă, pin sau link greșit.")
        history = qa.api._request(owner, base + model.SITE + "/versions")["items"]
        for version, stored in zip(history, (draft, initial["draft"]), strict=True):
            require(not version["isPublished"] and version["publishedAt"] is None
                    and all(version[key] == stored[key] for key in ("id", "document", "settings", "contentHash")),
                    "Versiune schimbată în istoric.")
        current = qa.api._request(owner, base + "/bootstrap")["workspace"]
        require(all(workspace.get(key) == current.get(key) for key in ("id", "title", "location", "eventDate", "timezone"))
                and qa.api._request(owner, base + "/rsvp-dashboard")["events"] == events,
                "Adresa din invitație a schimbat evenimentul.")
        require(not qa.api._request(owner, base + "/campaigns")["items"]
                and not qa.api._request(owner, base + "/invitation-recipients")["items"]
                and qa.api._request(owner, base + "/rsvp-form") is None, "Distribuire neașteptată.")
        c.note("location-readback", version=2, locations=1, route=True, published=False)
        return site

    model.enter_studio()
    c.screen(SAVED)
    create()
    require(model.draft(owner, base, 1) == initial, "Scriere înainte de salvare.")
    c.step("M141 · salvare și recitire în schița privată")
    c.click("Salvează schița")
    c.screen(SAVED)
    saved = verify()
    model.enter_studio()
    c.screen(SAVED)
    c.click(SECTION)
    section_values()
    open_location("M141-restored")
    pin_form()
    field(LAT, "45.61")
    field(LON, "25.58")
    c.click("Renunță la mutare")
    c.back()
    w.wait_page(SECTION, "Numele secțiunii")
    c.back()
    c.screen(SAVED)
    c.click("Previzualizează")
    c.screen("Previzualizare")
    c.inspect_controls((NAME, ADDRESS))
    moments.capture("M141-preview")
    require(verify() == saved, "Previzualizarea sau repornirea a rescris datele.")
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
    c.target = Path(sys.argv[1])
    c.target.mkdir(parents=True, exist_ok=False)
    signal.signal(signal.SIGTERM, lambda *_: sys.exit(143))
    try:
        runner.run(exercise, HEIGHT)
        print("PASS M141 · adresă, pin, anulări și persistență privată.", "save" if sys.argv[2:] else "complet")
    except (Exception, SystemExit) as exc:
        frames = [f.lineno for f in traceback.extract_tb(exc.__traceback__)]
        c.note("failure", error=type(exc).__name__, lines=frames)
        print("FAIL M141", c.stage, type(exc).__name__, frames)
        sys.exit(1)
    finally:
        (c.target / "audit.json").write_text(json.dumps(c.diagnostics, ensure_ascii=False, indent=2))
