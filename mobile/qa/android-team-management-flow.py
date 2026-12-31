#!/usr/bin/env python3
"""M202–204. Native organizer, synthetic colleague, isolated Nest and local Mailpit only."""
from importlib.util import module_from_spec, spec_from_file_location
import json
import os
from pathlib import Path
import re
import secrets
import signal
import sys
import traceback
from urllib.request import Request
from uuid import UUID, uuid4

sys.dont_write_bytecode = True
spec = spec_from_file_location("team_management", Path(__file__).with_name("android-team-flow.py"))
team = module_from_spec(spec)
spec.loader.exec_module(team)
c, qa, login, local, rotation, require = team.c, team.qa, team.login, team.local, team.rotation, team.require
HEIGHT = 1057
COLLEAGUE = "coleg" + secrets.token_hex(5) + "@qa.test"
TASK = "PregatireSala"
REVISED = "PregatireSalaRevizuita"
ROLE = "Vizualizator"
ALLOW = "Editezi sarcini"
READ = "Vezi lista"
KEEP = "Păstrează excepțiile existente"


def capture(label):
    # The only addresses allowed in evidence are the two generated for this run.
    synthetic = re.compile(r"(?<![\w.+%-])(?:" + "|".join(map(re.escape, (local.EMAIL, COLLEAGUE))) + r")(?![\w.-])")
    nodes = rotation.snapshot()
    require(nodes and not any(marker in synthetic.sub("", n.get(key, "")) for n in nodes
                              for key in ("text", "content-desc", "hint") for marker in ("@", "token=", "://")),
            "Captură oprită din cauza unei adrese necunoscute sau a unui link.")
    c.capture(label, HEIGHT)


def target(node, label, edge=0):
    x, y, right, bottom = map(int, re.findall(r"-?\d+", node.get("bounds")))
    c.note("team-target", control=label, bounds=[x, y, right, bottom])
    require(node.get("enabled") == node.get("clickable") == "true" and min(right-x, bottom-y) >= 60
            and 0 <= x < right <= 500 and edge <= y < bottom <= HEIGHT - 30,
            "Comandă decupată, suprapusă sau sub 48 dp.")
    return bottom


def press(label):
    node = c.controls(label)
    target(node, label)
    rotation.tap(node)


def row_for(label, name):
    # A short caption is not the touch target. Measure the actual tappable row.
    row, = [node for node in c.screen(label) if node.get("clickable") == "true"
            and any(child.get("text") == label for child in node.iter("node"))]
    target(row, name)
    return row


def open_team(restart=False):
    if restart:
        login.stop_localqa()
        c.launch()
        rotation.tap(login.welcome())
        c.screen("Evenimentele mele")
    rotation.tap(row_for(c.TITLE, "event"))
    c.screen("PLANUL TĂU")
    c.click("Mai mult")
    c.screen("Mai mult")
    c.click("Echipă")
    c.screen("Echipă")
    c.screen("Membri")


def open_member():
    rotation.tap(row_for(ROLE, "viewer"))
    nodes = c.screen("Drepturi în echipă")
    require(any(n.get("text") == COLLEAGUE for n in nodes), "Alt membru în editor.")


def checked(label, state):
    field = c.controls(label)
    target(field, label)
    require(field.get("checkable") == "true" and field.get("checked") == str(state).lower(),
            "Opțiunea nu are starea cerută.")
    return field


def selected_role(value=ROLE):
    nodes = rotation.snapshot()
    selector, = [n for n in nodes if n.get("class") == "android.widget.Spinner"]
    target(selector, "role" if value == ROLE else "assignee")
    require(any(n.get("text") == value for n in selector.iter("node")), "Rol sau responsabil selectat greșit.")


def group(name, summary, opening=True):
    action = "Extinde" if opening else "Restrânge"
    row, = [n for n in rotation.snapshot() if n.get("content-desc") == f"{name} · {summary} · {action}"]
    target(row, name)
    rotation.tap(row)


def forbidden(viewer, path):
    with viewer.open(Request(qa.api._BASE + path), timeout=12) as response:
        payload = json.load(response)
        require(response.status == 403 and payload.get("code") == "FORBIDDEN" and "data" not in payload,
                "Resursa nu a fost blocată după retragerea accesului.")


