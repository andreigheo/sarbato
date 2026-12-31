#!/usr/bin/env python3
"""M204. HOME while confirming a private transfer. Remove only task.read_private before return."""
from importlib.util import module_from_spec, spec_from_file_location
import json
from pathlib import Path
import select
import signal
import sys
from time import monotonic
import traceback
from urllib.request import Request
from uuid import UUID, uuid4

sys.dont_write_bytecode = True
from android_resume_inflight import _relay

spec = spec_from_file_location("private_team", Path(__file__).with_name("android-team-private.py"))
private = module_from_spec(spec)
spec.loader.exec_module(private)
t, panel, m, c = private.fixture, private.panel, private.m, private.c
qa, rotation, require, local = t.qa, t.rotation, t.require, t.local
PUBLIC = "Verificare sunet"
GRANT = "task.read_private"
TRANSFER = "Reatribuie selecția"
CONFIRM = "Reatribui sarcinile?"


def create_control(owner, base, assignee):
    # A visible public task makes an empty or incomplete reload fail the test.
    request = Request(qa.api._BASE + base + "/tasks", method="POST",
                      data=json.dumps(dict(title=PUBLIC, isPrivate=False, assigneeMembershipId=assignee)).encode(),
                      headers={"Content-Type": "application/json", "Idempotency-Key": str(uuid4()),
                               "X-CSRF-Token": qa.workspace.csrf(owner)})
    with owner.open(request, timeout=16) as response:
        require(response.status == 201, "Crearea sarcinii publice a eșuat.")
        row = json.load(response)["data"]
    path = base + "/tasks/" + str(UUID(row["id"]))
    require(row["title"] == PUBLIC and row["isPrivate"] is False and row["assigneeMembershipId"] == assignee
            and row["status"] == "not_started" and qa.api._request(owner, path) == row,
            "Sarcina publică nu corespunde probei.")
    return path, row


def stopped(identity):
    state = local.shell("dumpsys", "activity", t.login.roles.ENTRY)
    return (b"Local Activity " + identity[1] + b" State:" in state
            and b"mStopped=true" in state and b"mResumed=false" in state)


def start_confirmation():
    c.sign_in("Evenimentele mele")
    m.open_team()
    m.open_member()
    m.press("Revocă accesul")
    nodes = c.screen("Sarcini active vizibile · 2")
    require({panel.HEADING, m.COLLEAGUE, c.TITLE, TRANSFER} <= {n.get("text") for n in nodes},
            "Alt panou de revocare.")
    _, recipient = panel.selector(nodes)
    boxes = [n for n in nodes if n.get("class") == "android.widget.CheckBox"]
    require(len(boxes) == 2 and {n.get("text") for n in boxes} == {private.LABEL, PUBLIC}
            and all(n.get("checked") == "false" for n in boxes), "Selecție inițială incorectă.")
    box, = [n for n in boxes if n.get("text") == private.LABEL]
    m.target(box, "private-task")
    rotation.tap(box)
    m.checked(PUBLIC, False)
    m.press(TRANSFER)
    nodes = c.screen(CONFIRM)
    require(any(n.get("text", "").startswith(f"{m.TASK} → {recipient}\n{private.WARNING}") for n in nodes)
            and any(n.get("resource-id") == "android:id/button1" and n.get("enabled") == "true"
                    and n.get("text", "").casefold() == "reatribuie" for n in nodes),
            "Sarcina privată nu a ajuns în confirmare.")
    # Do not save an image, UI hierarchy or the private title from this dialog.
    identity = rotation.activity()
    local.shell("input", "keyevent", "KEYCODE_HOME")
    deadline = monotonic() + 8
    while not stopped(identity):
        require(monotonic() < deadline, "Activitatea nu s-a oprit în fundal.")
        c.sleep(.2)
    c.note("home", stopped=True, privateSelected=True, warningVisibleBeforeHome=True, confirmed=False)
    return identity


def hidden(nodes):
    require(nodes and not any(marker.casefold() in n.get(key, "").casefold()
            for n in nodes for key in ("text", "content-desc", "hint", "state-description")
            for marker in (m.TASK, "· Privată", private.WARNING, CONFIRM)),
            "Datele private ori confirmarea veche au reapărut.")


