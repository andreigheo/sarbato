#!/usr/bin/env python3
"""M157, 500×1056. All event and draft writes are made by the native UI."""
from importlib.util import module_from_spec, spec_from_file_location
from pathlib import Path
from time import sleep
from uuid import UUID
import json
import signal
import sys
import traceback

sys.dont_write_bytecode = True
spec = spec_from_file_location("offline_model", Path(__file__).with_name("android-model-flow.py"))
model = module_from_spec(spec)
spec.loader.exec_module(model)
runner, c, w, qa, require = model.runner, model.c, model.w, model.qa, model.require
LOCAL = "AtelierLocal"
SAVED = "Schiță salvată"
DIRTY = "Modificări nesalvate"


def create_event(owner):
    c.step("conferință privată creată în Android")
    c.sign_in()
    require(not qa.api._request(owner, "/workspaces"), "Contul conține deja un eveniment.")
    c.click("Creează un eveniment")
    c.screen("Ce organizezi?")
    c.click("Conferință")
    require(c.controls("Conferință").get("checked") == "true", "Tip de eveniment greșit.")
    c.click("Continuă")
    c.screen("Numele și data")
    c.fill("Organizator", "AsociatiaTest")
    c.fill("Titlul evenimentului", c.TITLE)
    flexible = c.controls("Încă nu știm data")
    if flexible.get("checked") != "true":
        c.rotation.tap(flexible)
    c.click("Continuă")
    c.screen("Locul și participanții")
    c.fill("Oraș", "Brasov")
    c.click("Continuă")
    c.screen("Bugetul și stilul")
    c.click("Continuă")
    c.screen("Ce ați rezolvat?")
    c.click("Verifică detaliile")
    c.screen("Detaliile evenimentului")
    c.click("Finalizează configurarea")
    c.controls("PLANUL TĂU")
    event, = qa.api._request(owner, "/workspaces")
    require(event["title"] == c.TITLE and event["role"] == "couple_owner"
            and event["status"] == "active" and event["eventType"] == "conference",
            "Evenimentul privat nu corespunde.")
    return "/workspaces/" + str(UUID(event["id"]))


def read(owner, base, number):
    site = model.draft(owner, base, number)
    draft = site["draft"]
    require(site["publishedAt"] is None and draft["publishedAt"] is None
            and draft["settings"]["template"] == "plan", "Model sau publicare neașteptată.")
    versions = qa.api._request(owner, base + model.SITE + "/versions")["items"]
    for row in versions:
        cover, = row["document"]["sections"]
        require(row["publishedAt"] is None and not row["isPublished"] and row["settings"] == draft["settings"]
                and row["isCurrentDraft"] is (row["versionNumber"] == number)
                and cover["type"] == "hero" and cover["content"]["names"] == c.TITLE
                and cover["content"].get("subtitle", "") == (LOCAL if row["versionNumber"] == 2 else ""),
                "Versiune de copertă greșită.")
    require(all(versions[0][key] == draft[key] for key in ("id", "document", "settings", "contentHash"))
            and not qa.api._request(owner, base + "/campaigns")["items"]
            and not qa.api._request(owner, base + "/invitation-recipients")["items"],
            "Istoric sau distribuire neașteptată.")
    c.note("verified", version=number, published=False)
    return site


def offline_save(owner, base, initial):
    port = runner.rotation.DEVICE_PORT
    relay = f"tcp:{runner.rotation.API[1]}"

    def dedicated():
        routes = c.local.adb("reverse", "--list").strip().splitlines()
        return len(routes) == 1 and routes[0].split()[-2:] == [port.encode(), relay.encode()] and relay != port

    require(dedicated(), "Releul privat al probei nu a fost identificat.")
    try:
        c.local.adb("reverse", "--remove", port)
        runner.rotation.port_free()
        # Let any pooled HTTP connection close before the explicit save.
        sleep(7)
        c.click("Salvează schița")
        c.controls("Fără conexiune")
        c.controls("Salvat pe telefon")
        visible = {node.get("text") for node in c.rotation.snapshot()
                   if node.get("package") == c.local.PKG and node.get("class") == "android.widget.TextView"}
        require({"Fără conexiune", "Salvat pe telefon"} <= visible, "Copia locală nu este confirmată.")
        model.capture("M157")
        runner.rotation.port_free()
        require(read(owner, base, 1) == initial, "Serverul a primit modificări în timpul întreruperii.")
    finally:
        if not dedicated():
            c.local.adb("reverse", "--no-rebind", port, relay)
        require(dedicated(), "Releul privat nu a fost restabilit.")
        c.note("relay-restored")


