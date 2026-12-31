#!/usr/bin/env python3
"""M204 · schimbare de versiune între două rotiri, cu două sarcini bifate."""
from importlib.util import module_from_spec, spec_from_file_location
import json
from pathlib import Path
import re
import signal
import sys
import traceback

sys.dont_write_bytecode = True
from android_profiles import _layout as ui
from android_resume_inflight import _turn

spec = spec_from_file_location("partial", Path(__file__).with_name("android-team-partial.py"))
p = module_from_spec(spec)
spec.loader.exec_module(p)
fixture, m, c, qa, rotation, require = p.t, p.m, p.c, p.qa, p.rotation, p.require
BASE = ("500x1057", "200", "1.0", "no", False)
HEADING = "Retragi accesul?"
WARNING = "Datele s-au schimbat. Verifică responsabilul și sarcinile."
EMPTY = "Alege cel puțin o sarcină."
TRANSFER = "Reatribuie selecția"
OPTIONS = {p.RECIPIENT, "Test Mobil · " + fixture.OWNER}


def capture(name, nodes, landscape=False):
    synthetic = re.compile(r"(?<![\w.+%-])(?:" + "|".join(map(re.escape, (
        fixture.OWNER, m.local.EMAIL, m.COLLEAGUE))) + r")(?![\w.-])")
    require(nodes and not any(marker in synthetic.sub("", n.get(key, "")) for n in nodes
                              for key in ("text", "content-desc", "hint") for marker in ("@", "token=", "://")),
            "Captură oprită din cauza unor date neașteptate.")
    ui.capture(c.target / f"M204-changed-{name}.png", *((1057, 500) if landscape else (500, 1057)))


def heading():
    nodes = c.screen(HEADING)
    require({c.TITLE, m.COLLEAGUE, "Sarcini active vizibile · 2", "Alege alt responsabil"}
            <= {n.get("text") for n in nodes}, "Alt coleg, eveniment sau număr de sarcini.")
    return nodes


def selection(nodes, labels, checked, choice=None):
    spinner, = [n for n in nodes if n.get("class") == "android.widget.Spinner"]
    value, = [n.get("text") for n in spinner.iter("node") if n.get("text")]
    require(value in OPTIONS and (choice is None or value == choice), "Responsabil neașteptat.")
    boxes = sorted((n for n in nodes if n.get("class") == "android.widget.CheckBox"),
                   key=lambda n: ui.bounds(n.attrib)[1])
    ordered = [n.get("text") for n in boxes]
    require(len(ordered) == 2 and set(ordered) == set(labels)
            and all(n.get("checkable") == n.get("enabled") == "true"
                    and n.get("checked") == str(checked).lower() for n in boxes),
            "Bifele sau titlurile sarcinilor nu corespund.")
    return spinner, value, ordered


def select_both(tasks):
    nodes = heading()
    spinner, initial, ordered = selection(nodes, tasks, False)
    m.target(spinner, "assignee")
    choice, = OPTIONS - {initial}
    rotation.tap(spinner)
    option, _ = c.intents.wait_for(m.local, "CheckedTextView", choice)
    rotation.tap(option)
    for label in ordered:
        rotation.tap(m.checked(label, False))
    nodes = heading()
    _, _, displayed = selection(nodes, tasks, True, choice)
    require(displayed == ordered, "Ordinea sarcinilor s-a schimbat înaintea rotirii.")
    capture("before", nodes)
    c.note("selected", checked=2, alternate=True, order=[p.TITLES.index(label) for label in ordered])
    return initial, choice, ordered


def landscape(choice, ordered):
    nodes = heading()
    for step in range(6):
        scroll = ui.find([n.attrib for n in nodes], "ScrollView")
        require(scroll, "Lipsește panoul în peisaj.")
        viewport = left, top, right, bottom = ui.bounds(scroll)
        require(0 <= left < right <= 1057 and 0 <= top < bottom <= 500, "Panou decupat.")
        controls = [n for n in nodes if n.get("class") in ("android.widget.CheckBox", "android.widget.Spinner")]
        if len(controls) == 3 and all(c.login.roles.inside(n.attrib, viewport)
                                      and ui.bounds(n.attrib)[3] - ui.bounds(n.attrib)[1] >= 60 for n in controls):
            _, _, displayed = selection(nodes, ordered, True, choice)
            require(displayed == ordered and not any(n.get("text") == WARNING for n in nodes),
                    "Ordine diferită sau avertizare înaintea redenumirii.")
            capture("landscape", nodes, True)
            c.note("landscape", scrolls=step, checked=2, alternate=True)
            return
        require(scroll["scrollable"] == "true" and bottom - top >= 240 and right - left > 40,
                "Selecția nu este accesibilă în peisaj.")
        x = str(right - 18)
        ui.shell("input", "swipe", x, str(bottom - 75), x, str(bottom - 190), "540")
        c.sleep(.45)
        nodes = rotation.snapshot()
    raise AssertionError("M204 — nu se pot verifica ambele bife în peisaj.")