def resume(listener, base, identity):
    require(stopped(identity), "Activitatea nu mai este în fundal după restrângerea accesului.")
    require(b"Status: ok" in local.shell("am", "start", "-W", *t.login.roles.LAUNCH)
            and rotation.activity() == identity, "Instanță diferită la revenire.")
    # Hold each real read until the visible tree has been checked. Unexpected methods,
    # including a replayed transfer or a revocation, are rejected before forwarding.
    for path, stage in (("/workspaces", "events"), ("/me", "account"), (base + "/bootstrap", "access"),
                        (base + "/members", "editor"), (base + "/members", "panel"), (base + "/tasks", "list")):
        c.note("await-return-read", resource=stage)
        require(select.select([listener], [], [], 9)[0], "Lipsește o recitire la revenire.")
        nodes = rotation.snapshot()
        hidden(nodes)
        require(not rotation.fields(nodes) and not any("@" in n.get(key, "") for n in nodes
                for key in ("text", "content-desc", "hint", "state-description")),
                "Formularul sau o adresă apare în timp ce accesul este reverificat.")
        require(not any(n.get("text") in (panel.HEADING, PUBLIC, TRANSFER, "Alege alt responsabil") or
                        "Sarcini active vizibile" in n.get("text", "") for n in nodes),
                "Panoul a fost afișat înainte de recitirea sarcinilor.")
        if stage == "events":
            require(any(n.get("text") == "Se încarcă evenimentele…" for n in nodes),
                    "Lipsește starea de reverificare.")
            panel.capture("private-return-pending", nodes)
        qa.actions.exchange(listener, "GET", path.lstrip("/"), 200)
        c.note("return-read", resource=stage, privateHidden=True, status=200)

    nodes = c.screen("Sarcini active vizibile · 1")
    hidden(nodes)
    require(rotation.activity() == identity and {panel.HEADING, c.TITLE, m.COLLEAGUE, TRANSFER,
            "Datele s-au schimbat. Verifică responsabilul și sarcinile."} <= {n.get("text") for n in nodes}
            and [n.get("text") for n in nodes if n.get("class") == "android.widget.CheckBox"] == [PUBLIC],
            "Panoul nu a eliminat doar sarcina privată și selecția veche.")
    m.checked(PUBLIC, False)
    panel.capture("private-return-filtered", nodes)
    qa.actions.quiet(listener)
    m.press(TRANSFER)
    hidden(c.screen("Alege cel puțin o sarcină."))
    m.checked(PUBLIC, False)
    qa.actions.quiet(listener)
    m.press("Renunță")
    hidden(c.screen("Drepturi în echipă"))
    c.back()
    qa.actions.exchange(listener, "GET", (base + "/members").lstrip("/"), 200)
    nodes = c.screen("Membri")
    hidden(nodes)
    require({c.TITLE, "Proprietar", m.ROLE} <= {n.get("text") for n in nodes}, "Echipa nu a revenit.")
    qa.actions.quiet(listener)
    c.note("return", sameInstance=True, visibleTasks=1, selected=0, transfers=0, revocations=0)


