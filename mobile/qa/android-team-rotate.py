#!/usr/bin/env python3
"""M202–M203 · două rotiri ale aceleiași invitații locale, fără trimitere."""
from importlib.util import module_from_spec, spec_from_file_location
import json
from pathlib import Path
import signal
import sys
import traceback

sys.dont_write_bytecode = True
from android_profiles import _layout as ui
from android_resume_inflight import _turn

spec = spec_from_file_location("management", Path(__file__).with_name("android-team-management-flow.py"))
m = module_from_spec(spec)
spec.loader.exec_module(m)
c, qa, require = m.c, m.qa, m.require
BASE = ("500x1057", "200", "1.0", "no", False)
ROLE = "Colaborator din familie"
INVITE = "Invită un coleg"
RIGHTS = "Permisiuni"
SEND = "Trimite invitația"


def form():
    nodes = c.screen(INVITE)
    field, = m.rotation.fields(nodes)
    require(field.get("text") == m.COLLEAGUE and any(n.get("text") == c.TITLE for n in nodes),
            "M202 — destinatar sau eveniment schimbat.")
    m.target(field, "email")
    m.selected_role(ROLE)


def rights():
    nodes = c.screen(RIGHTS)
    require({m.COLLEAGUE, ROLE + " · " + c.TITLE} <= {n.get("text") for n in nodes},
            "M203 — destinatar, rol sau eveniment schimbat.")
    return nodes


def expanded_plan(nodes):
    require(any(n.get("content-desc") == "Plan · Editare · Restrânge" for n in nodes),
            "M203 — grupul Plan nu a rămas deschis după rotire.")
    require(any(n.get("text") == m.ALLOW and n.get("checked") == n.get("enabled") == "true"
                for n in nodes), "M203 — excepția nu mai este bifată în grupul deschis.")


def landscape(frame):
    # Inspect the recreated page without re-entering any data or tapping a permission.
    nodes = c.screen(INVITE) if frame == "M202" else rights()
    for index in range(6):
        scroll = ui.find([n.attrib for n in nodes], "ScrollView")
        require(scroll, "Formular absent în peisaj.")
        left, top, right, bottom = ui.bounds(scroll)
        if frame == "M202":
            def available(node):
                if node is None or node.get("enabled") != "true" or node.get("clickable") != "true":
                    return False
                x, y, r, b = ui.bounds(node.attrib)
                return left <= x < r <= right and top <= y < b <= bottom and min(r - x, b - y) >= 60

            field = next(iter(m.rotation.fields(nodes)), None)
            selector = next((n for n in nodes if n.get("class") == "android.widget.Spinner"), None)
            if available(field) and available(selector):
                require(field.get("text") == m.COLLEAGUE and any(
                    n.get("text") == ROLE for n in selector.iter("node")), "M202 — email sau rol pierdut.")
                break
        elif any(n.get("content-desc", "").startswith("Plan · ") for n in nodes):
            expanded_plan(nodes)
            break
        require(scroll["scrollable"] == "true", "Datele nu sunt accesibile în peisaj.")
        x = str(right - 18)
        ui.shell("input", "swipe", x, str(bottom - 100), x, str(top + 210), "540")
        c.sleep(.45)
        nodes = m.rotation.snapshot()
    else:
        raise AssertionError("M202–M203 — formular incomplet în peisaj.")
    require(not any(marker in n.get(key, "").replace(m.COLLEAGUE, "")
                    for n in nodes for key in ("text", "content-desc", "hint")
                    for marker in ("@", "token=", "://")), "Date neașteptate în captură.")
    ui.capture(c.target / f"{frame}-landscape.png", 1057, 500)
    c.note("landscape", frame=frame, scrolls=index)


def round_trip(frame):
    c.step(frame + " · rotire și revenire în portret")
    require(ui.display() == BASE and ui.SERIAL == m.local.SERIAL and ui.PKG == m.local.PKG,
            "Profil de rotire incorect.")
    original = m.rotation.activity()
    try:
        rotated = _turn(c, original, "1057x500")
        landscape(frame)
        require(m.rotation.activity() == rotated, "Recreare suplimentară în peisaj.")
        portrait = _turn(c, rotated, BASE[0])
    finally:
        if ui.display()[0] != BASE[0]:
            ui.shell("wm", "size", BASE[0])
            c.sleep(2)
        require(ui.display() == BASE, "Profilul inițial nu a revenit.")
    if frame == "M202":
        form()
    else:
        expanded_plan(rights())
        m.checked(m.ALLOW, True)
    require(m.rotation.activity() == portrait, "Recreare suplimentară în portret.")
    m.capture(frame + "-restored")


