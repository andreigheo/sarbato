#!/usr/bin/env python3
"""Native Studio on reference localQa profiles. The launcher owns display changes."""
from importlib.util import module_from_spec, spec_from_file_location
from pathlib import Path
from time import monotonic, sleep
from urllib.request import Request
from uuid import UUID, uuid4
import hashlib
import json
import os
import re
import secrets
import signal
import socket
import struct
import sys
import traceback

sys.dont_write_bytecode = True
spec = spec_from_file_location("canvas_studio", Path(__file__).with_name("android-studio-flow.py"))
studio = module_from_spec(spec)
spec.loader.exec_module(studio)
c = studio.c
qa, local, rotation, login, require = c.qa, c.local, c.rotation, c.login, c.require
step, click, screen = studio.step, c.click, c.screen
NEW_TITLE = "Forumul" + secrets.token_hex(4)
STORY = studio.STORY
MODE = sys.argv[2] if len(sys.argv) > 2 else "flow"
NAME_MODE = MODE in ("name", "profiles", "talkback", "tabs", "switch")
SIZE = (500, 1055 if NAME_MODE else 1057 if sys.argv[2:] == ["format"] else 1056)


def preflight():
    require(not os.getenv("ADB_TRACE") and local.PKG == "ro.sarbato.mobile.localqa"
            and local.SERIAL == "emulator-5580" and re.fullmatch(r"a[0-9a-f]{6}@qa\.test", local.EMAIL)
            and login.ADDRESS == local.EMAIL == qa.actions.ADDRESS, "Profil localQa incorect.")
    require(local.adb("emu", "avd", "name").splitlines()[:1] == [b"Sarbato"], "AVD greșit.")
    for key, value in (("size", f"500x{SIZE[1]}".encode()), ("density", b"200")):
        require(local.shell("wm", key).split()[-1:] == [value], f"Profil necesar {SIZE} la 200 dpi.")
    require(float(local.shell("settings", "get", "global", "animator_duration_scale")) == 0
            and local.shell("cmd", "uimode", "night").split()[-1:] == [b"no"]
            and local.shell("settings", "get", "secure", "show_ime_with_hard_keyboard").strip() == b"0",
            "Verifică animațiile, tema și tastatura de test.")
    apk = Path("mobile/android/build/outputs/apk/localQa/Sarbato-localQa.apk")
    package = local.shell("pm", "path", local.PKG).strip().removeprefix(b"package:")
    digest = hashlib.sha256(apk.read_bytes()).hexdigest()
    require(package.endswith(b"/base.apk") and local.shell("sha256sum", package.decode()).split()[0] == digest.encode(),
            "APK instalat diferit.")
    print("Editor localQa SHA-256", digest, flush=True)
    c.note("apk", sha256=digest, size=SIZE)
    host, port = rotation.API
    require(host == "127.0.0.1" and port != 4000 and qa.api._BASE == f"http://{host}:{port}/api/v1",
            "Instanța NestJS privată nu a fost identificată.")
    rotation.port_free()
    local.mail("info")
    with socket.create_connection(rotation.API, timeout=2):
        pass
    login.qa.no_saved_session()


def capture(name):
    image = local.adb("exec-out", "screencap", "-p")
    require(image.startswith(b"\x89PNG\r\n\x1a\n") and struct.unpack(">II", image[16:24]) == SIZE,
            f"Captura Android nu corespunde profilului {SIZE}.")
    with (c.target / (name + ".png")).open("xb") as file:
        file.write(image)
    c.note("capture", name=name)
    # Keep completed measurements even if the integration process is interrupted.
    (c.target / "progress.json").write_text(json.dumps(c.diagnostics, ensure_ascii=False, indent=2))


def point(node):
    x, y, right, bottom = map(int, re.findall(r"-?\d+", node.get("bounds","")))
    require(0 <= x < right <= SIZE[0] and 0 <= y < bottom <= SIZE[1] and bottom - y >= 32
            and 45 <= (y + bottom) // 2 <= 1000 and node.get("enabled") == "true"
            and node.get("clickable") == "true", "Ținta atingerii este ascunsă sau inactivă.")
    return (x + right) // 2, (y + bottom) // 2