def exercise(owner):
    base = create_event(owner)
    w.assert_empty(owner, base)
    c.step("salvare inițială a modelului ilustrat")
    model.enter_studio()
    model.catalog("Orașul de mâine", "orasul")
    c.click("Folosește acest model")
    c.screen(DIRTY)
    c.click("Salvează schița")
    c.screen(SAVED)
    initial = read(owner, base, 1)

    c.step("M157 · editare locală și încercare de salvare fără conexiune")
    c.click("Copertă")
    c.controls("Numele secțiunii", editor=True)
    c.fill("Subtitlu", LOCAL)
    c.click("Aplică modificările")
    c.screen(DIRTY)
    c.controls(LOCAL)
    require(read(owner, base, 1) == initial, "Editarea locală a produs o versiune pe server.")
    offline_save(owner, base, initial)

    c.step("M157 · repornire după reconectare, fără salvare automată")
    model.enter_studio()
    c.screen("Schiță nesalvată")
    c.controls("Continuă editarea")
    model.capture("M157-recovery")
    require(read(owner, base, 1) == initial, "Reconectarea a suprascris versiunea de pe server.")
    c.click("Continuă editarea")
    c.screen(DIRTY)
    c.controls(LOCAL)
    model.capture("M157-local")
    require(read(owner, base, 1) == initial, "Reluarea editării a trimis automat modificări.")

    c.step("salvare explicită, istoric și recitire la rece")
    c.click("Salvează schița")
    c.screen(SAVED)
    saved = read(owner, base, 2)
    require(saved["id"] == initial["id"] and saved["version"] == initial["version"] + 1
            and saved["draft"]["id"] != initial["draft"]["id"]
            and saved["draft"]["settings"] == initial["draft"]["settings"],
            "Modelul sau identitatea invitației s-a schimbat.")
    latest, older = qa.api._request(owner, base + model.SITE + "/versions")["items"]
    require(all(older[key] == initial["draft"][key] for key in ("id", "contentHash", "document", "settings"))
            and latest["contentHash"] != older["contentHash"], "Versiunea inițială s-a pierdut.")
    model.enter_studio()
    c.screen(SAVED)
    c.controls(LOCAL)
    model.capture("M157-saved")
    require(read(owner, base, 2) == saved, "A apărut o salvare suplimentară la relansare.")
    c.back()
    c.controls("PLANUL TĂU")
    c.click("Schimbă evenimentul")
    w.wait_page("Evenimentele mele", c.TITLE)
    c.click("Deconectare")
    runner.login.welcome()
    runner.login.qa.no_saved_session()


if __name__ == "__main__":
    if len(sys.argv) != 2:
        sys.exit("Utilizare android-studio-offline-flow.py DIRECTOR_NOU")
    c.target = Path(sys.argv[1])
    c.target.mkdir(parents=True, exist_ok=False)
    signal.signal(signal.SIGTERM, lambda *_: sys.exit(143))
    try:
        require(model.HEIGHT == 1056, "Profilul Studio trebuie să fie 500×1056.")
        runner.run(exercise, model.HEIGHT)
        print("PASS M157 · copie locală, repornire, salvare explicită și istoric.")
    except (Exception, SystemExit) as exc:
        frames = [f.lineno for f in traceback.extract_tb(exc.__traceback__)]
        c.note("failure", error=type(exc).__name__, lines=frames)
        print("FAIL M157", c.stage, type(exc).__name__, frames)
        sys.exit(1)
    finally:
        (c.target / "audit.json").write_text(json.dumps(c.diagnostics, ensure_ascii=False, indent=2))