def invite(owner, viewer, base, initial):
    c.step("M202 · invitație a unui singur coleg de test")
    press("Invită un coleg")
    form = c.screen("Invită un coleg")
    field, = rotation.fields(form)
    role, = [node for node in form if node.get("class") == "android.widget.Spinner"]
    action = c.visible_control(form, "Verifică accesul")
    require(action is not None, "M202 — verificarea nu se vede la deschidere.")
    edge = 0
    for label, node in (("email", field), ("role", role), ("verify", action)):
        edge = target(node, label, edge)
    capture("M202-empty")
    c.fill("Email", COLLEAGUE)
    selected_role()
    capture("M202")
    press("Verifică accesul")
    c.screen("Permisiuni")
    group("Plan", "Doar citire")
    rotation.tap(checked(ALLOW, False))
    checked(ALLOW, True)
    group("Plan", "Editare", False)
    capture("M203-invite")
    press("Trimite invitația")
    nodes = c.screen("Trimite invitația")
    require(any(COLLEAGUE in n.get("text", "") and "Permite · " + ALLOW in n.get("text", "")
                for n in nodes), "Rezumat incorect la invitare.")
    c.dialog_button("Anulează")
    require(not qa.api._request(owner, base + "/members")["invitations"] and qa.inbox(COLLEAGUE) == initial,
            "Anularea a creat o invitație.")
    press("Trimite invitația")
    c.dialog_button("Trimite invitația")
    c.screen("Echipă")
    c.screen("Invitații în așteptare")
    pending = qa.api._request(owner, base + "/members")
    row, = pending["invitations"]
    require(len(pending["members"]) == 1 and row["email"] == COLLEAGUE and row["status"] == "pending"
            and row["role"] == "viewer" and row["workspaceId"] == base.split("/")[-1]
            and not qa.api._request(viewer, "/workspaces"), "Acces înainte de acceptare sau invitație incorectă.")
    # The private API guard enforces SMTP 127.0.0.1:1025. Resolve only the
    # newly delivered message, never a browser URL or command-line argument.
    subject = "Invitație în " + c.TITLE
    current = qa.actions.wait_delivery(initial, subject, inbox=lambda: qa.inbox(COLLEAGUE))
    mail = qa.message(COLLEAGUE, (current.keys() - initial.keys()).pop(), subject)
    tokens = re.findall(r"(?<!\S)http://127\.0\.0\.1:3000/invitation\?token=([A-Za-z0-9_-]{43})(?=\s|$)", mail)
    require(len(tokens) == 1, "Invitația locală nu este unică.")
    accepted = qa.api._request(viewer, "/team-invitations/" + tokens.pop() + "/accept",
                               method="POST", expected=201, csrf=qa.workspace.csrf(viewer))
    require(base == "/workspaces/" + accepted["workspaceId"], "Alt eveniment după acceptare.")
    return str(UUID(accepted["membershipId"]))


def effective(owner, viewer, base, membership, user, changed=False):
    data = qa.api._request(owner, base + "/members")
    member, = [m for m in data["members"] if m["userId"] == user]
    scoped = qa.api._request(viewer, base + "/bootstrap")["membership"]
    grants = set(scoped["capabilities"])
    require(len(data["members"]) == 2 and not data["invitations"] and member["email"] == COLLEAGUE
            and member["id"] == scoped["id"] == membership and member["role"] == scoped["roleTemplate"] == "viewer"
            and member["status"] == "active" and grants == set(member["capabilities"])
            and {"workspace.read", "task.read"} <= grants
            and not grants.intersection({"team.invite", "team.update_role", "team.remove", "guest.write"})
            and ("task.write" in grants) != changed and ("guest.read" in grants) != changed,
            "Drepturi efective diferite pentru coleg.")
    if changed:
        forbidden(viewer, base + "/guests")
    else:
        require(not qa.api._request(viewer, base + "/guests")["items"], "Listă de participanți neașteptată.")
    return member["version"], grants