def tap_native(label, kind="Button"):
    node = c.controls(label)
    require(node.get("class") == "android.widget." + kind, "Control cu același text, dar de alt tip.")
    x, y = point(node)
    c.note("touch", x=x, y=y, kind=kind)
    local.tap(x, y)


def keyboard_top():
    top = re.search(rb"type=ime frame=\[0,(\d+)\]\[500,1056\].*?visible=true",
                    local.shell("dumpsys", "window"))
    return int(top[1]) if top and b"mInputShown=true" in local.shell("dumpsys", "input_method") else 0


def title_keyboard():
    setting = "show_ime_with_hard_keyboard"
    try:
        local.shell("settings", "put", "secure", setting, "1")
        sleep(.6)
        if not 0 < keyboard_top() < SIZE[1] - 150:
            local.tap(*point(c.controls("Numele de pe copertă", editor=True)))
        deadline = monotonic() + 16
        while not 0 < keyboard_top() < SIZE[1] - 150:
            require(monotonic() < deadline, "Tastatura virtuală nu a apărut la editare.")
            sleep(.4)
        sleep(.7)
        visible = rotation.snapshot()
        capture("M119-edit")
        field, = rotation.fields(visible)
        done, = [n for n in visible if n.get("text") == "Gata"]
        rect, button = [list(map(int, re.findall(r"-?\d+", n.get("bounds")))) for n in (field, done)]
        edge = keyboard_top()
        c.note("keyboard-visible", top=edge, field=rect, button=button)
        require(field.get("text") == NEW_TITLE and field.get("focused") == "true"
                and 0 <= rect[1] < rect[3] < button[1] < button[3] <= edge - 8
                and min(rect[3] - rect[1], button[3] - button[1]) >= 60,
                "Titlul activ sau Gata este acoperit de tastatură.")
        c.back()
    finally:
        local.shell("settings", "put", "secure", setting, "0")
        require(local.shell("settings", "get", "secure", setting).strip() == b"0", "Profil IME nerestabilit.")


def toolbar(label):
    # The fully visible top row is centred at y=41/42, above the form helper's
    # y=45 threshold. Check the actual clickable 48 dp button, not its heading.
    for attempt in range(3):
        nodes = rotation.snapshot()
        matches = [node for node in nodes if node.get("content-desc") == label
                   and node.get("class") == "android.widget.ImageButton"]
        if len(matches) == 1:
            node, = matches
            x, y, right, bottom = map(int, re.findall(r"-?\d+", node.get("bounds")))
            if (0 <= x < right <= SIZE[0] and 0 <= y < bottom <= 100
                    and min(right-x,bottom-y) >= 60 and node.get("clickable") == "true"):
                c.note("toolbar", label=label, bounds=[x,y,right,bottom])
                rotation.tap(node)
                return
        if attempt < 2:
            local.shell("input", "swipe", "482", "380", "482", "860", "600")
            sleep(.5)
    raise rotation.Failure("Comanda din bara editorului nu este vizibilă integral.")


def replace_title():
    # Hit the clickable TextView in the rendered hero, not the section settings card.
    tap_native(c.TITLE, "TextView")
    screen("Numele de pe copertă")
    field = c.controls("Numele de pe copertă", editor=True)
    require(field.get("text") == c.TITLE, "Editorul nu a pornit de la titlul invitației.")
    local.tap(*point(field))
    local.shell("input", "keyevent", "KEYCODE_MOVE_END", *(["KEYCODE_DEL"] * len(c.TITLE)))
    c.fill("Numele de pe copertă", NEW_TITLE)
    tap_native("Mărește")
    tap_native("Stânga")
    # Both the live preview and the editor have to reflect the change before commit.
    nodes = rotation.snapshot()
    require({"android.widget.EditText", "android.widget.TextView"} <= {
        n.get("class") for n in nodes if n.get("text") == NEW_TITLE
    }, "Titlul nu s-a actualizat în previzualizarea imediată.")
    if SIZE[1] == 1056:
        title_keyboard()
    else:
        capture("M119-edit")
    click("Gata")
    screen("Modificări nesalvate")
    c.controls(NEW_TITLE)
    capture("M120")
    toolbar("Anulează modificarea")
    screen("Modificări nesalvate")
    c.controls(c.TITLE)
    capture("undo")
    toolbar("Refă modificarea")
    screen("Modificări nesalvate")
    c.controls(NEW_TITLE)
    capture("redo")


