#!/usr/bin/env python3
"""M204 · Check private task visibility across withdrawal and a fresh invitation.

The owner withdraws access, invites again and cancels resend in Android. The
viewer stays in one local API session. Record outcomes, never UI, mail or bodies.
"""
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
spec = spec_from_file_location("private_reinvite", Path(__file__).with_name("android-team-private.py"))
private = module_from_spec(spec)
spec.loader.exec_module(private)
fixture, m, c, qa, require = private.fixture, private.m, private.c, private.qa, private.require
KEYS = ("id", "title", "isPrivate", "status", "completedAt", "assigneeMembershipId", "version", "updatedAt")
NOTICE = ("Dacă revine în echipă, colegul poate vedea din nou sarcinile private rămase pe numele său, "
          "inclusiv cele încheiate.")


def additional_task(owner, base, member, *, complete):
    title = "Proba" + uuid4().hex[:8]
    headers = {"Content-Type": "application/json", "Idempotency-Key": str(uuid4()),
               "X-CSRF-Token": qa.workspace.csrf(owner)}
    data = dict(title=title, isPrivate=True, assigneeMembershipId=member)
    req = Request(qa.api._BASE + base + "/tasks", method="POST", headers=headers, data=json.dumps(data).encode())
    with owner.open(req, timeout=16) as response:
        require(response.status == 201, "Creare neconfirmată.")
        initial = json.load(response)["data"]
    path = base + "/tasks/" + str(UUID(initial["id"]))
    require(initial["status"] == "not_started" and all(initial[k] == v for k, v in data.items()),
            "Sarcină inițială diferită.")
    if complete:
        version = initial["version"]
        req = Request(qa.api._BASE + path + "/transitions", method="POST",
                      headers={"Content-Type": "application/json", "If-Match": str(version),
                               "X-CSRF-Token": qa.workspace.csrf(owner)},
                      data=json.dumps(dict(transition="COMPLETE", version=version)).encode())
        with owner.open(req, timeout=16) as response:
            require(response.status in (200, 201), "Finalizare neconfirmată.")
            saved = json.load(response)["data"]
        require(saved["id"] == initial["id"] and saved["version"] == version + 1 and
                saved["status"] == "completed" and saved["completedAt"], "Tranziție incorectă.")
    task = qa.api._request(owner, path)
    require(all(task[k] == v for k, v in data.items()) and task["version"] == initial["version"] + int(complete)
            and task["status"] == ("completed" if complete else "not_started"), "Recitire incorectă.")
    return path, task


def check_tasks(client, base, tasks):
    page = qa.api._request(client, base + "/tasks")
    rows = {r["id"]: r for r in page["items"]}
    require(not page.get("nextCursor") and len(rows) == len(page["items"]) and
            set(rows) <= {task["id"] for _, task in tasks}, "Listă neașteptată.")
    results = []
    for path, task in tasks:
        listed = task["id"] in rows
        with client.open(Request(qa.api._BASE + path), timeout=12) as response:
            status, body = response.status, json.load(response)
        if listed:
            require(status == 200 and all(row[k] == task[k] for row in (rows[task["id"]], body["data"])
                                          for k in KEYS), "Versiune sau detaliu neconfirmat.")
        else:
            require(status == 404 and body.get("code") == "NOT_FOUND" and "data" not in body
                    and task["title"] not in json.dumps(body), "Detaliu privat expus.")
        results.append(listed)
    return tuple(results)


def excluded(viewer, user, base, tasks, phase):
    require(qa.api._request(viewer, "/me")["user"]["id"] == user and
            qa.api._request(viewer, "/workspaces") == [], "Cont sau acces neașteptat.")
    for path in (base + "/bootstrap", base + "/tasks", *(path for path, _ in tasks)):
        m.forbidden(viewer, path)
    c.note("excluded", phase=phase, authenticated=True, workspaces=0, bootstrap=403, listing=403,
           activeDetail=403, completedDetail=403, controlDetail=403)


