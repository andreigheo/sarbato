#!/usr/bin/env python3
"""M204 · rotire cu reatribuire pregătită, apoi anulare fără transfer sau revocare."""
from importlib.util import module_from_spec, spec_from_file_location
import json
from pathlib import Path
import re
import signal
import sys
import traceback
from urllib.request import Request
from uuid import UUID, uuid4

sys.dont_write_bytecode = True
from android_profiles import _layout as ui
from android_resume_inflight import _turn

spec = spec_from_file_location("team_fixture", Path(__file__).with_name("android-team-loss.py"))
fixture = module_from_spec(spec)
spec.loader.exec_module(fixture)
m, c, qa, rotation, require = fixture.m, fixture.c, fixture.qa, fixture.rotation, fixture.require
BASE = ("500x1057", "200", "1.0", "no", False)
HEADING = "Retragi accesul?"
MEMBER = "Test Mobil (tu)"
OWNER = "Test Mobil · " + fixture.OWNER


def create_task(owner, base, member):
    require(not qa.api._request(owner, base + "/tasks")["items"], "Evenimentul are deja sarcini.")
    request = Request(qa.api._BASE + base + "/tasks", method="POST",
                      data=json.dumps(dict(title=m.TASK, assigneeMembershipId=member)).encode(),
                      headers={"Content-Type": "application/json", "Idempotency-Key": str(uuid4()),
                               "X-CSRF-Token": qa.workspace.csrf(owner)})
    with owner.open(request, timeout=16) as response:
        require(response.status == 201, "Crearea sarcinii de test a eșuat.")
        path = base + "/tasks/" + str(UUID(json.load(response)["data"]["id"]))
    task = qa.api._request(owner, path)
    require(task["assigneeMembershipId"] == member and task["title"] == m.TASK
            and task["status"] not in ("completed", "archived"), "Sarcină inițială diferită.")
    return path, task


def capture(name, nodes, landscape=False):
    synthetic = re.compile(r"(?<![\w.+%-])(?:" + "|".join(map(re.escape, (
        fixture.OWNER, m.local.EMAIL, m.COLLEAGUE))) + r")(?![\w.-])")
    require(nodes and not any(marker in synthetic.sub("", n.get(key, "")) for n in nodes
                              for key in ("text", "content-desc", "hint") for marker in ("@", "token=", "://")),
            "Date neașteptate în captură.")
    size = (1057, 500) if landscape else (500, 1057)
    ui.capture(c.target / f"M204-{name}.png", *size)


def selector(nodes):
    spinner, = [n for n in nodes if n.get("class") == "android.widget.Spinner"]
    value, = [n.get("text") for n in spinner.iter("node") if n.get("text")]
    require(value in (MEMBER, OWNER), "Responsabil neașteptat.")
    return spinner, value


def portrait(choice=None, name=None):
    nodes = c.screen(HEADING)
    require({c.TITLE, m.COLLEAGUE, "Sarcini active vizibile · 1", "Alege alt responsabil"}
            <= {n.get("text") for n in nodes}, "Panoul nu corespunde evenimentului și colegului.")
    spinner, value = selector(nodes)
    edge = m.target(spinner, "assignee")
    box, = [n for n in nodes if n.get("text") == m.TASK]
    require(box.get("checkable") == "true" and box.get("checked") == str(choice is not None).lower()
            and (choice is None or value == choice), "Sarcina sau responsabilul s-a schimbat.")
    edge = m.target(box, "task", edge)
    for label in ("Reatribuie selecția", "Retrage accesul", "Renunță"):
        node = c.visible_control(nodes, label)
        require(node is not None, "Comanda din panou nu este vizibilă.")
        edge = m.target(node, label, edge)
    if name:
        capture(name, nodes)
        c.note("panel", state=name, nonDefaultAssignee=True, checked=True)
    return spinner, value