def style():
    tap_native("Stil")
    screen("Stil")
    capture("M124")
    tap_native(NEW_TITLE, "TextView")
    screen("Format")
    click("Ecrane · Toate ecranele")
    click("Telefon")
    c.controls("Ecrane · Telefon")
    require(c.controls("Mărime · 8–160 px", editor=True).get("text") == "40",
            "Mărimea aleasă prin atingere nu apare în formatul pentru telefon.")
    c.controls("Stânga")
    capture("M122")
    c.back()
    screen("Stil")
    if SIZE[1] == 1057:
        step("culoare pe copertă, schimbarea domeniului și restabilirea valorilor")
        click("Culoarea textului și fundalul")
        screen("Culoarea textului")
        capture("M123")
        scope = "Culoare implicită pentru întreaga invitație"
        require(c.controls(scope).get("checked") == "false", "Domeniu inițial diferit.")
        click(scope)
        require(c.controls(scope).get("checked") == "true", "Nu s-a activat domeniul global.")
        click("Restabilește culorile inițiale")
        require(c.controls(scope).get("checked") == "false", "Domeniul implicit nu a fost restabilit.")
        c.back()
        screen("Stil")
    click("Fontul titlurilor")
    screen("Font")
    c.controls("Fraunces · ales")
    c.controls("Inter")
    capture("M121")
    click("Inter")
    screen("Stil")
    click("Aplică stilul")
    screen("Modificări nesalvate")
    c.controls(NEW_TITLE)


def section_rows(first, second):
    deadline = monotonic() + 14
    while monotonic() < deadline:
        buttons = {n.get("text", "").strip(): n for n in rotation.snapshot()
                   if n.get("class") == "android.widget.Button"}
        a, b = buttons.get("1   " + first), buttons.get("2   " + second)
        if a is not None and b is not None:
            start, end = point(a), point(b)
            require(start[1] < end[1] and a.get("long-clickable") == "true",
                    "Ordinea sau suportul de tragere nu corespunde.")
            return start, end
        sleep(.3)
    raise rotation.Failure("Ordinea secțiunilor nu a fost confirmată.")


def add_and_reorder():
    tap_native("Secțiuni")
    screen("Secțiuni")
    click("Adaugă o secțiune")
    screen("Adaugă o secțiune")
    capture("M134")
    click("Poveste")
    c.controls("Numele secțiunii", editor=True)
    c.fill("Text", STORY)
    capture("M136")
    click("Aplică modificările")
    screen("Modificări nesalvate")
    c.controls(STORY)
    tap_native("Secțiuni")
    screen("Secțiuni")
    start, end = section_rows("Copertă", "Poveste")
    capture("M133-before")
    c.note("drag", start=start, end=end)
    local.shell("input", "draganddrop", *map(str, (*start, *end)), "1200")
    section_rows("Poveste", "Copertă")
    capture("M133-after")
    # Verify the keyboard/accessibility alternative in both directions as well.
    for title, initial, final in (("mai jos", "Poveste", "Copertă"), ("mai sus", "Copertă", "Poveste")):
        node, = [n for n in rotation.snapshot() if n.get("content-desc") == "Mută Poveste " + title]
        local.tap(*point(node))
        section_rows(final, initial)
    click("2   Copertă")
    screen("Modificări nesalvate")
    c.controls(NEW_TITLE)