def confirmation(title, message, accept):
    nodes = c.screen("Anulează", "Button")
    require(any(n.get("text") == title for n in nodes)
            and sum(n.get("text") == message for n in nodes) == 1,
            "Titlul sau textul confirmării nu corespunde.")
    for key, label in (("button1", accept), ("button2", "Anulează")):
        button, = [n for n in nodes if n.get("resource-id") == "android:id/" + key]
        require(button.get("text", "").casefold() == label.casefold()
                and button.get("enabled") == button.get("clickable") == "true",
                "Comandă de confirmare neidentificată.")


def invite_in_android():
    m.press("Invită un coleg")
    c.screen("Invită un coleg")
    c.fill("Email", m.COLLEAGUE)
    m.selected_role()
    m.press("Verifică accesul")
    c.screen("Permisiuni")
    # Scroll to the action when needed, then check the notice in that same viewport.
    c.controls("Trimite invitația")
    nodes = m.rotation.snapshot()
    notice, = [n for n in nodes if n.get("class") == "android.widget.TextView" and n.get("text") == NOTICE]
    x, y, right, bottom = map(int, re.findall(r"-?\d+", notice.get("bounds")))
    action = c.visible_control(nodes, "Trimite invitația")
    require(action is not None and 0 <= x < right <= 500 and 0 <= y < bottom <= m.HEIGHT - 30,
            "Avertizarea din editor sau comanda de trimitere nu este vizibilă.")
    m.target(action, "invite", bottom)
    c.note("return-notice", phase="editor", exact=True, beforeSubmit=True)
    m.rotation.tap(action)
    confirmation("Trimite invitația", f"{m.COLLEAGUE}\n{m.ROLE} · {c.TITLE}", "Trimite invitația")
    c.dialog_button("Trimite invitația")
    c.screen("Echipă")
    c.screen("Invitații în așteptare")


def reinvite(owner, viewer, user, base, tasks):
    # Task notifications may arrive separately. Count only new team invitations.
    subject = "Invitație în " + c.TITLE

    def messages():
        return {key: title for key, title in qa.inbox(m.COLLEAGUE).items() if title == subject}

    initial = messages()
    require(len(initial) == 1, "Invitația anterioară nu este identificată unic.")
    require(not qa.api._request(owner, base + "/members")["invitations"], "Invitație deja prezentă.")
    c.step("M203 · avertizare și reinvitare din Android")
    invite_in_android()

    def pending():
        data = qa.api._request(owner, base + "/members")
        entry, = data["invitations"]
        require(len(data["members"]) == 1 and entry["email"] == m.COLLEAGUE and entry["role"] == "viewer"
                and entry["status"] == "pending" and base == "/workspaces/" + entry["workspaceId"],
                "Reinvitare diferită.")
        return entry

    invitation = pending()
    mail = qa.actions.wait_delivery(initial, subject, inbox=messages)
    key, = mail.keys() - initial.keys()
    c.step("M204 · avertizare la retrimitere și anulare fără alt mesaj")
    inbox = qa.inbox(m.COLLEAGUE)
    m.press("Retrimite invitația")
    confirmation("Retrimiți invitația?", f"{m.COLLEAGUE} · {c.TITLE}\n"
                 f"Linkul anterior devine invalid. Noul link expiră în 7 zile.\n{NOTICE}", "Retrimite")
    c.note("return-notice", phase="resend", exact=True)
    c.dialog_button("Anulează")
    c.screen("Invitații în așteptare")
    c.controls("Retrimite invitația")
    excluded(viewer, user, base, tasks, "pending")
    require(pending() == invitation and qa.inbox(m.COLLEAGUE) == inbox and messages() == mail,
            "Anularea a schimbat invitația sau a trimis alt mesaj.")
    c.note("resend-cancelled", unchanged=True, newMessages=0)
    # Use only the original reinvitation. A resend would invalidate its token.
    text = qa.message(m.COLLEAGUE, key, subject)
    token, = re.findall(r"(?<!\S)http://127\.0\.0\.1:3000/invitation\?token=([A-Za-z0-9_-]{43})(?=\s|$)", text)
    c.step("M204 · acceptarea linkului inițial și recitirea accesului")
    response = qa.api._request(viewer, "/team-invitations/" + token + "/accept", method="POST",
                               expected=201, csrf=qa.workspace.csrf(viewer))
    require(base == "/workspaces/" + response["workspaceId"] and messages() == mail,
            "Alt eveniment sau mesaj de reinvitare suplimentar.")
    return str(UUID(response["membershipId"]))


