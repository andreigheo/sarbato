#!/usr/bin/env python3
"""M204 · android-team-private.py OUTPUT · transfer between two limited accounts."""
from importlib.util import module_from_spec, spec_from_file_location
import json
from pathlib import Path
import secrets
import signal
import sys
import traceback
from urllib.request import Request
from uuid import UUID, uuid4

sys.dont_write_bytecode = True
spec = spec_from_file_location("team_panel", Path(__file__).with_name("android-team-panel-rotate.py"))
panel = module_from_spec(spec)
spec.loader.exec_module(panel)
fixture, m, c, qa, rotation, require = panel.fixture, panel.m, panel.c, panel.qa, panel.rotation, panel.require
# Run Android as the owner. Use the rotation fixture's third synthetic address for
# a family collaborator. A co-organizer could already read all private tasks.
RECIPIENT, CHOICE = fixture.OWNER, panel.OWNER
FAMILY = "family_collaborator"
LABEL = m.TASK + " · Privată"
WARNING = "Noul responsabil va putea vedea și sarcinile private selectate (1)."


def create_private(owner, base, member):
    require(not qa.api._request(owner, base + "/tasks")["items"], "Conferința are deja sarcini.")
    req = Request(qa.api._BASE + base + "/tasks", method="POST",
                  data=json.dumps(dict(title=m.TASK, assigneeMembershipId=member, isPrivate=True)).encode(),
                  headers={"Content-Type": "application/json", "Idempotency-Key": str(uuid4()),
                           "X-CSRF-Token": qa.workspace.csrf(owner)})
    with owner.open(req, timeout=16) as response:
        require(response.status == 201, "Crearea sarcinii private a eșuat.")
        path = base + "/tasks/" + str(UUID(json.load(response)["data"]["id"]))
    task = qa.api._request(owner, path)
    require(task["isPrivate"] is True and task["title"] == m.TASK and task["assigneeMembershipId"] == member
            and task["status"] not in ("completed", "archived"), "Sarcină privată incorectă.")
    return path, task


def access(client, base, path, task, visible):
    listing = qa.api._request(client, base + "/tasks")
    require(not listing.get("nextCursor"), "Lista conține pagini neașteptate.")
    if visible:
        listed, = listing["items"]
        detail = qa.api._request(client, path)
        require(all(row[key] == task[key] for row in (listed, detail)
                    for key in ("id", "title", "isPrivate", "version", "status", "assigneeMembershipId")),
                "Sarcina privată nu este accesibilă responsabilului în listă și detaliu.")
    else:
        require(listing["items"] == [], "Sarcina privată este încă vizibilă în listă.")
        with client.open(Request(qa.api._BASE + path), timeout=12) as response:
            problem = json.load(response)
            require(response.status == 404 and problem.get("code") == "NOT_FOUND" and "data" not in problem
                    and m.TASK not in json.dumps(problem), "Detaliul sarcinii private nu este protejat.")


def review(selected):
    nodes = c.screen(panel.HEADING)
    require({c.TITLE, m.COLLEAGUE, "Sarcini active vizibile · 1", "Alege alt responsabil"} <=
            {n.get("text") for n in nodes}, "Altă echipă sau alt număr de sarcini.")
    spinner, value = panel.selector(nodes)
    require(value == (CHOICE if selected else panel.MEMBER), "Responsabil neașteptat în panou.")
    box, = [n for n in nodes if n.get("class") == "android.widget.CheckBox"]
    require(box.get("text") == LABEL and box.get("checkable") == "true"
            and box.get("checked") == str(selected).lower(), "Eticheta privată sau selecția este incorectă.")
    edge = m.target(spinner, "assignee")
    edge = m.target(box, "private-task", edge)
    for label in ("Reatribuie selecția", "Retrage accesul", "Renunță"):
        node = c.visible_control(nodes, label)
        require(node is not None, "Comanda din panou nu este vizibilă.")
        edge = m.target(node, label, edge)
    return nodes, spinner


