"""Private Bujor cover using a photo already verified in the same invitation."""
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
    c.TITLE = "Ana & Mihai"
    c.sign_in()
    base, first = gallery.fixture.prepare(owner)
    initial = gallery.gallery_seed(owner, base, first)
    sections = initial["draft"]["document"]["sections"]
    expected = sections[-1]["content"]["items"][0]["mediaId"]
    c.step("M127 · copertă Bujor și fotografii din aceeași schiță")
    model.enter_studio()
    c.screen(gallery.SAVED)
    c.click("Foto")
    c.screen("Fundal")
    nodes = c.rotation.snapshot()
    tiles = [n for n in nodes if n.get("content-desc", "").startswith("Fundal din schiță · fotografia ")]
    require(len(tiles) == 3 and all(n.get("clickable") == "true" for n in tiles), "Miniaturi indisponibile.")
    model.capture("M127")
    c.rotation.tap(next(n for n in tiles if n.get("content-desc", "").endswith("1 din 3")))
    c.step("M128 · rotire, resetare și reutilizare fără încărcare")
    c.screen("Încadrare")
    model.capture("M128")
    if sys.argv[2:] != ["save"]:
        c.click("Rotește 90°")
        c.click("Lizibilitate")
        c.screen("Lizibilitate")
        c.controls("Încarcă în schiță")
        c.click("Înapoi la încadrare")
        c.click("Resetează încadrarea")
    c.click("Lizibilitate")
    c.screen("Lizibilitate")
    c.step("M129 · contrast, text deschis și închis")
    c.click("Text deschis")
    c.controls("Text închis")
    c.controls("12 septembrie 2027")
    model.capture("M129")
    c.click("Text închis")
    c.controls("Text deschis")
    model.capture("M129-dark")
    c.click("Aplică în schiță")
    c.screen("Fundal")
    c.controls("Revino la fundalul anterior")
    model.capture("M127-applied")
    c.step("M127 · întoarcere fără rescrierea celorlalte câmpuri")
    c.back()
    c.screen("Copertă")
    c.back()
    c.screen(gallery.DIRTY)
    require(model.draft(owner, base, 2) == initial, "Fundal salvat prematur.")
    c.step("M127 · salvare și verificarea versiunii a treia")
    c.click("Salvează schița")
    c.screen(gallery.SAVED)
    saved = model.draft(owner, base, 3)
    current = saved["draft"]["document"]["sections"]
    hero = current[0]["content"]
    require(current[1:] == sections[1:] and hero["mediaId"] == expected and hero["names"] == c.TITLE
            and hero["sectionStyle"]["backgroundMode"] == "image" and hero["sectionStyle"]["textColor"] == "#281324"
            and hero["overlayColor"] == "#FFFFFF" and hero["overlayOpacity"] == 42
            and not saved["publishedAt"] and not saved["draft"]["publishedAt"], "Coperta diferă de selecție.")
    c.step("M127 · repornire")
    model.enter_studio()
    c.screen(gallery.SAVED)
    c.controls(c.TITLE)
    model.capture("M127-restored")
    require(model.draft(owner, base, 3) == saved, "Schița s-a schimbat după repornire.")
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
        gallery.runner.run(exercise, gallery.HEIGHT)
        print("PASS M127–129 · fundal, contrast și repornire", sys.argv[2:] or "inclusiv rotire și resetare")
    except (Exception, SystemExit) as exc:
        frames = [f.lineno for f in traceback.extract_tb(exc.__traceback__)]
        c.note("failure", error=type(exc).__name__, lines=frames)
        print("FAIL fundal", c.stage, type(exc).__name__, frames)
        sys.exit(1)
    finally:
        (c.target / "audit.json").write_text(json.dumps(c.diagnostics, ensure_ascii=False, indent=2))