def readback(owner, workspace_id, number):
    base = "/workspaces/" + workspace_id

    def get(resource):
        c.note("api", resource=resource)
        return qa.api._request(owner, base + resource)

    site = get("/invitation-site")
    require(site["workspaceId"] == workspace_id and site["status"] == "draft"
            and site["accessPolicy"] == "token_only" and site["published"] is None
            and site["publishedAt"] is None and not get("/campaigns")["items"]
            and not get("/invitation-recipients")["items"], "Schița nu a rămas privată.")
    history = get("/invitation-site/versions")
    versions = history["items"]
    require(not history.get("nextCursor") and [v["versionNumber"] for v in versions] == list(range(number, 0, -1))
            and len({v["contentHash"] for v in versions}) == number
            and all(site["draft"][key] == versions[0][key] for key in ("id", "document", "settings", "contentHash")),
            "Schița și istoricul nu coincid.")
    for index, version in enumerate(versions):
        settings = version["settings"]
        require(version["isCurrentDraft"] is (index == 0) and not version["isPublished"]
                and version["publishedAt"] is None and settings["template"] == "nocturne"
                and settings["typography"]["heading"] == settings["editorStyle"]["headingFont"] == "sans",
                "Fontul și versiunea nu au fost păstrate.")
        sections = version["document"]["sections"]
        require([s["type"] for s in sections] == (["hero"] if version["versionNumber"] == 1 else ["story", "hero"])
                and all(s["visible"] for s in sections), "Ordinea secțiunilor nu a persistat.")
        hero = sections[-1]["content"]
        mobile = hero["textStyles"]["names"]["mobile"]
        require(hero["names"] == NEW_TITLE and mobile["align"] == "left" and mobile["fontSize"] == 40,
                "Titlu sau format mobil incorect.")
        if len(sections) == 2:
            require(sections[0]["content"]["body"] == STORY, "Textul noii secțiuni lipsește.")
    c.note("verified", version=number)
    return site


def interrupted_input(owner, workspace_id, saved):
    step("titlu neterminat, ieșire în fundal și recitire locală")
    tap_native(NEW_TITLE, "TextView")
    screen("Numele de pe copertă")
    field = c.controls("Numele de pe copertă", editor=True)
    require(field.get("text") == NEW_TITLE, "Titlu neașteptat.")
    local.tap(*point(field))
    local.shell("input", "keyevent", "KEYCODE_MOVE_END")
    local.shell("input", "text", "Local")
    require(any(n.get("text") == NEW_TITLE + "Local" for n in rotation.fields(rotation.snapshot())),
            "Textul local lipsește înainte de întrerupere.")
    instance = rotation.activity()
    local.shell("input", "keyevent", "KEYCODE_HOME")
    deadline = monotonic() + 12
    while True:
        dump = local.shell("dumpsys", "activity", login.roles.ENTRY)
        if (b"Local Activity " + instance[1] + b" State:" in dump
                and b"mStopped=true" in dump and b"mResumed=false" in dump):
            break
        require(monotonic() < deadline, "Editorul nu a ajuns în fundal.")
        sleep(.3)
    require(readback(owner, workspace_id, 1) == saved, "Trecerea în fundal a salvat pe server.")
    studio.open_studio()
    screen("Schiță nesalvată")
    require(rotation.activity()[0] != instance[0], "Procesul anterior a rămas activ.")
    click("Continuă editarea")
    screen("Modificări nesalvate")
    c.controls(NEW_TITLE + "Local")
    capture("recovered-input")
    c.back()
    screen("Închizi invitația?")
    click("Renunță la modificări")
    c.dialog_button("Șterge")
    c.controls("PLANUL TĂU")
    studio.open_studio()
    screen("Schiță salvată")
    c.controls(NEW_TITLE)
    require(readback(owner, workspace_id, 1) == saved, "Abandonarea copiei locale a afectat serverul.")


