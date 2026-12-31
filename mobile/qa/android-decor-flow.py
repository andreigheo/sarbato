#!/usr/bin/env python3
"""Android G15 on a private conference. Creative writes happen only in the UI."""
from importlib.util import module_from_spec, spec_from_file_location
from pathlib import Path
from uuid import UUID
import json
import signal
import sys
import traceback

sys.dont_write_bytecode = True
spec = spec_from_file_location("private_runner", Path(__file__).with_name("android-budget-flow.py"))
runner = module_from_spec(spec)
spec.loader.exec_module(runner)
c, w, qa, require = runner.c, runner.w, runner.qa, runner.require

BOARD, IDEA, NOTE = "ScenaForum", "PanouScena", "LuminaCalda"
CONCEPT, DESCRIPTION = "Teracota", "TextileNaturale"
COLOR, HEX = "Argila", "#AB623E"
PANELS = "Panouri de inspirație"
# The original boards and the later idea/share sheets use different Android profiles.
HEIGHT = 1055 if sys.argv[2:] == ["boards"] else 1056


def open_decor():
    w.enter_more()
    c.click("Instrumente și coordonare")
    w.wait_page("Organizare", "Calculator")
    c.click("Inspirație și decor")
    w.wait_page(PANELS, "Studio de design")


def exercise(owner):
    c.sign_in()
    base, grants = w.prepare(owner)
    require({"invitation.read", "invitation.write"} <= grants, "Acces incomplet la decor.")

    def read(version):
        state = qa.api._request(owner, base + "/creative-state")
        require(base == "/workspaces/" + state["workspaceId"] and state["version"] == version,
                "Eveniment sau versiune creativă diferită.")
        c.note("creative-read", version=version, boards=len(state["boards"]), colors=len(state["palette"]))
        return state

    initial = read(0)
    require(initial["id"] is None and not initial["boards"] and not initial["palette"]
            and not initial["conceptTitle"] and not initial["conceptDescription"], "Decor preexistent.")
    w.assert_empty(owner, base)
    w.restore()
    c.step("M091 · panou de inspirație pentru conferință")
    open_decor()
    c.inspect_text("Panouri · 0/20")
    c.fill("Numele panoului", BOARD)
    c.click("Creează panou")
    w.wait_page(PANELS, "Paletă · 0/20")
    c.controls(BOARD)
    c.capture("M091", HEIGHT)
    first = read(1)
    board, = first["boards"]
    require(board["name"] == BOARD and not board["items"] and not first["palette"],
            "Panoul inițial nu corespunde.")
    UUID(first["id"])
    UUID(board["id"])

    c.step("M093 · conceptul de decor")
    c.click("Studio de design")
    w.wait_page("Studio de design", "Concept")
    c.fill("Concept", CONCEPT)
    c.fill("Descriere", DESCRIPTION)
    c.capture("M093", HEIGHT)
    c.click("Salvează conceptul")
    w.wait_page(PANELS, CONCEPT)
    concept = read(2)
    require(concept["id"] == first["id"] and concept["boards"] == first["boards"]
            and concept["conceptTitle"] == CONCEPT and concept["conceptDescription"] == DESCRIPTION
            and not concept["palette"], "Conceptul nu a fost salvat separat de panou.")

    c.step("paletă manuală și normalizare hexazecimală")
    c.click("Culoare nouă")
    w.wait_page("Adaugă culoare", "Cod hexazecimal")
    c.fill("Nume", COLOR)
    # Keep the native field's leading #. The runner accepts alphanumeric input only.
    field = c.controls("Cod hexazecimal", editor=True)
    require(field.get("text") == "#", "Prefixul culorii lipsește.")
    c.local.type_at(*c.intents.center(field), HEX[1:].lower())
    require(c.controls("Cod hexazecimal", editor=True).get("text") == HEX.lower(),
            "Valoare hexazecimală introdusă incorect.")
    c.click("Adaugă în paletă")
    w.wait_page(PANELS, "Paletă · 1/20", COLOR + " · " + HEX)
    c.capture("palette", HEIGHT)
    palette = read(3)
    swatch, = palette["palette"]
    UUID(swatch["id"])
    require(swatch["name"] == COLOR and swatch["hex"] == HEX and palette["boards"] == first["boards"],
            "Culoarea sau panoul diferă după salvarea paletei.")

    c.step("M217 · asocierea unei idei cu paleta reală")
    c.click(BOARD)
    w.wait_page(BOARD, "Adaugă idee")
    c.click("Adaugă idee")
    w.wait_page("Idee nouă", BOARD)
    c.fill("Titlu", IDEA)
    c.fill("Notițe pentru echipă", NOTE)
    c.click("Culoare · Fără culoare")
    c.click(COLOR)
    c.controls("Culoare · " + COLOR)
    c.capture("M217", HEIGHT)
    c.click("Salvează ideea")
    w.wait_page(PANELS, CONCEPT)
    c.inspect_text("Idei · 1")
    saved = read(4)
    updated, = saved["boards"]
    item, = updated["items"]
    UUID(item["id"])
    require(saved["id"] == first["id"] and updated["id"] == board["id"] and updated["name"] == BOARD
            and saved["palette"] == palette["palette"] and saved["conceptTitle"] == CONCEPT
            and saved["conceptDescription"] == DESCRIPTION and item["label"] == IDEA
            and item["note"] == NOTE and item["category"] == "Decor" and item["position"] == 0
            and item["kind"] == "color" and item["colorHex"] == HEX
            and item["sourceUrl"] is None and item["mediaId"] is None, "Legătura dintre idee și paletă diferă.")

    c.step("M092 · anularea eliminării unei idei")
    c.click(BOARD)
    w.wait_page(BOARD, IDEA)
    c.capture("M092", HEIGHT)
    c.step("M219 · accesul echipei fără distribuire externă")
    c.click("Partajare panou")
    preview = w.wait_page("Partajare panou", "Acces în echipă", "Acces extern")
    require(not any(NOTE in (node.get("text") or "") for node in preview),
            "Notița a apărut în previzualizarea accesului.")
    c.capture("M219", HEIGHT)
    c.click("Înapoi la panou")
    w.wait_page(BOARD, IDEA)
    require(read(4) == saved, "Verificarea accesului a alterat panoul.")
    c.step("M092 · anularea eliminării unei idei")
    c.click("Elimină ideea")
    c.screen("Elimini ideea?")
    c.dialog_button("Anulează")
    c.controls(IDEA)
    require(read(4) == saved, "Anularea a alterat panoul.")

    c.step("recitire independentă după repornire, fără invitații sau publicare")
    w.restore()
    open_decor()
    c.controls(CONCEPT)
    c.inspect_text(COLOR + " · " + HEX)
    c.capture("restored-palette", HEIGHT)
    c.click(BOARD)
    nodes = w.wait_page(BOARD, IDEA)
    require(any(" ".join(n.get("text", "").split()) == "Decor " + NOTE for n in nodes),
            "Categoria și notițele lipsesc după repornire.")
    c.capture("restored-board", HEIGHT)
    require(read(4) == saved, "Datele creative diferă după repornire.")
    w.assert_empty(owner, base)
    w.restore()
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
        runner.run(exercise, height=HEIGHT)
        print("PASS decor, concept, paletă, idee, anulare și recitire după repornire.")
    except (Exception, SystemExit) as exc:
        frames = [f.lineno for f in traceback.extract_tb(exc.__traceback__)]
        c.note("failure", error=type(exc).__name__, lines=frames)
        print("FAIL decor", c.stage, type(exc).__name__, frames)
        sys.exit(1)
    finally:
        (c.target / "audit.json").write_text(json.dumps(c.diagnostics, ensure_ascii=False, indent=2))