def edit_permissions(owner, viewer, base, membership, user):
    c.step("M203 · înlocuirea excepțiilor și recitire în ambele roluri")
    first = effective(owner, viewer, base, membership, user)
    open_team(restart=True)
    open_member()
    selected_role()
    press("Verifică accesul")
    c.screen("Permisiuni")
    group("Plan", "Editare")
    override, = [n for n in rotation.snapshot() if n.get("text") == ALLOW]
    require(override.get("enabled") == "false" and override.get("checked") == "true",
            "Excepția existentă nu este vizibilă.")
    rotation.tap(checked(KEEP, True))
    checked(ALLOW, False)
    group("Plan", "Doar citire", False)
    capture("M203")
    group("Participanți", "Doar citire")
    rotation.tap(checked(READ, True))
    checked(READ, False)
    press("Salvează drepturile")
    nodes = c.screen("Salvează drepturile")
    require(any("Toate excepțiile anterioare" in n.get("text", "") and "Retrage · " + READ in n.get("text", "")
                for n in nodes), "Rezumat incomplet pentru înlocuirea excepțiilor.")
    c.dialog_button("Anulează")
    require(effective(owner, viewer, base, membership, user) == first, "Anularea a modificat accesul.")
    press("Salvează drepturile")
    c.dialog_button("Salvează drepturile")
    c.screen("Echipă")
    c.screen(ROLE)
    saved = effective(owner, viewer, base, membership, user, changed=True)
    require(saved == (first[0] + 1, first[1] - {"task.write", "guest.read"}),
            "Alte drepturi au fost modificate sau modificarea este duplicată.")
    return saved


def stale_removal(owner, viewer, user, base, membership, saved, path, task):
    c.step("M204 · sarcină redenumită în timpul confirmării retragerii")
    checked(TASK, False)
    press("Retrage accesul")
    nodes = c.screen("Anulează", "Button")
    require(any(all(part in n.get("text", "") for part in
                    (COLLEAGUE, c.TITLE, "Sarcini active vizibile care rămân atribuite · 1")) for n in nodes),
            "Lipsește avertizarea pentru sarcina rămasă la coleg.")
    before = qa.api._request(owner, path)
    require(path == base + "/tasks/" + str(UUID(before["id"])) and before["id"] == task["id"]
            and before["version"] == task["version"] and before["assigneeMembershipId"] == membership
            and before["title"] == TASK and before["status"] == "not_started",
            "Sarcina de test nu mai corespunde confirmării.")
    request = Request(qa.api._BASE + path, method="PATCH", data=json.dumps({"title": REVISED}).encode(),
                      headers={"Content-Type": "application/json", "If-Match": str(before["version"]),
                               "X-CSRF-Token": qa.workspace.csrf(owner)})
    with owner.open(request, timeout=16) as response:
        require(response.status == 200, "Redenumirea sarcinii nu a fost confirmată.")
        changed = json.load(response)["data"]
    require(changed == dict(before, title=REVISED, version=before["version"] + 1, updatedAt=changed["updatedAt"])
            and qa.api._request(owner, path) == changed, "Au fost schimbate și alte date ale sarcinii.")
    c.dialog_button("Retrage")
    c.screen("Sarcinile s-au schimbat")
    capture("M204-conflict")
    require(effective(owner, viewer, base, membership, user, changed=True) == saved
            and qa.api._request(owner, path) == changed,
            "Confirmarea veche a modificat accesul sau repartizarea.")
    c.dialog_button("Verifică")
    checked(REVISED, False)
    c.screen("Sarcini active vizibile · 1")
    self_transfer()
    require(not any(n.get("text") == TASK for n in rotation.snapshot()), "Titlul anterior a rămas în listă.")
    capture("M204-reloaded")
    c.note("conflict", renamed=1, reassigned=0, revoked=False)
    return changed


def self_transfer():
    nodes = rotation.snapshot()
    require(not any(n.get("class") == "android.widget.Spinner" for n in nodes),
            "Selector redundant când utilizatorul este singurul responsabil eligibil.")
    transfer = c.visible_control(nodes, "Preiau sarcinile bifate")
    require(transfer is not None, "Lipsește acțiunea de preluare directă.")
    target(transfer, "self-transfer")