def summary():
    m.press("Reatribuie selecția")
    nodes = c.screen("Reatribui sarcinile?")
    require(any(n.get("text", "").splitlines() == [
        f"{m.TASK} → {CHOICE}", WARNING,
        "Accesul rămâne activ până la retragerea explicită. Noul responsabil poate primi o notificare."
    ] for n in nodes), "Rezumatul nu identifică responsabilul și expunerea sarcinii private.")
    return nodes


def transfer(owner, base, accounts, directory):
    source, destination = accounts
    before, _ = fixture.invite(owner, base, *source)
    after, _ = fixture.invite(owner, base, *destination)
    require(all("task.read" in row["capabilities"] and "task.read_private" not in row["capabilities"]
                for row in (before, after)) and before["id"] != after["id"], "Responsabili fără limitare reală.")
    path, original = create_private(owner, base, before["id"])

    def readback(phase, moved=False):
        data = directory()
        require(len(data["members"]) == 3 and not data["invitations"], "Echipa s-a schimbat.")
        for ((client, uid, _), address, role), scoped in zip(accounts, (before, after)):
            fixture.check_member(data, uid, address, role, scoped)
            current = qa.api._request(client, base + "/bootstrap")["membership"]
            require(current["id"] == scoped["id"] and current["roleTemplate"] == role
                    and set(current["capabilities"]) == set(scoped["capabilities"]), "Accesul s-a schimbat.")
        task = qa.api._request(owner, path)
        expected = dict(original, assigneeMembershipId=after["id"], version=original["version"] + 1,
                        assigneeName=task["assigneeName"], updatedAt=task["updatedAt"]) if moved else original
        require(task == expected, "Sarcina a fost modificată prematur, parțial sau de mai multe ori.")
        access(source[0][0], base, path, task, not moved)
        access(destination[0][0], base, path, task, moved)
        c.note("private-access", phase=phase, sourceDetail=404 if moved else 200, recipientDetail=200 if moved else 404,
               sourceListed=not moved, recipientListed=moved, private=True, versionDelta=int(moved))
        return {r["id"]: r["version"] for r in data["members"]}

    baseline = readback("initial")
    c.step("M204 · selectarea explicită a noului responsabil")
    c.sign_in(expected="Evenimentele mele")
    m.open_team()
    m.open_member()
    m.press("Revocă accesul")
    _, spinner = review(False)
    rotation.tap(spinner)
    option, _ = c.intents.wait_for(m.local, "CheckedTextView", CHOICE)
    rotation.tap(option)
    rotation.tap(m.checked(LABEL, False))
    panel.capture("private", review(True)[0])
    c.step("M204 · avertizare pentru o sarcină privată și anulare fără transfer")
    panel.capture("private-confirm", summary())
    c.dialog_button("Anulează")
    panel.capture("private-cancelled", review(True)[0])
    require(readback("cancelled") == baseline, "Anularea a schimbat o apartenență.")
    c.step("M204 · confirmarea transferului și verificarea accesului ambilor colegi")
    summary()
    c.dialog_button("Reatribuie")
    nodes = c.screen("Sarcini active vizibile · 0")
    require(m.COLLEAGUE in {n.get("text") for n in nodes} and not any(
        m.TASK in n.get("text", "") or n.get("text") == "Reatribuie selecția" for n in nodes),
        "Sarcina apare în continuare în panoul fostului responsabil.")
    panel.capture("private-moved", nodes)
    require(readback("confirmed", True) == baseline, "Reatribuirea a schimbat o apartenență.")
    m.press("Renunță")
    c.screen("Drepturi în echipă")
    c.back()
    c.screen("Membri")
    c.back()
    c.screen("Mai mult")
    c.click("Schimbă evenimentul")
    c.screen("Evenimentele mele")
    c.click("Deconectare")
    m.login.welcome()
    m.login.qa.no_saved_session()
    require(readback("logged-out", True) == baseline, "Acces modificat la deconectare.")
    c.note("verified-before-cleanup", members=3, permissionsUnchanged=True, logout=True)