def withdraw():
    c.sign_in("Evenimentele mele")
    m.open_team()
    m.open_member()
    m.press("Revocă accesul")
    nodes = c.screen("Sarcini active vizibile · 1")
    box, = [node for node in nodes if node.get("class") == "android.widget.CheckBox"]
    require({c.TITLE, m.COLLEAGUE, private.panel.HEADING} <= {n.get("text") for n in nodes}
            and box.get("checked") == "false" and box.get("text") == private.LABEL,
            "Selecție sau echipă diferită înainte de retragere.")
    m.press("Retrage accesul")
    confirmation(private.panel.HEADING, f"{m.COLLEAGUE} va pierde accesul la {c.TITLE}.\n"
                 "Sarcini active vizibile care rămân atribuite · 1\n"
                 f"Retragerea nu transferă sarcinile bifate.\n{NOTICE}", "Retrage")
    c.note("return-notice", phase="withdraw", exact=True, noTransfer=True)
    c.dialog_button("Retrage")
    c.screen("Echipă")
    require(not any(n.get("text") == m.ROLE for n in c.screen("Membri")), "Vizualizator încă prezent.")


def exercise(owner, viewer, user, initial, *, race=False):
    require(not race and private.panel.ui.display() == private.panel.BASE, "Profil incorect.")
    c.step("M204 · două conturi și trei sarcini private sintetice")
    owner_id = qa.api._request(owner, "/me")["user"]["id"]
    base = "/workspaces/" + m.team.studio.create_workspace(owner)
    root = qa.api._request(owner, base + "/bootstrap")["membership"]
    require(user != owner_id and {"team.read", "team.invite", "team.remove", "task.read", "task.assign",
                                  "task.write"} <= set(root["capabilities"]), "Conturi sau drepturi incorecte.")

    def directory():
        data = qa.api._request(owner, base + "/members")
        fixture.check_member(data, owner_id, m.local.EMAIL, "couple_owner", root)
        return data

    def rights(member_id):
        data = directory()
        current = qa.api._request(viewer, base + "/bootstrap")["membership"]
        require(len(data["members"]) == 2 and not data["invitations"] and current["id"] == member_id,
                "Echipă neașteptată.")
        fixture.check_member(data, user, m.COLLEAGUE, "viewer", current)
        grants = set(current["capabilities"])
        require("task.read" in grants and grants.isdisjoint({"task.read_private", "task.write", "task.assign",
                                                             "team.remove"}), "Vizualizator cu alte drepturi.")
        return grants

    start = directory()
    require(len(start["members"]) == 1 and not start["invitations"], "Eveniment neizolat.")
    try:
        first, _ = fixture.invite(owner, base, (viewer, user, initial), m.COLLEAGUE, "viewer")
        grants = rights(first["id"])
        tasks = (private.create_private(owner, base, first["id"]),
                 additional_task(owner, base, first["id"], complete=True),
                 additional_task(owner, base, root["id"], complete=False))
        require(len({path for path, _ in tasks}) == 3 and check_tasks(viewer, base, tasks) == (True, True, False),
                "Accesul inițial la sarcini nu corespunde.")
        c.note("before", activeVisible=True, completedVisible=True, ownerOnlyVisible=False, globalPrivateRead=False)
        c.step("M204 · retragere pe Android fără transfer")
        withdraw()
        require(len(directory()["members"]) == 1 and check_tasks(owner, base, tasks) == (True, True, True),
                "Retragerea a schimbat sarcinile sau echipa.")
        excluded(viewer, user, base, tasks, "removed")
        second = reinvite(owner, viewer, user, base, tasks)
        require(rights(second) == grants and check_tasks(owner, base, tasks) == (True, True, True),
                "Sarcinile sau drepturile s-au schimbat la reinvitare.")
        active, completed, control = check_tasks(viewer, base, tasks)
        c.note("privacy-observation", membershipReused=second == first["id"], activeVisible=active,
               completedVisible=completed, ownerOnlyVisible=control, globalPrivateRead=False,
               versionsUnchanged=True, listedEqualsDetail=True)
        require(not control and (second == first["id"] or not (active or completed)),
                "Citire în afara sarcinilor atribuite.")
        c.back()
        c.screen("Mai mult")
        c.click("Schimbă evenimentul")
        c.screen("Evenimentele mele")
        c.click("Deconectare")
        m.login.welcome()
        m.login.qa.no_saved_session()
        c.note("logout", confirmed=True)
    finally:
        # Restrict cleanup to the new event and this exact synthetic colleague.
        data = directory()
        for row in data["invitations"]:
            if (row["email"] == m.COLLEAGUE and row["role"] == "viewer" and row["status"] == "pending"
                    and base == "/workspaces/" + row["workspaceId"]):
                qa.api._request(owner, base + "/team-invitations/" + str(UUID(row["id"])), method="DELETE",
                                expected=204, csrf=qa.workspace.csrf(owner))
        for row in data["members"]:
            if (row["userId"] == user and row["email"] == m.COLLEAGUE and row["role"] == "viewer"
                    and row["status"] == "active"):
                qa.api._request(owner, base + "/members/" + str(UUID(row["id"])), method="DELETE",
                                expected=204, csrf=qa.workspace.csrf(owner))
        clean = directory()
        require(len(clean["members"]) == 1 and not clean["invitations"], "Curățare neconfirmată.")
        c.note("fixture-cleanup", ownerOnly=True)