def landscape(choice):
    nodes = c.screen(HEADING)
    require({c.TITLE, m.COLLEAGUE, "Sarcini active vizibile · 1"} <= {n.get("text") for n in nodes},
            "Eveniment sau coleg schimbat în peisaj.")
    capture("landscape", nodes, True)
    for attempt in range(5):
        scroll = ui.find([n.attrib for n in nodes], "ScrollView")
        require(scroll, "Lipsește panoul derulabil în peisaj.")
        left, top, right, bottom = ui.bounds(scroll)
        require(0 <= left < right <= 1057 and 0 <= top < bottom <= 500, "Panou decupat.")
        spinner = ui.find([n.attrib for n in nodes], "Spinner")
        box = ui.find([n.attrib for n in nodes], "CheckBox", m.TASK)
        if spinner and box and all(top <= ui.bounds(n)[1] <= ui.bounds(n)[3] - 60 <= bottom - 60
                                   for n in (spinner, box)):
            require(selector(nodes)[1] == choice and box["checked"] == box["checkable"] == "true"
                    and box["enabled"] == spinner["enabled"] == "true", "Selecția s-a pierdut în peisaj.")
            if attempt:
                capture("landscape-selection", nodes, True)
            c.note("landscape", scrolls=attempt, nonDefaultAssignee=True, checked=True)
            return
        require(scroll["scrollable"] == "true" and bottom - top >= 240 and right - left > 40,
                "Selecția nu poate fi inspectată în peisaj.")
        x = str(right - 18)
        ui.shell("input", "swipe", x, str(bottom - 75), x, str(bottom - 210), "540")
        c.sleep(.45)
        nodes = rotation.snapshot()
    raise AssertionError("M204 — selecție inaccesibilă în peisaj.")


def rotate_panel(choice):
    previous = rotation.activity()
    try:
        rotated = _turn(c, previous, "1057x500")
        landscape(choice)
        nodes = rotation.snapshot()
        scroll = ui.find([n.attrib for n in nodes], "ScrollView")
        require(scroll, "Lipsește panoul în peisaj.")
        left, edge, right, bottom = ui.bounds(scroll)
        for label in ("Reatribuie selecția", "Retrage accesul", "Renunță"):
            node = c.visible_control(nodes, label)
            require(node is not None and node.get("clickable") == "true", "Comandă inaccesibilă în peisaj.")
            x, y, end, stop = ui.bounds(node.attrib)
            require(left <= x <= end - 60 <= right - 60 and edge <= y <= stop - 60 <= bottom - 60,
                    "Comandă incompletă în peisaj.")
            c.note("landscape-action", label=label, bounds=[x, y, end, stop])
            edge = stop
        require(rotation.activity() == rotated, "Recreare suplimentară în peisaj.")
        restored = _turn(c, rotated, BASE[0])
    finally:
        if ui.display()[0] != BASE[0]:
            ui.shell("wm", "size", BASE[0])
            c.sleep(2)
        require(ui.display() == BASE, "Profil inițial nerestaurat.")
    portrait(choice, "restored")
    require(rotation.activity() == restored, "Recreare suplimentară în portret.")


