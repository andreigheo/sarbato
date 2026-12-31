#!/usr/bin/env python3
"""M246. localQa only, synthetic DocumentsProvider. Usage: android-photo-denied.py OUTPUT."""
from importlib.util import module_from_spec, spec_from_file_location
import json
from pathlib import Path
import re
import signal
import sys
from time import monotonic, sleep
import traceback

sys.dont_write_bytecode = True
spec = spec_from_file_location("photo_fixture", Path(__file__).with_name("android-preflight-flow.py"))
fixture = module_from_spec(spec)
spec.loader.exec_module(fixture)
model, runner, c, w, qa, require = fixture.model, fixture.runner, fixture.c, fixture.w, fixture.qa, fixture.require
HEIGHT = 1056
AUTHORITY = "ro.sarbato.mobile.localqa.photo-denied"
ROOT, PHOTO = "Sarbato QA", "M246-refuz.png"
DOCS = {"com.android.documentsui", "com.google.android.documentsui"}
ALTERNATE = DOCS | {"com.android.providers.media.module", "com.google.android.providers.media.module",
                    "com.android.intentresolver", "com.google.android.intentresolver"}
LOCAL = "TextPastrat"
SAVED, DIRTY = "Schiță salvată", "Modificări nesalvate"
PICK, BACKGROUND = "Alege din telefon", "Fundal"
RETURN = "Înapoi la schiță"
DENIED, HEADING = "Alege fotografii", "Acces la fotografii oprit"
RETRY, SETTINGS = "Alege un fișier", "Deschide setările"


def focus():
    data = c.local.shell("dumpsys window | sed -n '/mCurrentFocus=Window{/p'")
    match = re.search(rb"\bu\d+ ([\w.]+)/([\w.$]+)", data)
    return (match[1].decode(), match[2].decode()) if match else ("", "")


def choose_denied():
    # Match the QA root before inspecting its only document. Never pick an
    # arbitrary filename in Recents, open another root or capture the picker.
    c.click(PICK)
    deadline = monotonic() + 30
    drawer = opened = False
    while monotonic() < deadline:
        package, _ = focus()
        if package not in DOCS:
            sleep(.25)
            continue
        nodes = [node for node in c.local.snapshot() if node.get("package") == package
                 and node.get("enabled") == "true"]
        if not drawer:
            toggle = next((n for n in nodes if n.get("content-desc", "").casefold() in
                           {"show roots", "afișează rădăcinile", "show navigation drawer",
                            "afișează panoul de navigare", "show navigation menu", "afișează meniul de navigare"}
                           or n.get("class") == "android.widget.ImageButton"
                           and n.get("bounds", "").startswith("[0,")), None)
            if toggle is not None:
                c.rotation.tap(toggle)
                drawer = True
                c.note("picker-roots")
        elif not opened:
            roots = [n for n in nodes if n.get("text") == ROOT and n.get("resource-id") == "android:id/title"]
            if len(roots) == 1:
                c.rotation.tap(roots[0])
                opened = True
                c.note("qa-root")
        elif any(n.get("text") == ROOT or n.get("content-desc") == ROOT for n in nodes) and not any(
                n.get("text") == ROOT and n.get("resource-id") == "android:id/title" for n in nodes):
            files = [n for n in nodes if n.get("text") in (PHOTO, Path(PHOTO).stem)]
            if not files:
                files = [n for n in nodes if PHOTO in n.get("content-desc", "").split(", ")]
            if len(files) == 1:
                require(focus()[0] == package, "Selector schimbat.")
                c.rotation.tap(files[0])
                c.note("qa-document-selected")
                return
            switch = next((n for n in nodes if n.get("resource-id", "").endswith(":id/sub_menu_list")
                           or n.get("content-desc", "").casefold() in
                           {"list view", "switch to list view", "afișare listă", "vizualizare listă"}), None)
            if switch is not None:
                c.rotation.tap(switch)
        sleep(.45)
    raise c.rotation.Failure("Documentul QA nu a fost identificat unic.")


def cancel_alternate():
    # Read only foreground package/activity, never photo thumbnails, picker text or URIs.
    c.click(RETRY)
    deadline = monotonic() + 20
    presses = 0
    while monotonic() < deadline:
        package, activity = focus()
        if package == c.local.PKG and presses:
            c.note("alternative-cancelled")
            return
        if package in ALTERNATE or (package == "android" and activity.endswith(("ResolverActivity", "ChooserActivity"))):
            require(presses < 4, "Selectorul nu s-a închis.")
            c.back()
            presses += 1
            sleep(.8)
        else:
            sleep(.3)
    raise c.rotation.Failure("Anulare neconfirmată.")


