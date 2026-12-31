#!/usr/bin/env python3
"""M204 · lose only task.assign while a transfer is selected in the background."""
from importlib.util import module_from_spec, spec_from_file_location
import json
from pathlib import Path
import select
import signal
import sys
import traceback
from uuid import UUID

sys.dont_write_bytecode = True
from android_resume_inflight import _relay

spec = spec_from_file_location("panel", Path(__file__).with_name("android-team-panel-rotate.py"))
panel = module_from_spec(spec)
spec.loader.exec_module(panel)
fixture, m, c, qa, rotation, require = panel.fixture, panel.m, panel.c, panel.qa, panel.rotation, panel.require
foreground = m.team.load("android-expense-access")
foreground.c, foreground.login, foreground.rotation, foreground.local = c, m.login, rotation, m.local
GRANT = "task.assign"
WARNING = "Datele s-au schimbat. Verifică responsabilul și sarcinile."
READ_ONLY = "Nu ai dreptul de a reatribui sarcinile."
TRANSFER = {"Alege alt responsabil", "Reatribuie selecția", "Preiau sarcinile bifate", "Reatribui sarcinile?"}


def select_transfer():
    c.sign_in("Evenimentele mele")
    m.open_team()
    m.open_member()
    m.press("Revocă accesul")
    spinner, current = panel.portrait()
    choice = panel.OWNER if current == panel.MEMBER else panel.MEMBER
    rotation.tap(spinner)
    option, _ = c.intents.wait_for(m.local, "CheckedTextView", choice)
    rotation.tap(option)
    rotation.tap(m.checked(m.TASK, False))
    panel.portrait(choice, "transfer-selected")
    return foreground.background()


def resume(listener, base, identity):
    foreground.resume(identity)
    # Forward only real reads. A transfer, removal or replay is never expected.
    for route, stage in (("/workspaces", "events"), ("/me", "account"), (base + "/bootstrap", "access"),
                         (base + "/members", "editor"), (base + "/members", "panel"), (base + "/tasks", "list")):
        require(select.select([listener], [], [], 10)[0], "Recitirea s-a oprit.")
        nodes = rotation.snapshot()
        require(nodes and not any(marker in n.get(key, "") for n in nodes
                for key in ("text", "content-desc", "hint", "state-description")
                for marker in ("@", m.TASK, panel.HEADING, "Sarcini active vizibile", *TRANSFER))
                and not any(n.get("class") in ("android.widget.CheckBox", "android.widget.Spinner",
                                               "android.widget.EditText") for n in nodes),
                "Date sau selecții vechi vizibile în timpul verificării.")
        qa.actions.exchange(listener, "GET", route.lstrip("/"), 200)
        c.note("return-read", resource=stage, status=200, selectionHidden=True)

    nodes = c.screen(panel.HEADING)
    labels = [n.get("text", "") for n in nodes]
    required = {panel.HEADING, c.TITLE, m.COLLEAGUE, "Sarcini active vizibile · 1", m.TASK, WARNING, READ_ONLY,
                "Sarcinile rămân în plan cu același responsabil.", "Retrage accesul", "Renunță"}
    require(rotation.activity() == identity and all(labels.count(label) == 1 for label in required)
            and not any(n.get("class") in ("android.widget.CheckBox", "android.widget.Spinner") or
                        n.get("checked") == "true" or n.get("checkable") == "true" or
                        any(n.get(key) in TRANSFER for key in ("text", "content-desc")) for n in nodes),
            "Lipsește avertizarea sau panoul permite încă transferul.")
    edge = 0
    for label in (m.TASK, READ_ONLY, WARNING):
        item, = [node for node in nodes if node.get("text") == label]
        x, y, right, bottom = panel.ui.bounds(item.attrib)
        require(item.get("class") == "android.widget.TextView" and item.get("clickable") != "true"
                and 0 <= x < right <= 500 and edge <= y < bottom <= m.HEIGHT - 30,
                "Rând activ, decupat sau suprapus în panoul fără transfer.")
        edge = bottom
    for label in ("Retrage accesul", "Renunță"):
        action = c.visible_control(nodes, label)
        require(action is not None, "Comanda de anulare sau retragere nu este vizibilă.")
        edge = m.target(action, label, edge)
    panel.capture("transfer-revoked", nodes)
    c.note("warning", taskVisible=True, checked=0, selector=False, transfer=False, withdrawalAvailable=True)
    qa.actions.quiet(listener)
    m.press("Renunță")
    editor = c.screen("Drepturi în echipă")
    require(any(n.get("text") == m.COLLEAGUE for n in editor) and
            not any(n.get("text") in (panel.HEADING, m.TASK, WARNING) for n in editor),
            "Anularea nu a readus editorul colegului.")
    qa.actions.quiet(listener)
    c.back()
    qa.actions.exchange(listener, "GET", (base + "/members").lstrip("/"), 200)
    data = c.screen("Membri")
    require(rotation.activity() == identity and {c.TITLE, "Proprietar", m.ROLE} <= {n.get("text") for n in data},
            "Echipa nu a putut fi redeschisă.")
    qa.actions.quiet(listener)
    c.note("cancelled", teamVisible=True, sameActivity=True, androidWrites=0)