if __name__ == "__main__":
    if len(sys.argv) != 2:
        sys.exit("android-team-private-reinvite.py OUTPUT")
    c.target = Path(sys.argv[1])
    c.target.mkdir(mode=0o700, parents=True, exist_ok=False)
    signal.signal(signal.SIGTERM, lambda *_: sys.exit(143))
    try:
        require(not qa.private_env() and qa.actions.rotation is m.rotation and m.HEIGHT == 1057,
                "Mediu local neconfirmat.")
        info = m.local.mail("info")
        require(isinstance(info, dict) and info and not any(info.get(k) for k in
                ("RelayEnabled", "SMTPRelayEnabled", "SMTPForwardEnabled", "ForwardEnabled")),
                "Mailpit local neconfirmat.")
        m.exercise = exercise
        m.run()
        print("PASS M203–M204 · trei avertizări, reinvitare, retrimitere anulată și acces recitit.")
    except (Exception, SystemExit, KeyboardInterrupt) as exc:
        lines = [f.lineno for f in traceback.extract_tb(exc.__traceback__) if f.filename == __file__]
        c.note("failure", error=type(exc).__name__, lines=lines)
        print("FAIL M204", c.stage, type(exc).__name__, lines, flush=True)
        sys.exit(1)
    finally:
        # Do not persist shared helpers' UI diagnostics or any control labels.
        allowed = {"before", "excluded", "return-notice", "resend-cancelled", "privacy-observation", "logout", "fixture-cleanup",
                   "failure", "logout-not-confirmed"}
        audit = [row for row in c.diagnostics if row["event"] in allowed]
        (c.target / "audit.json").write_text(json.dumps(audit, ensure_ascii=False, indent=2), encoding="utf-8")
