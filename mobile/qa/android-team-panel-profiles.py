#!/usr/bin/env python3
"""M204 · panou restaurat la 150% închis și pe ecran înalt, fără confirmarea modificărilor."""
from importlib.util import module_from_spec, spec_from_file_location
import json
from pathlib import Path
import re
import signal
import sys
import traceback

sys.dont_write_bytecode = True
from PIL import Image, ImageStat
from android_profiles import profile

spec = spec_from_file_location("panel_rotation", Path(__file__).with_name("android-team-panel-rotate.py"))
r = module_from_spec(spec)
spec.loader.exec_module(r)
ui, fixture, m, c, qa, rotation, require = r.ui, r.fixture, r.m, r.c, r.qa, r.rotation, r.require
ROLE = "Colaborator din familie"
TRANSFER, REVOKE, CANCEL = "Reatribuie selecția", "Retrage accesul", "Renunță"
ORDER = ("assignee", "task", TRANSFER, REVOKE, CANCEL)
SYNTHETIC = re.compile(r"(?<![\w.+%-])(?:" + "|".join(map(re.escape, (
    fixture.OWNER, m.local.EMAIL, m.COLLEAGUE))) + r")(?![\w.-])")


def capture(name, state, nodes, viewport=None):
    require(nodes and not any(marker in SYNTHETIC.sub("", n.get(key, "")) for n in nodes
                              for key in ("text", "content-desc", "hint") for marker in ("@", "token=", "://")),
            "Captura conține date neașteptate.")
    size, _, _, night, _ = ui.PROFILES[name]
    path = c.target / f"M204-{name}-{state}.png"
    ui.capture(path, *map(int, size.split("x")))
    if viewport:
        with Image.open(path) as image:
            light = ImageStat.Stat(image.crop(viewport).convert("L")).median[0]
        c.note("panel-theme", png=path.name, median=light, night=night)
        require(light < 100 if night == "yes" else light > 150, "Tema panoului nu corespunde profilului.")