def exercise(owner, owner_id, base, actor, viewer, port):
    require(panel.ui.display() == panel.BASE and panel.ui.SERIAL == m.local.SERIAL and panel.ui.PKG == m.local.PKG,
            "Profil localQa diferit de 500×1057.")
    root = qa.api._request(owner, base + "/bootstrap")["membership"]
    delegated, _ = fixture.invite(owner, base, actor, m.local.EMAIL, fixture.PARTNER)
    limited, _ = fixture.invite(owner, base, viewer, m.COLLEAGUE, "viewer")
    require("team.update_role" in root["capabilities"] and
            {"team.read", "team.remove", "task.read", "task.write", GRANT} <= set(delegated["capabilities"])
            and "task.read" in limited["capabilities"], "Drepturi inițiale insuficiente.")
    path, task = panel.create_task(owner, base, limited["id"])
    require(task["isPrivate"] is False, "Sarcina de control nu este publică.")
    route = base + "/members"
    partner, actor_id, _ = actor
    accounts = ((owner, owner_id, fixture.OWNER, "couple_owner", root),
                (partner, actor_id, m.local.EMAIL, fixture.PARTNER, delegated),
                (viewer[0], viewer[1], m.COLLEAGUE, "viewer", limited))

    def verify(phase, revoked):
        data = fixture.directory(owner, base, owner_id)
        visible = qa.api._request(partner, route)
        require(all(len(team["members"]) == 3 and not team["invitations"] for team in (data, visible)),
                "Echipă sau invitații schimbate.")
        versions = {}
        for client, uid, address, role, original in accounts:
            scope = qa.api._request(client, base + "/bootstrap")
            current = scope["membership"]
            grants = set(original["capabilities"]) - ({GRANT} if revoked and uid == actor_id else set())
            require(base == "/workspaces/" + scope["workspace"]["id"] and scope["workspace"]["status"] == "active"
                    and current["id"] == original["id"] and set(current["capabilities"]) == grants,
                    "Eveniment sau acces efectiv diferit.")
            version = fixture.check_member(data, uid, address, role, current)
            require(fixture.check_member(visible, uid, address, role, current) == version,
                    "Echipă diferită la coorganizator.")
            versions[uid] = version
            listing = qa.api._request(client, base + "/tasks")
            row, = listing["items"]
            detail = qa.api._request(client, path)
            require(not listing.get("nextCursor") and (client is not owner or detail == task) and
                    all(row[k] == detail[k] == task[k] for k in
                        ("id", "title", "version", "assigneeMembershipId", "status", "isPrivate")),
                    "Sarcina sau responsabilul s-a schimbat.")
        c.note("readback", phase=phase, members=3, actorVersion=versions[actor_id], actorTaskAssign=not revoked,
               actorTaskRead=True, actorTaskWrite=True, actorTeamRead=True, actorTeamRemove=True,
               taskVersion=task["version"], assigneeUnchanged=True)
        return versions

    initial = verify("initial", False)
    expected = {**initial, actor_id: initial[actor_id] + 1}
    with rotation.reverse(port):
        c.step("M204 · o sarcină bifată și alt responsabil, fără confirmare")
        identity = select_transfer()
        with _relay(c, qa) as listener:
            c.step("M204 · proprietarul retrage doar dreptul de atribuire")
            require(verify("stopped", False) == initial, "Selecția a modificat echipa.")
            changed = qa.api._request(owner, route + "/" + str(UUID(delegated["id"])), method="PATCH",
                                      csrf=qa.workspace.csrf(owner), body={"version": initial[actor_id],
                                      "capabilityOverrides": [{"capability": GRANT, "effect": "deny"}]})
            require(changed["id"] == delegated["id"] and changed["userId"] == actor_id
                    and changed["version"] == expected[actor_id] and verify("revoked", True) == expected,
                    "Retragerea dreptului nu a fost izolată.")
            qa.actions.quiet(listener)
            c.step("M204 · avertizare, sarcină vizibilă fără transfer și anulare")
            resume(listener, base, identity)
            require(verify("cancelled", True) == expected, "Apartenențe modificate după anulare.")
            qa.actions.quiet(listener)
        c.back()
        c.screen("Mai mult")
        c.click("Schimbă evenimentul")
        c.screen("Evenimentele mele")
        c.click("Deconectare")
        m.login.welcome()
        m.login.qa.no_saved_session()
        require(verify("logout", True) == expected, "Schimbare la deconectare.")
        c.note("verified-before-cleanup", members=3, permissionChanges=1, transfers=0, removals=0, logout=True)


if __name__ == "__main__":
    if len(sys.argv) != 2:
        sys.exit("android-team-transfer-revoke.py OUTPUT")
    c.target = Path(sys.argv[1])
    c.target.mkdir(mode=0o700, parents=True, exist_ok=False)
    signal.signal(signal.SIGTERM, lambda *_: sys.exit(143))
    fixture.exercise = exercise
    try:
        fixture.run()
        print("PASS M204 · drept de atribuire retras, selecție anulată, echipa și sarcina păstrate.")
    except (Exception, SystemExit, KeyboardInterrupt) as exc:
        frames = [(Path(f.filename).name, f.lineno) for f in traceback.extract_tb(exc.__traceback__)]
        c.note("failure", error=type(exc).__name__, frames=frames)
        print("FAIL M204", c.stage, type(exc).__name__, frames, flush=True)
        sys.exit(1)
    finally:
        (c.target / "audit.json").write_text(json.dumps(c.diagnostics, ensure_ascii=False, indent=2), encoding="utf-8")
