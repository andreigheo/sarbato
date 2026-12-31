"""Bujor section options with undoable edits and guarded deletion."""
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
    model.HEIGHT = 1056
    c.TITLE = "Ana & Mihai"
    c.sign_in()
    base, first = gallery.fixture.prepare(owner)
    model.enter_studio()
    c.screen(gallery.SAVED)
    c.step("M135 · duplicare, ascundere, mutare și ștergere")
    c.click("Secțiuni")
    c.screen("Secțiuni")

    def options(index):
        nodes = c.rotation.snapshot()
        option, = [node for node in nodes if node.get("content-desc") == f"Opțiuni pentru Program · {index}"]
        c.rotation.tap(option)
        c.controls("Editează")
        return c.rotation.snapshot()

    options(2)
    model.capture("M135")
    c.click("Duplică")
    c.controls("3   Program")
    options(3)
    c.click("Ascunde")
    options(3)
    c.click("Arată")
    options(3)
    c.click("Mută mai jos")
    c.controls("4   Program")
    options(4)
    c.click("Șterge")
    c.screen("Elimini secțiunea?")
    model.capture("M135-confirm")
    c.dialog_button("Anulează")
    c.controls("4   Program")
    options(4)
    c.click("Șterge")
    c.dialog_button("Elimină")
    c.controls("3   Confirmare")
    require(not any(n.get("text") == "4   Program" for n in c.rotation.snapshot()), "Dublura a rămas în listă.")
    c.back()
    require(model.draft(owner, base, 1) == first, "Meniul a scris direct în schiță.")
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
        gallery.runner.run(exercise, 1056)
        print("PASS M135 · operații pe secțiuni")
    except (Exception, SystemExit) as exc:
        frames = [f.lineno for f in traceback.extract_tb(exc.__traceback__)]
        c.note("failure", error=type(exc).__name__, lines=frames)
        print("FAIL secțiuni", c.stage, type(exc).__name__, frames)
        sys.exit(1)
    finally:
        (c.target / "audit.json").write_text(json.dumps(c.diagnostics, ensure_ascii=False, indent=2))