def exercise(owner, owner_id, base, actor, viewer, port):
    require(panel.ui.display() == panel.BASE and panel.ui.SERIAL == local.SERIAL and panel.ui.PKG == local.PKG,
            "Profil M204 incorect.")
    partner, actor_id, _ = actor
    colleague, viewer_id, _ = viewer
    delegated, _ = t.invite(owner, base, actor, local.EMAIL, t.PARTNER)
    limited, _ = t.invite(owner, base, viewer, m.COLLEAGUE, "viewer")
    require({GRANT, "team.read", "team.remove", "task.read", "task.write", "task.assign"}
            <= set(delegated["capabilities"]) and "task.read" in limited["capabilities"]
            and GRANT not in limited["capabilities"] and len({owner_id, actor_id, viewer_id}) == 3,
            "Rolurile de autor, coorganizator și responsabil nu sunt distincte.")
    root = qa.api._request(owner, base + "/bootstrap")["membership"]
    require("team.update_role" in root["capabilities"], "Proprietarul nu poate modifica drepturile.")
    secret_path, secret = private.create_private(owner, base, limited["id"])
    public_path, public = create_control(owner, base, limited["id"])
    require(secret_path != public_path, "Cele două sarcini coincid.")
    accounts = ((owner, owner_id, t.OWNER, "couple_owner", root),
                (partner, actor_id, local.EMAIL, t.PARTNER, delegated),
                (colleague, viewer_id, m.COLLEAGUE, "viewer", limited))

    def verify(stage, denied):
        data = t.directory(owner, base, owner_id)
        require(len(data["members"]) == 3 and not data["invitations"], "Echipa s-a schimbat.")
        versions = {}
        for client, uid, address, role, original in accounts:
            restricted = denied and uid == actor_id
            active = qa.api._request(client, base + "/bootstrap")["membership"]
            expected = set(original["capabilities"]) - ({GRANT} if restricted else set())
            require(active["id"] == original["id"] and set(active["capabilities"]) == expected,
                    "Au fost schimbate alte drepturi.")
            versions[uid] = t.check_member(data, uid, address, role, active)
            page = qa.api._request(client, base + "/tasks")
            expected_rows = [(public_path, public)] if restricted else [(public_path, public), (secret_path, secret)]
            require(len(page["items"]) == len(expected_rows) and not page.get("nextCursor"),
                    "Vizibilitate greșită în lista sarcinilor.")
            for route, row in expected_rows:
                listed, = [item for item in page["items"] if item["id"] == row["id"]]
                detail = qa.api._request(client, route)
                require(all(listed[k] == detail[k] == row[k] for k in
                            ("id", "title", "isPrivate", "status", "version", "assigneeMembershipId"))
                        and (client is not owner or detail == row), "Sarcină modificată ori reatribuită.")
            if restricted:
                require(m.TASK not in json.dumps(page), "Titlu privat în lista restrânsă.")
                with partner.open(Request(qa.api._BASE + secret_path), timeout=12) as response:
                    problem = json.load(response)
                    require(response.status == 404 and problem.get("code") == "NOT_FOUND"
                            and "data" not in problem and m.TASK not in json.dumps(problem),
                            "Detaliul privat nu a fost blocat.")
        c.note("readback", phase=stage, members=3, actorPrivateDetail=404 if denied else 200,
               publicVisible=True, ownerAndAssigneePrivate=True, unchangedTasks=2, actorVersion=versions[actor_id])
        return versions

    initial = verify("initial", False)
    expected = {**initial, actor_id: initial[actor_id] + 1}
    with rotation.reverse(port):
        c.step("M204 · HOME din confirmarea unei sarcini private, fără trimitere")
        identity = start_confirmation()
        with _relay(c, qa) as listener:
            c.step("M204 · proprietarul retrage doar accesul la sarcinile private")
            require(stopped(identity) and verify("stopped", False) == initial, "Stare modificată înainte de retragere.")
            updated = qa.api._request(owner, base + "/members/" + str(UUID(delegated["id"])), method="PATCH",
                                      csrf=qa.workspace.csrf(owner), body={"version": initial[actor_id],
                                      "capabilityOverrides": [{"capability": GRANT, "effect": "deny"}]})
            require(updated["id"] == delegated["id"] and updated["userId"] == actor_id
                    and updated["role"] == t.PARTNER and updated["version"] == expected[actor_id]
                    and set(updated["capabilities"]) == set(delegated["capabilities"]) - {GRANT}
                    and verify("denied", True) == expected, "Restrângerea dreptului nu a fost izolată.")
            qa.actions.quiet(listener)
            c.step("M204 · revenire, verificare în timpul citirilor și listă filtrată")
            resume(listener, base, identity)
            require(verify("returned", True) == expected, "Modificări după revenire.")
            qa.actions.quiet(listener)
        c.back()
        c.screen("Mai mult")
        c.click("Schimbă evenimentul")
        c.screen("Evenimentele mele")
        c.click("Deconectare")
        t.login.welcome()
        t.login.qa.no_saved_session()
        require(verify("logout", True) == expected, "Starea s-a schimbat la deconectare.")
        c.note("verified-before-cleanup", memberships=3, permissionChanges=1, transfers=0, logout=True)


if __name__ == "__main__":
    if len(sys.argv) != 2:
        sys.exit("android-team-private-return.py OUTPUT")
    c.target = Path(sys.argv[1])
    c.target.mkdir(mode=0o700, parents=True, exist_ok=False)
    signal.signal(signal.SIGTERM, lambda *_: sys.exit(143))
    # Reuse the isolated three-account setup and its scoped synthetic cleanup.
    t.exercise = exercise
    try:
        t.run()
        print("PASS M204 · drept privat retras în fundal, sarcină publică vizibilă și responsabili păstrați.")
    except (Exception, SystemExit, KeyboardInterrupt) as exc:
        frames = [(Path(f.filename).name, f.lineno) for f in traceback.extract_tb(exc.__traceback__)]
        c.note("failure", error=type(exc).__name__, frames=frames)
        print("FAIL M204", c.stage, type(exc).__name__, frames, flush=True)
        sys.exit(1)
    finally:
        (c.target / "audit.json").write_text(json.dumps(c.diagnostics, ensure_ascii=False, indent=2), encoding="utf-8")