def after_cancel():
    deadline = monotonic() + 24
    while monotonic() < deadline:
        texts = {node.get("text") for node in c.local.snapshot() if node.get("package") == c.local.PKG}
        if "Se verifică…" in texts:
            sleep(.4)
            continue
        if BACKGROUND in texts:
            c.note("after-cancel", page=BACKGROUND)
            print("M246 · anularea a revenit la Fundal.")
            return
        if HEADING in texts and DENIED in texts:
            c.note("after-cancel", page=DENIED)
            print("M246 · anularea a păstrat refuzul, revenire prin Înapoi la schiță.")
            c.click(RETURN)
            return
        sleep(.4)
    raise c.rotation.Failure("Stare necunoscută după anulare.")


def denied(capture=False):
    nodes = w.wait_page(DENIED, HEADING)
    require(any("Schița este păstrată." in n.get("text", "") for n in nodes), "Lipsește mesajul de recuperare.")
    if capture:
        package, activity = focus()
        require(package == c.local.PKG and activity.endswith("EntryActivity"), "Altă activitate în prim-plan.")
        model.capture("M246")
    controls = c.inspect_controls((SETTINGS, RETRY, RETURN), nodes)
    require(all(node.get("clickable") == node.get("enabled") == "true" for node in controls.values()),
            "Acțiuni de recuperare indisponibile.")


def exercise(owner):
    require(AUTHORITY == c.local.PKG + ".photo-denied" and AUTHORITY.encode() in
            c.local.shell("dumpsys package " + c.local.PKG + " | grep -F '" + AUTHORITY + "'"),
            "Furnizorul QA lipsește din acest APK.")
    c.sign_in()
    base, initial = fixture.prepare(owner)

    def verify():
        require(model.draft(owner, base, 1) == initial and not initial["publishedAt"]
                and not initial["draft"]["publishedAt"]
                and not qa.api._request(owner, base + "/invitation-recipients")["items"]
                and not qa.api._request(owner, base + "/campaigns")["items"],
                "Schiță sau distribuire schimbată.")

    c.step("M246 · modificare locală în Bujor")
    model.enter_studio()
    c.screen(SAVED)
    c.click("Copertă")
    c.controls("Numele secțiunii", editor=True)
    c.fill("Subtitlu", LOCAL)
    c.click("Aplică modificările")
    c.screen(DIRTY)
    c.controls(LOCAL)
    verify()
    c.click("Foto")
    c.screen(BACKGROUND)
    c.step("M246 · acces refuzat, fără acces general la galerie")
    choose_denied()
    denied(capture=True)
    verify()
    c.step("M246 · revenire explicită la schiță")
    c.click(RETURN)
    c.screen(BACKGROUND)
    c.controls(PICK)
    c.step("M246 · refuz repetat și anularea selectorului alternativ")
    choose_denied()
    denied()
    cancel_alternate()
    after_cancel()
    c.screen(BACKGROUND)
    c.controls(PICK)
    c.back()
    c.screen("Copertă")
    require(c.controls("Subtitlu", editor=True).get("text") == LOCAL, "Subtitlul local a fost pierdut.")
    c.back()
    c.screen(DIRTY)
    c.controls(LOCAL)
    verify()
    c.step("M246 · recuperare după repornire și abandonarea exclusiv a editării locale")
    model.enter_studio()
    c.screen("Schiță nesalvată")
    c.click("Continuă editarea")
    c.screen(DIRTY)
    c.controls(LOCAL)
    verify()
    c.back()
    c.screen("Închizi invitația?")
    c.click("Renunță la modificări")
    c.dialog_button("Șterge")
    c.controls("PLANUL TĂU")
    model.enter_studio()
    c.screen(SAVED)
    verify()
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
    c.target.mkdir(mode=0o700, parents=True, exist_ok=False)
    signal.signal(signal.SIGTERM, lambda *_: sys.exit(143))
    try:
        runner.run(exercise, HEIGHT)
        print("PASS M246, document QA refuzat, schiță privată păstrată.")
    except (Exception, SystemExit) as exc:
        frames = [f.lineno for f in traceback.extract_tb(exc.__traceback__)]
        c.note("failure", error=type(exc).__name__, lines=frames)
        print("FAIL M246", c.stage, type(exc).__name__, frames)
        sys.exit(1)
    finally:
        (c.target / "audit.json").write_text(json.dumps(c.diagnostics, ensure_ascii=False, indent=2))