def landscape_command(label, frame):
    for attempt in range(10):
        nodes = [n.attrib for n in m.rotation.snapshot() if n.get("package") == m.local.PKG]
        scroll = ui.find(nodes, "ScrollView")
        require(scroll, "Formularul nu poate fi derulat.")
        left, top, right, bottom = ui.bounds(scroll)
        require(0 <= left < right <= 1057 and 0 <= top < bottom <= 500, "Zona de derulare depășește ecranul.")
        button = ui.find(nodes, "Button", label)
        if button:
            x, y, r, b = ui.bounds(button)
            if left <= x < r <= right and top <= y < b <= bottom and min(r-x, b-y) >= 60:
                require(button.get("clickable") == button.get("enabled") == "true", "Comandă inactivă.")
                require(not any(marker in n.get(key, "").replace(m.COLLEAGUE, "")
                                for n in nodes for key in ("text", "content-desc", "hint")
                                for marker in ("@", "token=", "://")), "Date neașteptate în captură.")
                ui.capture(c.target / f"{frame}-landscape-action.png", 1057, 500)
                ui.shell("input", "tap", str((x+r)//2), str((y+b)//2))
                c.note("landscape-action", frame=frame, scrolls=attempt, bounds=[x,y,r,b])
                return
        require(scroll.get("scrollable") == "true", "Buton inaccesibil.")
        x = str(right-18)
        ui.shell("input", "swipe", x, str(bottom-65), x, str(top+90), "500")
        c.sleep(.45)
    raise AssertionError("Butonul de jos nu a putut fi apăsat.")


def landscape_actions():
    c.step("M202–M203 · acces la ambele comenzi și anulare în peisaj")
    try:
        rotated = _turn(c, m.rotation.activity(), "1057x500")
        c.screen(INVITE)
        landscape_command("Verifică accesul", "M202")
        rights()
        landscape_command(SEND, "M203")
        dialog = c.screen("Anulează", "Button")
        require(any(n.get("text", "").splitlines() == [m.COLLEAGUE, ROLE + " · " + c.TITLE]
                    for n in dialog), "Rezumatul a reaplicat excepția anulată.")
        cancel, = [n for n in dialog if n.get("resource-id") == "android:id/button2"
                   and n.get("text", "").casefold() == "anulează"]
        x, y, r, b = ui.bounds(cancel.attrib)
        require(0 <= x < r <= 1057 and 0 <= y < b <= 500
                and cancel.get("enabled") == cancel.get("clickable") == "true", "Anulare indisponibilă.")
        ui.shell("input", "tap", str((x+r)//2), str((y+b)//2))
        c.screen(SEND, "Button")
        c.back()
        c.screen(INVITE)
        require(m.rotation.activity() == rotated, "Activitate schimbată în peisaj.")
        _turn(c, rotated, BASE[0])
    finally:
        if ui.display()[0] != BASE[0]:
            ui.shell("wm", "size", BASE[0])
            c.sleep(2)
        require(ui.display() == BASE, "Profil nerestabilit după anulare.")
    form()


def exercise(owner, viewer, user, initial, *, race=False):
    base = "/workspaces/" + m.team.studio.create_workspace(owner)
    member = qa.api._request(owner, base + "/bootstrap")["membership"]
    require(member["roleTemplate"] == "couple_owner" and {"team.invite", "task.write"} <= set(member["capabilities"])
            and qa.api._request(viewer, "/me")["user"]["id"] == user, "Cont sau acces local incorect.")

    def unchanged():
        data = qa.api._request(owner, base + "/members")
        only, = data["members"]
        require(only["id"] == member["id"] and only["role"] == "couple_owner" and not data["invitations"]
                and not qa.api._request(viewer, "/workspaces") and qa.inbox(m.COLLEAGUE) == initial,
                "Invitație, acces sau mesaj neașteptat.")

    unchanged()
    c.sign_in(c.TITLE)
    m.open_team()
    c.step("M202 · destinatar sintetic și rol diferit de cel implicit")
    m.press(INVITE)
    c.screen(INVITE)
    c.fill("Email", m.COLLEAGUE)
    m.selected_role()
    selector, = [n for n in m.rotation.snapshot() if n.get("class") == "android.widget.Spinner"]
    m.rotation.tap(selector)
    option, _ = c.intents.wait_for(m.local, "CheckedTextView", ROLE)
    m.rotation.tap(option)
    form()
    m.capture("M202-before")
    round_trip("M202")
    unchanged()

    c.step("M203 · excepție nesalvată pentru sarcini")
    m.press("Verifică accesul")
    rights()
    m.capture("M203-collapsed")
    m.group("Plan", "Doar citire")
    m.rotation.tap(m.checked(m.ALLOW, False))
    m.checked(m.ALLOW, True)
    m.capture("M203-before")
    round_trip("M203")
    unchanged()

    c.step("M203 · verificare rezumat și anulare fără invitație")
    m.group("Plan", "Editare", False)
    m.press(SEND)
    nodes = c.screen("Anulează", "Button")
    expected = [m.COLLEAGUE, ROLE + " · " + c.TITLE, "Permite · " + m.ALLOW]
    require(any(n.get("text", "").splitlines() == expected for n in nodes), "Rezumatul invitației s-a schimbat.")
    c.dialog_button("Anulează")
    c.screen(SEND, "Button")
    c.back()
    form()
    landscape_actions()
    unchanged()
    c.back()
    c.screen("Membri")
    unchanged()
    c.back()
    c.screen("Mai mult")
    c.click("Schimbă evenimentul")
    c.screen("Evenimentele mele")
    c.click("Deconectare")
    m.login.welcome()
    m.login.qa.no_saved_session()
    unchanged()
    c.note("verified", role=ROLE, exception=m.ALLOW, cancelled=True, invitations=0, messages=0, logout=True)


if __name__ == "__main__":
    if len(sys.argv) != 2:
        sys.exit("android-team-rotate.py OUTPUT")
    c.target = Path(sys.argv[1])
    c.target.mkdir(mode=0o700, parents=True, exist_ok=False)
    signal.signal(signal.SIGTERM, lambda *_: sys.exit(143))
    m.exercise = exercise
    try:
        m.run()
        print("PASS M202–M203 · rotire, rol, excepție nesalvată, anulare și deconectare.")
    except (Exception, SystemExit) as exc:
        frames = [(Path(f.filename).name, f.lineno) for f in traceback.extract_tb(exc.__traceback__)]
        c.note("failure", error=type(exc).__name__, frames=frames)
        print("FAIL M202–M203", c.stage, type(exc).__name__, frames, flush=True)
        sys.exit(1)
    finally:
        (c.target / "audit.json").write_text(json.dumps(c.diagnostics, ensure_ascii=False, indent=2))