def selected_name(owner):
    step("M062 · nuntă de test și modelul Fir de bujor")
    reference = Path("docs/mobile/referinte/M062.png").read_bytes()
    require(struct.unpack(">II", reference[16:24]) == SIZE, "Profil diferit de originalul M062.")
    c.TITLE = "Ana & Mihai"
    edited = c.TITLE + "Test"
    c.sign_in()
    require(not qa.api._request(owner, "/workspaces"), "Alt eveniment în cont.")
    payload = dict(title=c.TITLE, eventType="wedding", partnerOneName="Ana", partnerTwoName="Mihai",
                   eventDate="2027-09-12", location="Brașov", timezone="Europe/Bucharest")
    req = Request(qa.api._BASE + "/workspaces", method="POST", data=json.dumps(payload).encode(),
                  headers={"Content-Type": "application/json", "Idempotency-Key": str(uuid4()),
                           "X-CSRF-Token": qa.workspace.csrf(owner)})
    with owner.open(req, timeout=16) as response:
        require(response.status == 201, "Crearea evenimentului M062 a eșuat.")
        event = json.load(response)["data"]
    require(event["title"] == c.TITLE and event["role"] == "couple_owner"
            and event["eventType"] == "wedding" and event["status"] == "active", "Eveniment neașteptat.")
    workspace_id = str(UUID(event["id"]))
    base = "/workspaces/" + workspace_id
    studio.open_studio()
    screen("Biblioteca de modele")
    c.fill("Caută un model", "bujor")
    click("Aplică filtrele")
    click("Fir de bujor")
    screen("Fir de bujor")
    click("Folosește acest model")
    screen("Modificări nesalvate")
    tap_native(c.TITLE, "TextView")
    step("M062 · nume selectat înainte de editare")
    field = "Nume"
    original = c.controls(field, editor=True)
    require(original.get("text") == c.TITLE, "Selecția nu păstrează numele.")
    sleep(.5)
    capture("M062")
    studio.readback(owner, workspace_id, 0)
    if MODE in ("profiles", "talkback", "tabs", "switch"):
        if MODE == "switch":
            from android_canvas_switch import check
            check(c, field, step, capture, toolbar)
        else:
            from android_canvas_profiles import check
            check(MODE, c, field, step)
        studio.readback(owner, workspace_id, 0)
        toolbar("Înapoi fără aplicare")
        screen("Modificări nesalvate")
        c.back()
        screen("Închizi invitația?")
        click("Renunță la modificări")
        c.dialog_button("Șterge")
        studio.readback(owner, workspace_id, 0)
        return logout()
    step("M062 · mărire, dreapta și restabilirea numelui după golire")
    for command, shot in (("Mărește", "M062-larger"), ("Dreapta", "M062-right")):
        control, = [node for node in rotation.snapshot() if node.get("content-desc") == command]
        rotation.tap(control)
        sleep(.45)
        capture(shot)
    require(any(n.get("selected") == "true" and n.get("content-desc") == "Dreapta"
                for n in rotation.snapshot()), "Alinierea la dreapta nu este activă.")
    local.tap(*point(c.controls(field, editor=True)))
    local.shell("input", "keyevent", "KEYCODE_MOVE_END", *(["KEYCODE_DEL"] * len(c.TITLE)))
    sleep(.6)
    empty, = rotation.fields(rotation.snapshot())
    require(not empty.get("text"), "Valoare neașteptată după golire.")
    capture("M062-empty")
    toolbar("Revino la textul din schiță")
    require(c.controls(field, editor=True).get("text") == c.TITLE and
            any(n.get("selected") == "true" and n.get("content-desc") == "Centru"
                for n in rotation.snapshot()), "Numele și alinierea nu s-au restabilit.")
    capture("M062-reset")
    local.tap(*point(c.controls(field, editor=True)))
    local.shell("input", "keyevent", "KEYCODE_MOVE_END")
    local.shell("input", "text", "Test")
    require(c.controls(field, editor=True).get("text") == edited, "Editare nereținută.")
    toolbar("Înapoi fără aplicare")
    screen("Modificări nesalvate")
    c.controls(c.TITLE)
    studio.readback(owner, workspace_id, 0)

    step("M062 · editare manuală, aliniere, anulare și refacere")
    tap_native(c.TITLE, "TextView")
    editor = c.controls(field, editor=True)
    require(editor.get("text") == c.TITLE, "Revenirea nu a abandonat valoarea provizorie.")
    local.tap(*point(editor))
    local.shell("input", "keyevent", "KEYCODE_MOVE_END")
    local.shell("input", "text", "Test")
    require(c.controls(field, editor=True).get("text") == edited, "Nume incorect după editare.")
    center, = [node for node in c.rotation.snapshot()
               if node.get("class") == "android.widget.ImageButton" and node.get("content-desc") == "Centru"]
    local.tap(*point(center))
    click("Gata")
    screen("Modificări nesalvate")
    c.controls(edited)
    toolbar("Anulează modificarea")
    screen("Modificări nesalvate")
    c.controls(c.TITLE)
    toolbar("Refă modificarea")
    screen("Modificări nesalvate")
    c.controls(edited)
    studio.readback(owner, workspace_id, 0)
    click("Salvează schița")
    screen("Schiță salvată")

    def verify():
        site = qa.api._request(owner, base + "/invitation-site")
        draft = site["draft"]
        hero, = draft["document"]["sections"]
        content = hero["content"]
        require(site["workspaceId"] == workspace_id and site["status"] == "draft"
                and site["accessPolicy"] == "token_only" and site["published"] is None
                and site["publishedAt"] is None and draft["versionNumber"] == 1
                and draft["settings"]["template"] == "bujor" and hero["type"] == "hero"
                and content["names"] == edited and content["textStyles"]["names"]["mobile"]["align"] == "center"
                and content["date"] == payload["eventDate"] and content["venue"] == payload["location"]
                and not qa.api._request(owner, base + "/campaigns")["items"]
                and not qa.api._request(owner, base + "/invitation-recipients")["items"],
                "Schița de nuntă nu corespunde sau nu a rămas privată.")
        return draft

    saved = verify()
    studio.open_studio()
    screen("Schiță salvată")
    tap_native(edited, "TextView")
    require(c.controls(field, editor=True).get("text") == edited and verify() == saved,
            "Nume sau versiune schimbată după repornire.")
    capture("M062-restored")
    c.back()
    screen("Schiță salvată")
    c.back()
    logout()