def removal_panel():
    nodes = c.screen("Retragi accesul?")
    texts = {n.get("text") for n in nodes}
    require({c.TITLE, COLLEAGUE, "Sarcini active vizibile · 1"} <= texts,
            "Panoul de retragere nu identifică membrul, evenimentul și sarcinile.")
    heading, = [n for n in nodes if n.get("text") == "Retragi accesul?"]
    top = int(re.findall(r"-?\d+", heading.get("bounds"))[1])
    require(535 <= top <= 675, "Întrebarea nu apare în panoul de jos.")
    edge = top
    for label in ("Preiau sarcinile bifate", "Retrage accesul", "Renunță"):
        node = c.visible_control(nodes, label)
        require(node is not None, f"Comanda {label} lipsește din panou.")
        edge = target(node, label, edge)
    require(edge >= 900, "Acțiunile nu sunt ancorate jos.")
    self_transfer()


def reassign(owner, base, membership, owner_member, *, race=None):
    c.step("M204 · reatribuire explicită înainte de revocare")
    request = Request(qa.api._BASE + base + "/tasks", method="POST",
                      data=json.dumps(dict(title=TASK, assigneeMembershipId=membership)).encode(),
                      headers={"Content-Type": "application/json", "Idempotency-Key": str(uuid4()),
                               "X-CSRF-Token": qa.workspace.csrf(owner)})
    with owner.open(request, timeout=16) as response:
        require(response.status == 201, "Crearea sarcinii de test a eșuat.")
        task = json.load(response)["data"]
    path = base + "/tasks/" + str(UUID(task["id"]))
    require(task["assigneeMembershipId"] == membership, "Responsabil neașteptat.")
    open_member()
    press("Revocă accesul")
    removal_panel()
    if race is not None:
        viewer, user, saved = race
        task = stale_removal(owner, viewer, user, base, membership, saved, path, task)
    else:
        press("Preiau sarcinile bifate")
        c.screen("Alege cel puțin o sarcină.")
        press("Renunță")
        c.screen("Drepturi în echipă")
        press("Revocă accesul")
        removal_panel()
        c.back()
        c.screen("Drepturi în echipă")
        require(qa.api._request(owner, path) == task, "Renunțarea a modificat sarcina.")
        press("Revocă accesul")
        removal_panel()
    rotation.tap(checked(task["title"], False))
    checked(task["title"], True)
    capture("M204")
    press("Preiau sarcinile bifate")
    summary = c.screen("Reatribui sarcinile?")
    require(any(n.get("text", "").startswith(task["title"] + " → Test Mobil (tu)\n") for n in summary),
            "Confirmarea nu identifică responsabilul sau sarcina.")
    c.dialog_button("Anulează")
    removal_panel()
    checked(task["title"], True)
    require(qa.api._request(owner, path)["assigneeMembershipId"] == membership, "Reatribuire după anulare.")
    press("Preiau sarcinile bifate")
    c.dialog_button("Reatribuie")
    c.screen("Sarcini active vizibile · 0")
    updated = qa.api._request(owner, path)
    require(updated["assigneeMembershipId"] == owner_member and updated["version"] == task["version"] + 1
            and updated["title"] == task["title"],
            "Sarcina nu a fost transferată proprietarului o singură dată.")
    return path, updated["version"]