def tap(bounds):
    x, y, right, bottom = bounds
    ui.shell("input", "tap", str((x + right) // 2), str((y + bottom) // 2))


def panel(name, choice, state):
    size, dpi, _, _, cutout = ui.PROFILES[name]
    width, height = map(int, size.split("x"))
    nodes = rotation.snapshot()
    if state != "restored":
        # A rebuilt dialog can return either at the title or at the last command.
        for _ in range(5):
            if any(n.get("text") in (r.HEADING, m.TASK, TRANSFER, CANCEL) and
                   n.get("resource-id") != "android:id/alertTitle" for n in nodes):
                break
            c.sleep(.25)
            nodes = rotation.snapshot()
        require(not any(n.get("resource-id") == "android:id/button1" for n in nodes),
                "Confirmarea a rămas deschisă.")
    # Cancelling an AlertDialog may keep the underlying sheet at its last scroll position.
    for _ in range(6):
        scroll = ui.find([n.attrib for n in nodes], "ScrollView")
        require(scroll, "Lipsește panoul de retragere.")
        if any(n.get("text") == r.HEADING and ui.bounds(n.attrib)[1] > ui.bounds(scroll)[1] for n in nodes):
            break
        c.login.roles.swipe(scroll, toward_top=True)
        nodes = rotation.snapshot()
    required = {r.HEADING, m.COLLEAGUE, c.TITLE, "Sarcini active vizibile · 1", "Alege alt responsabil"}
    require(required <= {n.get("text") for n in nodes}, "Datele panoului au fost schimbate.")
    reached = {}
    for step in range(8):
        scroll = ui.find([n.attrib for n in nodes], "ScrollView")
        require(scroll, "Panou pierdut la derulare.")
        viewport = left, top, right, bottom = ui.bounds(scroll)
        require(0 <= left < right <= width and 0 <= top < bottom <= height and (not cutout or top > 0),
                "Panou în afara ecranului.")
        visible = {}
        edge = top
        for n in nodes:
            kind = n.get("class")
            if kind not in ("android.widget.Spinner", "android.widget.CheckBox", "android.widget.Button"):
                continue
            key = {"android.widget.Spinner": "assignee", "android.widget.CheckBox": "task"}.get(kind, n.get("text"))
            require(key in ORDER and key not in visible, "Comandă necunoscută sau repetată.")
            if not c.login.roles.inside(n.attrib, viewport):
                continue
            box = x, y, end, stop = ui.bounds(n.attrib)
            require(n.get("focusable") == n.get("enabled") == n.get("clickable") == "true"
                    and min(end - x, stop - y) >= round(48 * int(dpi) / 160) and y >= edge,
                    "Comandă inaccesibilă, suprapusă sau sub 48 dp.")
            if key == "assignee":
                require(r.selector(nodes)[1] == choice, "Responsabilul nu s-a păstrat.")
            if key == "task":
                require(n.get("text") == m.TASK and n.get("checked") == n.get("checkable") == "true",
                        "Sarcina bifată nu s-a păstrat.")
            edge = stop
            visible[key] = box
        reached.update(visible)
        c.note("panel-layout", profile=name, state=state, scrolls=step, viewport=viewport, targets=visible)
        if state == "restored":
            capture(name, f"{state}-{step:02d}", nodes, viewport)
        if CANCEL in visible:
            require(tuple(reached) == ORDER and all(key in visible for key in ORDER[2:]),
                    "O comandă lipsește sau ordinea acțiunilor s-a schimbat.")
            return visible
        c.login.roles.swipe(scroll)
        nodes = rotation.snapshot()
    raise AssertionError("Ultima comandă nu este accesibilă.")


def confirm(name, action, bounds, choice):
    tap(bounds)
    nodes = c.screen("Anulează", "Button")
    expected = (f"{m.TASK} → {choice}\n" if action == TRANSFER else
                f"{m.COLLEAGUE} va pierde accesul la {c.TITLE}.\nSarcini active vizibile care rămân atribuite · 1")
    require(any(n.get("text", "").startswith(expected) for n in nodes), "Rezumat de confirmare greșit.")
    buttons = {}
    for key, label in (("button1", "Reatribuie" if action == TRANSFER else "Retrage"), ("button2", "Anulează")):
        node, = [n for n in nodes if n.get("resource-id") == "android:id/" + key]
        require(node.get("text", "").casefold() == label.casefold() and ui.reachable(
            node.attrib, (0, 0, *map(int, ui.PROFILES[name][0].split("x")))), "Acțiune de confirmare inaccesibilă.")
        buttons[key] = ui.bounds(node.attrib)
    capture(name, "transfer" if action == TRANSFER else "revoke", nodes)
    # Never activate the positive action, even if Android changes the button order.
    if action == TRANSFER:
        c.back()
    else:
        tap(buttons["button2"])


def editor():
    nodes = c.screen("Drepturi în echipă")
    require({c.TITLE, m.COLLEAGUE} <= {n.get("text") for n in nodes}, "Alt coleg sau alt eveniment.")
    spinner, = [n for n in nodes if n.get("class") == "android.widget.Spinner"]
    require(any(n.get("text") == ROLE for n in spinner.iter("node")), "Rolul în curs s-a pierdut.")
    return nodes


def visit(name, unchanged):
    c.step("M204 · " + name + " · rol, responsabil alternativ și o sarcină bifată")
    m.selected_role(ROLE)
    m.press("Revocă accesul")
    spinner, initial = r.portrait()
    choice = r.OWNER if initial == r.MEMBER else r.MEMBER
    rotation.tap(spinner)
    option, _ = c.intents.wait_for(m.local, "CheckedTextView", choice)
    rotation.tap(option)
    rotation.tap(m.checked(m.TASK, False))
    r.portrait(choice, name + "-before")
    previous = rotation.activity()
    with profile(name):
        c.screen(r.HEADING)
        current = rotation.activity()
        require(current[0] == previous[0] and current[1] != previous[1], "Activitatea nu s-a refăcut în același proces.")
        c.note("recreated", profile=name, config=ui.display())
        buttons = panel(name, choice, "restored")
        unchanged()
        for action, state in ((TRANSFER, "after-back"), (REVOKE, "after-cancel")):
            c.step("M204 · " + name + " · " + action + " fără confirmare")
            confirm(name, action, buttons[action], choice)
            buttons = panel(name, choice, state)
            unchanged()
        if name == "compact":
            c.back()
        else:
            tap(buttons[CANCEL])
        capture(name, "editor", editor())
        require(rotation.activity() == current, "Recreare neașteptată în timpul anulării.")
        unchanged()
    require(ui.display() == r.BASE, "Profilul inițial nu a revenit.")
    nodes = editor()
    restored = rotation.activity()
    require(restored[0] == current[0] and restored[1] != current[1], "Revenire incorectă la profilul inițial.")
    m.selected_role(ROLE)
    r.capture(name + "-returned", nodes)
    unchanged()
    c.note("profile-complete", profile=name, restored=True, roleRetained=True, unchanged=True)


def exercise(owner, owner_id, base, actor, viewer, port):
    require(ui.display() == r.BASE and ui.SERIAL == m.local.SERIAL and ui.PKG == m.local.PKG,
            "Profil localQa diferit de 500×1057 la 200 dpi.")
    delegated, _ = fixture.invite(owner, base, actor, m.local.EMAIL, fixture.PARTNER)
    limited, _ = fixture.invite(owner, base, viewer, m.COLLEAGUE, "viewer")
    require({"task.read", "task.write", "task.assign", "team.remove", "team.update_role"} <= set(delegated["capabilities"])
            and "task.read" in limited["capabilities"], "Drepturi insuficiente.")
    path, task = r.create_task(owner, base, limited["id"])
    initial = fixture.directory(owner, base, owner_id)

    def unchanged():
        data = fixture.directory(owner, base, owner_id)
        require(len(data["members"]) == 3 and not data["invitations"] and
                {v["id"]: v["version"] for v in data["members"]} == {v["id"]: v["version"] for v in initial["members"]},
                "Echipa s-a modificat.")
        for (client, uid, _), address, role, access in ((actor, m.local.EMAIL, fixture.PARTNER, delegated),
                                                      (viewer, m.COLLEAGUE, "viewer", limited)):
            fixture.check_member(data, uid, address, role, access)
            actual = qa.api._request(client, base + "/bootstrap")["membership"]
            require(actual["id"] == access["id"] and actual["roleTemplate"] == role
                    and set(actual["capabilities"]) == set(access["capabilities"]), "Acces efectiv schimbat.")
        listed, = qa.api._request(viewer[0], base + "/tasks")["items"]
        require(qa.api._request(owner, path) == task and all(listed[key] == task[key] for key in
                ("id", "version", "title", "assigneeMembershipId", "status")), "Sarcină modificată.")
        c.note("readback", members=3, effectiveRolesUnchanged=True, taskUnchanged=True)

    unchanged()
    with rotation.reverse(port):
        c.sign_in(expected="Evenimentele mele")
        m.open_team()
        m.open_member()
        m.selected_role()
        selector, = [n for n in rotation.snapshot() if n.get("class") == "android.widget.Spinner"]
        rotation.tap(selector)
        desired, _ = c.intents.wait_for(m.local, "CheckedTextView", ROLE)
        rotation.tap(desired)
        for name in ("compact", "tall"):
            visit(name, unchanged)
        c.back()
        c.screen("Membri")
        c.screen(m.ROLE)
        c.back()
        c.screen("Mai mult")
        c.click("Schimbă evenimentul")
        c.screen("Evenimentele mele")
        c.click("Deconectare")
        m.login.welcome()
        m.login.qa.no_saved_session()
        unchanged()
        c.note("verified-before-cleanup", logout=True, restored=ui.display() == r.BASE)


if __name__ == "__main__":
    if len(sys.argv) != 2:
        sys.exit("android-team-panel-profiles.py OUTPUT")
    c.target = Path(sys.argv[1])
    c.target.mkdir(mode=0o700, parents=True, exist_ok=False)
    signal.signal(signal.SIGTERM, lambda *_: sys.exit(143))
    fixture.exercise = exercise
    try:
        fixture.run()
        require(ui.display() == r.BASE, "Profil inițial nerestaurat.")
        print("PASS M204 · compact 150% închis și înalt 100%, selecții păstrate, anulări fără modificări.")
    except (Exception, SystemExit, KeyboardInterrupt) as exc:
        frames = [(Path(f.filename).name, f.lineno) for f in traceback.extract_tb(exc.__traceback__)]
        c.note("failure", error=type(exc).__name__, frames=frames)
        print("FAIL M204", c.stage, type(exc).__name__, frames, flush=True)
        sys.exit(1)
    finally:
        (c.target / "audit.json").write_text(json.dumps(c.diagnostics, ensure_ascii=False, indent=2), encoding="utf-8")