def logout():
    c.controls("PLANUL TĂU")
    click("Schimbă evenimentul")
    screen("Evenimentele mele")
    click("Deconectare")
    login.welcome()
    login.qa.no_saved_session()


def exercise(owner):
    step("autentificare și alegerea modelului Nocturne")
    c.sign_in()
    workspace_id = studio.create_workspace(owner)
    studio.readback(owner, workspace_id, 0)
    studio.open_studio()
    screen("Biblioteca de modele")
    c.fill("Caută un model", "nocturne")
    click("Aplică filtrele")
    click("Nocturne")
    screen("Nocturne")
    click("Folosește acest model")
    screen("Modificări nesalvate")
    c.controls(c.TITLE)
    capture("M118")
    step("atingerea titlului, editare, anulare și refacere")
    replace_title()
    step("format mobil, schimbarea fontului și salvarea versiunii 1")
    style()
    studio.readback(owner, workspace_id, 0)
    click("Salvează schița")
    screen("Schiță salvată")
    first = readback(owner, workspace_id, 1)
    if SIZE[1] == 1056:
        interrupted_input(owner, workspace_id, first)
    verify_order(owner, workspace_id, first)


def order_only(owner):
    """Isolate the unfinished reorder checks. Only v1 is a real API fixture in this mode."""
    step("conferință, schiță privată v1 pregătită prin API pentru reordonare")
    (c.target.parent / "canvas-order.event").write_text(c.TITLE)
    c.sign_in()
    workspace_id = studio.create_workspace(owner)
    studio.readback(owner, workspace_id, 0)
    catalog = json.loads(Path("mobile/android/src/main/assets/catalog.json").read_text())
    model, = [item["design"] for item in catalog if item["id"] == "nocturne"]
    model["headingFont"] = "sans"
    settings = dict(template="nocturne", spacing=model["spacing"], typography=dict(heading="sans"),
                    editorStyle=model, colors={key:model[key] for key in ("accent","surface","background","text")})
    hero = dict(id="hero", type="hero", title="Copertă", visible=True,
                content=dict(names=NEW_TITLE, eyebrow="Conferință",
                             textStyles=dict(names=dict(mobile=dict(align="left", fontSize=40)))))
    payload = dict(slug="qa-order-" + uuid4().hex, accessPolicy="TOKEN_ONLY", defaultLanguage="ro",
                   availableLanguages=["ro"], settings=settings, document=dict(sections=[hero]))
    qa.api._request(owner, "/workspaces/" + workspace_id + "/invitation-site/draft",
                    method="PUT", csrf=qa.workspace.csrf(owner), body=payload)
    first = readback(owner, workspace_id, 1)
    studio.open_studio()
    screen("Schiță salvată")
    c.controls(NEW_TITLE)
    capture("M062-order-baseline")
    verify_order(owner, workspace_id, first)


