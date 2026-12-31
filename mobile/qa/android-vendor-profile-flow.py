"""Private vendor organization, no publication and no external invitations."""
from importlib.util import module_from_spec, spec_from_file_location
from pathlib import Path
import json
import signal
import sys
import traceback
from uuid import UUID

spec = spec_from_file_location("private_runner", Path(__file__).with_name("android-budget-flow.py"))
runner = module_from_spec(spec)
spec.loader.exec_module(runner)
c, w, qa, require = runner.c, runner.w, runner.qa, runner.require
BASE = "/vendor-organizations"
NAME = "Atelier" + c.TITLE[-8:]


def exercise(owner):
    c.sign_in()
    w.prepare(owner)
    c.step("M027 · validare și creare organizație")
    c.click("Spațiile mele")
    c.click("Adaugă un profil profesional")
    w.wait_page("Profil profesional", "Email de contact")
    c.click("Creează profilul")
    c.screen("Profil profesional")
    require(not qa.api._request(owner, BASE)["items"], "Organizație creată fără nume.")
    c.fill("Nume legal", NAME + "SRL")
    c.fill("Nume public", NAME)
    c.controls("Creează profilul")
    c.capture("M027")
    c.step("M027 · schimbarea țării înainte de creare")
    def country():
        picker, = [n for n in c.local.snapshot() if n.get("package") == c.local.PKG
                   and n.get("class") == "android.widget.Spinner"]
        value, = [n.get("text") for n in picker.iter("node") if n.get("text")]
        return picker, value
    picker, initial = country()
    require(initial == "România", "Țara inițială nu este România.")
    c.rotation.tap(picker)
    for _ in range(8):
        choices = [n for n in c.local.snapshot() if n.get("package") == c.local.PKG
                   and n.get("class") == "android.widget.ListView"]
        if len(choices) == 1:
            break
        c.sleep(.25)
    require(len(choices) == 1, "Lista de țări nu s-a deschis.")
    rows = [n for n in choices[0].iter("node") if n.get("text") and n.get("enabled") == "true"]
    require(len(rows) >= 3 and any(n.get("text") == initial for n in rows), "Selecția curentă lipsește.")
    alternative = next(n for n in rows[1:] if n.get("text") != initial)
    selected = alternative.get("text")
    c.rotation.tap(alternative)
    c.screen("Profil profesional")
    require(country()[1] == selected and not qa.api._request(owner, BASE)["items"],
            "Selecția nu s-a păstrat sau a creat organizația prematur.")
    c.capture("M027-country")
    c.click("Creează profilul")
    w.wait_page("Profil public", "Completează profilul")
    c.capture("private-profile")
    org, = qa.api._request(owner, BASE)["items"]
    require(org["country"] == selected and org["legalName"] == NAME + "SRL"
            and org["displayName"] == NAME and org["role"] == "vendor_owner"
            and org["status"] == "ACTIVE", "Organizație sau rol incorect.")
    path = BASE + "/" + str(UUID(org["id"]))
    require(not qa.api._request(owner, path + "/profile"), "Profil public creat implicit.")
    c.step("M027 · recitire organizație după repornire")
    runner.login.stop_localqa()
    c.launch()
    runner.rotation.tap(runner.login.welcome())
    c.screen("Unde vrei să intri?")
    c.click("Cont de furnizor")
    w.wait_page("Organizațiile mele", NAME)
    c.click(NAME)
    c.controls("Azi")
    c.capture("restored-office")
    again, = qa.api._request(owner, BASE)["items"]
    require(again["id"] == org["id"] and again["country"] == selected, "Organizație diferită.")
    c.back()
    c.click("Înapoi la spațiile mele")
    c.screen("Unde vrei să intri?")
    c.click("Deconectare")
    runner.login.welcome()
    runner.login.qa.no_saved_session()


if __name__ == "__main__":
    c.target = Path(sys.argv[1])
    c.target.mkdir(parents=True, exist_ok=False)
    signal.signal(signal.SIGTERM, lambda *_: sys.exit(143))
    try:
        runner.run(exercise)
        print("PASS organizație unică, profil nepublicat și recitire.")
    except (Exception, SystemExit) as exc:
        frames = [f.lineno for f in traceback.extract_tb(exc.__traceback__)]
        c.note("failure", error=type(exc).__name__, lines=frames)
        print("FAIL profil furnizor", c.stage, type(exc).__name__, frames)
        sys.exit(1)
    finally:
        (c.target / "audit.json").write_text(json.dumps(c.diagnostics, ensure_ascii=False, indent=2))
