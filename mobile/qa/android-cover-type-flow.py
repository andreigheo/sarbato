"""Bujor type controls at reference size, without saving changes."""
import importlib.util
import json
from pathlib import Path
import signal
import sys
import traceback

sys.dont_write_bytecode = True
spec = importlib.util.spec_from_file_location("gallery", Path(__file__).with_name("android-countdown-gallery-flow.py"))
gallery = importlib.util.module_from_spec(spec)
spec.loader.exec_module(gallery)
c, model, require = gallery.c, gallery.model, gallery.require


def exercise(owner):
    model.HEIGHT = 1057
    c.TITLE = "Ana & Mihai"
    c.sign_in()
    base, first = gallery.fixture.prepare(owner)
    model.enter_studio()
    c.screen(gallery.SAVED)
    c.step("M121 · Fraunces pe Bujor")
    c.click("Stil")
    c.screen("Stil")
    c.click("Fontul titlurilor")
    nodes = c.screen("Font")
    model.capture("M121")
    c.inspect_controls(("Fraunces · ales", "Inter"), nodes)
    c.back()
    c.screen("Stil")
    c.step("M122 · aliniere pe copertă și renunțare")
    c.click(c.TITLE)
    c.screen("Format")
    model.capture("M122")
    c.click("Dreapta")
    c.controls("Stânga")
    model.capture("M122-right")
    c.back()
    c.screen("Stil")
    c.step("M123 · culoare și contrast")
    c.click("Culoarea textului și fundalul")
    c.screen("Culoarea textului")
    model.capture("M123")
    c.click("Ajustează contrastul")
    c.click("Restabilește culorile inițiale")
    c.back()
    c.screen("Stil")
    c.click("Renunță")
    c.screen(gallery.SAVED)
    require(model.draft(owner, base, 1) == first, "Renunțarea a modificat invitația.")
    c.back()
    c.controls("PLANUL TĂU")
    c.click("Schimbă evenimentul")
    c.screen("Evenimentele mele")
    c.click("Deconectare")
    gallery.runner.login.welcome()
    gallery.runner.login.qa.no_saved_session()


if __name__ == "__main__":
    c.target = Path(sys.argv[1])
    c.target.mkdir(parents=True, exist_ok=False)
    signal.signal(signal.SIGTERM, lambda *_: sys.exit(143))
    try:
        gallery.runner.run(exercise, 1057)
        print("PASS M121–123 · Bujor, font, aliniere, contrast și renunțare")
    except (Exception, SystemExit) as exc:
        frames = [f.lineno for f in traceback.extract_tb(exc.__traceback__)]
        c.note("failure", error=type(exc).__name__, lines=frames)
        print("FAIL tipografie", c.stage, type(exc).__name__, frames)
        sys.exit(1)
    finally:
        (c.target / "audit.json").write_text(json.dumps(c.diagnostics, ensure_ascii=False, indent=2))