def exercise(owner, viewer, user, initial, *, race=False):
    base = "/workspaces/" + team.studio.create_workspace(owner)
    owner_grants = qa.api._request(owner, base + "/bootstrap")["membership"]
    require({"team.invite", "team.update_role", "team.remove", "task.read", "task.write", "task.assign",
             "guest.read"} <= set(owner_grants["capabilities"]), "Lipsesc permisiuni de administrare.")
    c.sign_in(c.TITLE)
    open_team()
    membership = invite(owner, viewer, base, initial)
    saved = edit_permissions(owner, viewer, base, membership, user)
    path, version = reassign(owner, base, membership, owner_grants["id"],
                             race=(viewer, user, saved) if race else None)
    press("Retrage accesul")
    nodes = c.screen("Anulează", "Button")
    require(any(COLLEAGUE in n.get("text", "") and c.TITLE in n.get("text", "") for n in nodes),
            "Revocarea nu identifică persoana și evenimentul.")
    capture("M204-confirm")
    c.dialog_button("Anulează")
    require(effective(owner, viewer, base, membership, user, changed=True) == saved,
            "Acces pierdut înainte de retragerea explicită.")
    listed, = qa.api._request(viewer, base + "/tasks")["items"]
    detail = qa.api._request(viewer, path)
    require(all(path == base + "/tasks/" + item["id"] and item["version"] == version
                and item["assigneeMembershipId"] == owner_grants["id"] for item in (listed, detail)),
            "Vizualizatorul nu poate citi sarcina reatribuită înainte de revocare.")
    c.note("viewer-task-access", taskList=200, taskDetail=200)
    press("Retrage accesul")
    c.dialog_button("Retrage")
    c.screen("Echipă")
    c.screen("Membri")
    c.step("recitire după repornire · acces retras și sarcină păstrată")
    open_team(restart=True)
    nodes = rotation.snapshot()
    require(not any(n.get("text") in (ROLE, COLLEAGUE, "Invitații în așteptare") for n in nodes),
            "Colegul este încă vizibil în echipă.")
    capture("team-restored")
    data = qa.api._request(owner, base + "/members")
    remaining, = data["members"]
    require(remaining["id"] == owner_grants["id"] and remaining["role"] == "couple_owner"
            and not data["invitations"] and not qa.api._request(viewer, "/workspaces"),
            "Apartenența a rămas activă sau rolul proprietarului s-a schimbat.")
    forbidden(viewer, base + "/bootstrap")
    forbidden(viewer, base + "/tasks")
    forbidden(viewer, path)
    c.note("viewer-revoked", bootstrap=403, taskList=403, taskDetail=403)
    current = qa.api._request(owner, path)
    require(current["version"] == version and current["assigneeMembershipId"] == remaining["id"]
            and current["title"] == (REVISED if race else TASK)
            and qa.api._request(owner, base + "/invitation-site") is None
            and not qa.api._request(owner, base + "/campaigns")["items"], "Sarcină sau distribuire neașteptată.")
    c.back()
    c.screen("Mai mult")
    c.click("Schimbă evenimentul")
    c.screen("Evenimentele mele")
    c.click("Deconectare")
    login.welcome()
    login.qa.no_saved_session()


def run(*, race=False):
    # The shared workspace helper only checks the installed localQa APK by SHA-256.
    team.load("android-workspace-tour").installed_apk()
    require(not os.getenv("ADB_TRACE") and local.PKG == "ro.sarbato.mobile.localqa"
            and local.SERIAL == "emulator-5580" and re.fullmatch(r"a[0-9a-f]{6}@qa\.test", local.EMAIL)
            and login.ADDRESS == local.EMAIL == qa.actions.ADDRESS, "Profil localQa incorect.")
    with qa.private_api(journey=True):
        rotation.preflight(HEIGHT)
        login.qa.no_saved_session()
        host, port = rotation.API
        require(host == "127.0.0.1" and port != 4000 and qa.api._BASE == f"http://{host}:{port}/api/v1",
                "API privată neidentificată.")
        with qa.new_account(local.EMAIL, local.PASSWORD) as (owner, _, _), qa.new_account(
                COLLEAGUE, "Test9" + secrets.token_hex(16)) as (viewer, user, initial), rotation.reverse(port):
            try:
                exercise(owner, viewer, user, initial, race=race)
            except (Exception, SystemExit):
                try:
                    c.failure_logout()
                except (Exception, SystemExit):
                    c.note("logout-not-confirmed")
                raise
            finally:
                login.stop_localqa()


if __name__ == "__main__":
    if len(sys.argv) < 2 or sys.argv[2:] not in ([], ["race"]):
        sys.exit("android-team-management-flow.py OUTPUT [race]")
    c.target = Path(sys.argv[1])
    c.target.mkdir(parents=True, exist_ok=False)
    signal.signal(signal.SIGTERM, lambda *_: sys.exit(143))
    try:
        race = sys.argv[2:] == ["race"]
        run(race=race)
        print("PASS M202–204 · Mailpit local, permisiuni, " +
              ("conflict de versiune, " if race else "") + "reatribuire și revocare.")
    except (Exception, SystemExit) as exc:
        frames = [f.lineno for f in traceback.extract_tb(exc.__traceback__)]
        c.note("failure", error=type(exc).__name__, lines=frames)
        print("FAIL administrare echipă", c.stage, type(exc).__name__, frames)
        sys.exit(1)
    finally:
        (c.target / "audit.json").write_text(json.dumps(c.diagnostics, ensure_ascii=False, indent=2))