def exercise(owner, owner_id, base, actor, viewer, port):
    require(ui.display() == BASE and ui.SERIAL == m.local.SERIAL and ui.PKG == m.local.PKG,
            "Profil de rotire greșit.")
    delegated, _ = fixture.invite(owner, base, actor, m.local.EMAIL, fixture.PARTNER)
    limited, _ = fixture.invite(owner, base, viewer, m.COLLEAGUE, "viewer")
    require({"task.read", "task.write", "task.assign", "team.remove", "team.update_role"} <= set(delegated["capabilities"])
            and "task.read" in limited["capabilities"], "Acces insuficient pentru probă.")
    path, task = create_task(owner, base, limited["id"])
    accounts = ((actor, m.local.EMAIL, fixture.PARTNER, delegated), (viewer, m.COLLEAGUE, "viewer", limited))

    def readback():
        data = fixture.directory(owner, base, owner_id)
        require(len(data["members"]) == 3 and not data["invitations"], "Echipa s-a schimbat.")
        for (client, uid, _), address, role, access in accounts:
            fixture.check_member(data, uid, address, role, access)
            current = qa.api._request(client, base + "/bootstrap")["membership"]
            require(current["id"] == access["id"] and current["roleTemplate"] == role
                    and set(current["capabilities"]) == set(access["capabilities"]), "Acces efectiv schimbat.")
        require(qa.api._request(owner, path) == task, "Sarcina a fost modificată.")
        listed, = qa.api._request(viewer[0], base + "/tasks")["items"]
        detail = qa.api._request(viewer[0], path)
        require(all(row[key] == task[key] for row in (listed, detail)
                    for key in ("id", "version", "title", "assigneeMembershipId", "status")),
                "Sarcina citită de coleg s-a schimbat.")
        return {row["id"]: row["version"] for row in data["members"]}

    initial = readback()
    with rotation.reverse(port):
        c.step("M204 · alt responsabil și o sarcină bifată")
        c.sign_in(expected="Evenimentele mele")
        m.open_team()
        m.open_member()
        m.selected_role()
        role = "Colaborator din familie"
        role_selector, = [n for n in rotation.snapshot() if n.get("class") == "android.widget.Spinner"]
        rotation.tap(role_selector)
        desired, _ = c.intents.wait_for(m.local, "CheckedTextView", role)
        rotation.tap(desired)
        m.selected_role(role)
        m.press("Revocă accesul")
        spinner, current = portrait()
        choice = OWNER if current == MEMBER else MEMBER
        rotation.tap(spinner)
        option, _ = c.intents.wait_for(m.local, "CheckedTextView", choice)
        rotation.tap(option)
        rotation.tap(m.checked(m.TASK, False))
        portrait(choice, "before")
        c.step("M204 · rotire și restaurare fără a reface selecția")
        rotate_panel(choice)
        require(readback() == initial, "Apartenență modificată la rotire.")
        c.step("M204 · verificarea rezumatului și anulare fără reatribuire")
        m.press("Reatribuie selecția")
        nodes = c.screen("Reatribui sarcinile?")
        require(any(n.get("text", "").startswith(f"{m.TASK} → {choice}\n") for n in nodes),
                "Destinația sau sarcina diferă în confirmare.")
        c.dialog_button("Anulează")
        portrait(choice, "cancelled")
        m.press("Renunță")
        nodes = c.screen("Drepturi în echipă")
        require(any(n.get("text") == m.COLLEAGUE for n in nodes), "Anularea a schimbat colegul.")
        m.selected_role(role)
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
        require(readback() == initial, "Apartenență modificată după anulare.")
        c.note("verified-before-cleanup", members=3, taskUnchanged=True, accessUnchanged=True, logout=True)


if __name__ == "__main__":
    if len(sys.argv) != 2:
        sys.exit("android-team-panel-rotate.py OUTPUT")
    c.target = Path(sys.argv[1])
    c.target.mkdir(mode=0o700, parents=True, exist_ok=False)
    signal.signal(signal.SIGTERM, lambda *_: sys.exit(143))
    # Reuse the private API, account setup, guards and teardown only. No loss scenario.
    fixture.exercise = exercise
    try:
        fixture.run()
        print("PASS M204 · selecție păstrată la rotire, anulare, acces și sarcină neschimbate.")
    except (Exception, SystemExit, KeyboardInterrupt) as exc:
        frames = [(Path(f.filename).name, f.lineno) for f in traceback.extract_tb(exc.__traceback__)]
        c.note("failure", error=type(exc).__name__, frames=frames)
        print("FAIL M204", c.stage, type(exc).__name__, frames, flush=True)
        sys.exit(1)
    finally:
        (c.target / "audit.json").write_text(json.dumps(c.diagnostics, ensure_ascii=False, indent=2), encoding="utf-8")