def exercise(owner, viewer, user, initial, *, race=False):
    require(not race and panel.ui.display() == panel.BASE and panel.ui.SERIAL == m.local.SERIAL
            and panel.ui.PKG == m.local.PKG, "Profil M204 incorect.")
    c.step("M204 · conferință nouă și doi colegi cu acces limitat")
    owner_id = qa.api._request(owner, "/me")["user"]["id"]
    base = "/workspaces/" + m.team.studio.create_workspace(owner)

    def directory():
        data = qa.api._request(owner, base + "/members")
        root, = [r for r in data["members"] if r["role"] == "couple_owner"]
        require(root["userId"] == owner_id and root["email"] == m.local.EMAIL and root["status"] == "active"
                and {"team.invite", "team.remove", "task.read", "task.write", "task.assign"} <= set(root["capabilities"]),
                "Proprietarul nu este confirmat.")
        return data

    data = directory()
    require(len(data["members"]) == 1 and not data["invitations"], "Echipă inițială neașteptată.")
    with qa.new_account(RECIPIENT, "Test9" + secrets.token_hex(16)) as family:
        require(len({owner_id, user, family[1]}) == 3, "Conturile de probă coincid.")
        accounts = (((viewer, user, initial), m.COLLEAGUE, "viewer"), (family, RECIPIENT, FAMILY))
        try:
            transfer(owner, base, accounts, directory)
        finally:
            failed = sys.exc_info()[0] is not None
            try:
                # Only this run's two new invitations or memberships. Never touch other events.
                data = directory()
                for (_, uid, _), address, role in accounts:
                    for row in data["invitations"]:
                        if (row["email"] == address and row["role"] == role and row["status"] == "pending"
                                and base == "/workspaces/" + row["workspaceId"]):
                            qa.api._request(owner, base + "/team-invitations/" + str(UUID(row["id"])),
                                            method="DELETE", expected=204, csrf=qa.workspace.csrf(owner))
                    for row in data["members"]:
                        if (row["userId"] == uid and row["email"] == address and row["role"] == role
                                and row["status"] == "active"):
                            qa.api._request(owner, base + "/members/" + str(UUID(row["id"])),
                                            method="DELETE", expected=204, csrf=qa.workspace.csrf(owner))
                restored = directory()
                require(len(restored["members"]) == 1 and not restored["invitations"], "Echipă necurățată.")
                c.note("fixture-cleanup", ownerOnly=True)
            except (Exception, SystemExit) as exc:
                c.note("cleanup-not-confirmed", error=type(exc).__name__)
                if not failed:
                    raise


if __name__ == "__main__":
    if len(sys.argv) != 2:
        sys.exit("android-team-private.py OUTPUT")
    c.target = Path(sys.argv[1])
    c.target.mkdir(mode=0o700, parents=True, exist_ok=False)
    signal.signal(signal.SIGTERM, lambda *_: sys.exit(143))
    try:
        require(not qa.private_env() and qa.actions.rotation is rotation and m.HEIGHT == 1057,
                "Este necesar profilul local cu Mailpit.")
        info = m.local.mail("info")
        require(isinstance(info, dict) and info and not any(info.get(k) for k in
                ("RelayEnabled", "SMTPRelayEnabled", "SMTPForwardEnabled", "ForwardEnabled")),
                "Livrarea exclusiv prin Mailpit local nu este confirmată.")
        m.exercise = exercise
        m.run()
        print("PASS M204 · avertizare, anulare, transfer privat și recitire în ambele roluri.")
    except (Exception, SystemExit, KeyboardInterrupt) as exc:
        frames = [(Path(f.filename).name, f.lineno) for f in traceback.extract_tb(exc.__traceback__)]
        c.note("failure", error=type(exc).__name__, frames=frames)
        print("FAIL M204", c.stage, type(exc).__name__, frames, flush=True)
        sys.exit(1)
    finally:
        (c.target / "audit.json").write_text(json.dumps(c.diagnostics, ensure_ascii=False, indent=2), encoding="utf-8")