def exercise(owner, owner_id, base, actor, viewer, port):
    require(ui.display() == BASE and ui.SERIAL == m.local.SERIAL and ui.PKG == m.local.PKG,
            "Profil localQa diferit de 500×1057 la 200 dpi.")
    delegated, _ = fixture.invite(owner, base, actor, m.local.EMAIL, fixture.PARTNER)
    limited, _ = fixture.invite(owner, base, viewer, m.COLLEAGUE, "viewer")
    require({"task.read", "task.write", "task.assign", "team.remove"} <= set(delegated["capabilities"])
            and "task.read" in limited["capabilities"] and not qa.api._request(owner, base + "/tasks")["items"],
            "Drepturi sau stare inițială diferite.")
    tasks = {title: p.write_fixture(owner, base, dict(title=title, assigneeMembershipId=limited["id"]))
             for title in p.TITLES}
    accounts = ((actor, m.local.EMAIL, fixture.PARTNER, delegated), (viewer, m.COLLEAGUE, "viewer", limited))

    def verify(expected):
        data = fixture.directory(owner, base, owner_id)
        require(len(data["members"]) == 3 and not data["invitations"], "Echipa s-a schimbat.")
        for (client, uid, _), address, role, access in accounts:
            fixture.check_member(data, uid, address, role, access)
            current = qa.api._request(client, base + "/bootstrap")["membership"]
            require(current["id"] == access["id"] and current["roleTemplate"] == role
                    and set(current["capabilities"]) == set(access["capabilities"]), "Accesul s-a schimbat.")
        for client in (owner, actor[0], viewer[0]):
            page = qa.api._request(client, base + "/tasks")
            require(len(page["items"]) == 2 and not page.get("nextCursor"), "Lista sarcinilor diferă.")
            for task in expected:
                row, = [item for item in page["items"] if item["id"] == task["id"]]
                detail = qa.api._request(client, p.path(base, task))
                keys = ("id", "title", "assigneeMembershipId", "version", "status", "isPrivate")
                require(task["assigneeMembershipId"] == limited["id"] and (client is not owner or detail == task)
                        and all(row[k] == detail[k] == task[k] for k in keys), "Transfer sau schimbare neașteptată.")
        return {row["id"]: row["version"] for row in data["members"]}

    baseline = verify(tasks.values())
    with rotation.reverse(port):
        c.step("M204 · două sarcini bifate și alt responsabil înainte de rotire")
        c.sign_in("Evenimentele mele")
        m.open_team()
        m.open_member()
        m.press("Revocă accesul")
        initial, choice, ordered = select_both(tasks)
        first, second = (tasks[label] for label in ordered)
        try:
            rotated = _turn(c, rotation.activity(), "1057x500")
            landscape(choice, ordered)
            c.step("M204 · proprietarul redenumește a doua sarcină înaintea recitirii")
            revised = p.write_fixture(owner, base, {"title": p.REVISED}, previous=second)
            expected = (first, revised)
            require(verify(expected) == baseline and rotation.activity() == rotated,
                    "Acces sau activitate schimbată înainte de revenire.")
            c.note("renamed", displayIndex=2, firstVersion=first["version"],
                   secondVersions=[second["version"], revised["version"]])
            restored = _turn(c, rotated, BASE[0])
        finally:
            if ui.display()[0] != BASE[0]:
                ui.shell("wm", "size", BASE[0])
                c.sleep(2)
            require(ui.display() == BASE, "Profilul inițial nu a revenit.")
        c.step("M204 · avertisment și ambele bife eliminate la revenire")
        nodes = heading()
        labels = (first["title"], revised["title"])
        selection(nodes, labels, False, initial)
        require(rotation.activity() == restored and any(n.get("text") == WARNING for n in nodes)
                and not any(second["title"] in n.get(key, "") for n in nodes for key in ("text", "content-desc")),
                "Avertisment absent sau titlu vechi încă prezent.")
        capture("reset", nodes)
        require(verify(expected) == baseline, "Apartenențe schimbate la revenire.")
        m.press(TRANSFER)
        nodes = c.screen(EMPTY)
        selection(nodes, labels, False, initial)
        require(not any(n.get("resource-id") == "android:id/button1" for n in nodes),
                "Confirmare prezentă fără selecție.")
        capture("empty", nodes)
        m.press("Renunță")
        c.screen("Drepturi în echipă")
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
        require(verify(expected) == baseline, "Apartenențe schimbate după anulare.")
        c.note("verified-before-cleanup", checked=0, warning=True, transferBlocked=True,
               assigneesUnchanged=True, members=3, permissionsUnchanged=True, logout=True)


if __name__ == "__main__":
    if len(sys.argv) != 2:
        sys.exit("android-team-rotate-changed.py OUTPUT")
    c.target = Path(sys.argv[1])
    c.target.mkdir(mode=0o700, parents=True, exist_ok=False)
    signal.signal(signal.SIGTERM, lambda *_: sys.exit(143))
    fixture.exercise = exercise
    try:
        fixture.run()
        print("PASS M204 · avertisment după redenumire, nicio bifă veche, responsabili și acces păstrate.")
    except (Exception, SystemExit, KeyboardInterrupt) as exc:
        frames = [(Path(f.filename).name, f.lineno) for f in traceback.extract_tb(exc.__traceback__)]
        c.note("failure", error=type(exc).__name__, frames=frames)
        print("FAIL M204", c.stage, type(exc).__name__, frames, flush=True)
        sys.exit(1)
    finally:
        (c.target / "audit.json").write_text(json.dumps(c.diagnostics, ensure_ascii=False, indent=2), encoding="utf-8")