def verify_order(owner, workspace_id, first):
    step("adăugare și reordonare nativă prin tragere și butoane")
    add_and_reorder()
    require(readback(owner, workspace_id, 1) == first, "Editarea locală a modificat versiunea de pe server.")
    click("Salvează schița")
    screen("Schiță salvată")
    second = readback(owner, workspace_id, 2)
    require(first["id"] == second["id"] and second["version"] == first["version"] + 1
            and first["draft"]["id"] != second["draft"]["id"], "Actualizarea nu a produs o versiune distinctă.")
    step("repornire la rece, ordine, conținut și istoric")
    studio.open_studio()
    screen("Schiță salvată")
    c.controls(STORY)
    tap_native("Secțiuni")
    screen("Secțiuni")
    section_rows("Poveste", "Copertă")
    click("2   Copertă")
    screen("Schiță salvată")
    c.controls(NEW_TITLE)
    capture("restored")
    click("Istoricul versiunilor")
    screen("Istoric")
    c.controls("Versiunea 2")
    c.controls("Versiunea 1")
    capture("M158")
    require(readback(owner, workspace_id, 2) == second, "Datele de pe server s-au schimbat după repornire.")
    step("deconectare")
    c.back()
    screen("Schiță salvată")
    c.back()
    logout()


def run():
    c.target.mkdir(parents=True, exist_ok=False)
    with qa.private_api(journey=True):
        preflight()
        with qa.new_account(local.EMAIL, local.PASSWORD) as (owner, _, messages), rotation.reverse(rotation.API[1]):
            try:
                if NAME_MODE:
                    selected_name(owner)
                elif MODE == "order":
                    order_only(owner)
                else:
                    exercise(owner)
                require(qa.inbox(local.EMAIL) == messages, "Email suplimentar în Mailpit.")
            except (Exception, SystemExit):
                try:
                    c.failure_logout()
                except (Exception, SystemExit):
                    print("Curățarea localQa după întrerupere nu a fost confirmată.", flush=True)
                raise
            finally:
                login.stop_localqa()
    if MODE in ("profiles", "talkback", "tabs", "switch"):
        print("PASS M062 ·", MODE, "· verificare fără salvare.", flush=True)
    elif MODE == "order":
        print("PASS editor · v1 prin API, reordonare Android, salvare v2, istoric și repornire.", flush=True)
    elif NAME_MODE:
        print("PASS M062 · selecție, abandon, nume, aliniere, anulare, refacere și repornire.", flush=True)
    else:
        print("PASS editor · titlu, anulare și refacere, stil, ordine, două versiuni și repornire.", flush=True)


if __name__ == "__main__":
    if len(sys.argv) not in (2, 3) or MODE not in ("name", "profiles", "talkback", "tabs", "switch", "format", "flow", "order"):
        sys.exit("Utilizare: android-canvas-flow.py OUT [name|profiles|talkback|tabs|switch|format|flow|order]")
    c.target = Path(sys.argv[1])
    signal.signal(signal.SIGTERM, lambda *_: sys.exit(143))
    try:
        run()
    except (Exception, SystemExit) as exc:
        frames = [f"{Path(x.filename).stem}:{x.lineno}" for x in traceback.extract_tb(exc.__traceback__)
                  if x.filename == __file__ or Path(x.filename).name in ("android_canvas_profiles.py", "android_canvas_switch.py")]
        c.note("failure", error=type(exc).__name__, lines=frames)
        print("FAIL editor", c.stage, type(exc).__name__, "→".join(frames), flush=True)
        sys.exit(1)
    finally:
        if c.target.is_dir() and not (c.target / "audit.json").exists():
            with (c.target / "audit.json").open("x", encoding="utf-8") as file:
                json.dump(c.diagnostics, file, ensure_ascii=False, indent=2)
