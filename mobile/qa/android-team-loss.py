#!/usr/bin/env python3
"""M204. android-team-loss.py OUTPUT — co-organizer revoked inside the final confirmation."""
from importlib.util import module_from_spec, spec_from_file_location
import json
import os
from pathlib import Path
import re
import secrets
import signal
import socket
import sys
import traceback
from uuid import UUID

sys.dont_write_bytecode = True
spec = spec_from_file_location("management", Path(__file__).with_name("android-team-management-flow.py"))
m = module_from_spec(spec)
spec.loader.exec_module(m)
c, qa, login, local, rotation, require = m.c, m.qa, m.login, m.local, m.rotation, m.require
OWNER = "owner" + secrets.token_hex(12) + "@qa.test"
PARTNER = "couple_partner"
HEIGHT = 1057


def invite(owner, base, account, address, role):
    client, user, initial = account
    require(not qa.api._request(client, "/workspaces"), "Contul nou are deja un eveniment.")
    entry = qa.api._request(owner, base + "/team-invitations", method="POST", expected=201,
                            csrf=qa.workspace.csrf(owner), body=dict(email=address, roleTemplate=role))
    require(entry["email"] == address and entry["role"] == role and entry["status"] == "pending"
            and base == "/workspaces/" + entry["workspaceId"], "Invitația nu corespunde probei.")
    subject = "Invitație în " + c.TITLE
    messages = qa.actions.wait_delivery(initial, subject, inbox=lambda: qa.inbox(address))
    identifier, = messages.keys() - initial.keys()
    mail = qa.message(address, identifier, subject)
    token, = re.findall(r"(?<!\S)http://127\.0\.0\.1:3000/invitation\?token=([A-Za-z0-9_-]{43})(?=\s|$)", mail)
    accepted = qa.api._request(client, "/team-invitations/" + token + "/accept", method="POST",
                               expected=201, csrf=qa.workspace.csrf(client))
    scoped = qa.api._request(client, base + "/bootstrap")["membership"]
    require(base == "/workspaces/" + accepted["workspaceId"] and scoped["roleTemplate"] == role
            and scoped["id"] == str(UUID(accepted["membershipId"]))
            and qa.api._request(client, "/me")["user"]["id"] == user, "Alt membru după acceptare.")
    return scoped, messages


def directory(owner, base, owner_id):
    data = qa.api._request(owner, base + "/members")
    root, = [r for r in data["members"] if r["role"] == "couple_owner"]
    require(root["userId"] == owner_id and root["email"] == OWNER and root["status"] == "active"
            and {"team.read", "team.invite", "team.remove"} <= set(root["capabilities"]),
            "Proprietarul probei nu este confirmat.")
    return data


def check_member(data, user, address, role, scoped):
    member, = [row for row in data["members"] if row["userId"] == user]
    require(member["id"] == scoped["id"] and member["role"] == scoped["roleTemplate"] == role
            and member["status"] == "active" and member["email"] == address
            and set(member["capabilities"]) == set(scoped["capabilities"]), "Apartenență diferită.")
    return member["version"]


def cleanup(owner, base, owner_id, actor_id, viewer_id):
    # Also handle interruption after POST or accept, before the membership ID was returned.
    data = directory(owner, base, owner_id)
    for address, user, role in ((local.EMAIL, actor_id, PARTNER), (m.COLLEAGUE, viewer_id, "viewer")):
        for row in data["invitations"]:
            if (row["email"] == address and row["role"] == role and row["status"] == "pending"
                    and base == "/workspaces/" + row["workspaceId"]):
                qa.api._request(owner, base + "/team-invitations/" + str(UUID(row["id"])),
                                method="DELETE", expected=204, csrf=qa.workspace.csrf(owner))
        for row in data["members"]:
            if (row["userId"] == user and row["email"] == address and row["role"] == role
                    and row["status"] == "active"):
                qa.api._request(owner, base + "/members/" + str(UUID(row["id"])),
                                method="DELETE", expected=204, csrf=qa.workspace.csrf(owner))
    restored = directory(owner, base, owner_id)
    require(len(restored["members"]) == 1 and not restored["invitations"], "Echipa nu a fost curățată.")
    c.note("fixture-cleanup", ownerOnly=True)


def confirm_visible():
    nodes = c.screen("Anulează", "Button")
    require(any(n.get("text") == f"{m.COLLEAGUE} va pierde accesul la {c.TITLE}.\n"
                "Dacă revine în echipă, colegul poate vedea din nou sarcinile private rămase pe numele său, "
                "inclusiv cele încheiate."
                for n in nodes)
            and any(n.get("resource-id") == "android:id/button1" and n.get("text", "").casefold() == "retrage"
                    and n.get("enabled") == "true" for n in nodes), "Altă confirmare de revocare.")


def hidden(nodes):
    markers = (c.TITLE, m.COLLEAGUE, OWNER, m.ROLE, "Revocă accesul", "Retrage accesul", "Retragi accesul?",
               "Sarcini active vizibile", "Drepturi în echipă", "Verifică echipa", "Invită un coleg")
    require(not any(marker in node.get(key, "") for node in nodes for key in ("text", "content-desc", "hint")
                    for marker in markers), "Datele echipei au rămas vizibile după refuz.")


def exercise(owner, owner_id, base, actor, viewer, port):
    partner, actor_id, _ = actor
    colleague, viewer_id, _ = viewer
    data = directory(owner, base, owner_id)
    require(len(data["members"]) == 1 and not data["invitations"], "Echipa inițială nu este goală.")
    delegated, actor_mail = invite(owner, base, actor, local.EMAIL, PARTNER)
    limited, viewer_mail = invite(owner, base, viewer, m.COLLEAGUE, "viewer")
    require({"workspace.read", "task.read", "team.read", "team.remove"} <= set(delegated["capabilities"])
            and {"workspace.read", "task.read"} <= set(limited["capabilities"])
            and not {"team.read", "team.remove", "task.write"}.intersection(limited["capabilities"]),
            "Drepturile efective nu permit această probă.")
    data = directory(owner, base, owner_id)
    version = check_member(data, viewer_id, m.COLLEAGUE, "viewer", limited)
    tasks = qa.api._request(colleague, base + "/tasks")
    require(not tasks["items"] and not tasks.get("nextCursor"), "Conferința are deja sarcini.")
    c.note("roles", delegatedRemoval=True, viewerReadOnly=True, tasks=0)

    def unchanged():
        remaining = directory(owner, base, owner_id)
        current = qa.api._request(colleague, base + "/bootstrap")["membership"]
        require(len(remaining["members"]) == 2 and not remaining["invitations"]
                and check_member(remaining, viewer_id, m.COLLEAGUE, "viewer", current) == version
                and current["id"] == limited["id"] and set(current["capabilities"]) == set(limited["capabilities"])
                and qa.api._request(colleague, base + "/tasks") == tasks and not qa.api._request(partner, "/workspaces"),
                "Accesul colegului s-a schimbat sau coorganizatorul are încă acces.")

    with rotation.reverse(port):
        c.step("M204 · coorganizator cu drept de retragere, coleg fără sarcini")
        c.sign_in(expected="Evenimentele mele")
        m.open_team()
        m.open_member()
        m.press("Revocă accesul")
        nodes = c.screen("Retragi accesul?")
        require({c.TITLE, m.COLLEAGUE, "Sarcini active vizibile · 0", "Renunță"} <= {n.get("text") for n in nodes}
                and not any(n.get("text") in ("Reatribuie selecția", "Preiau sarcinile bifate") for n in nodes), "Panou M204 incorect.")
        m.capture("M204-empty")
        m.press("Retrage accesul")
        confirm_visible()
        m.capture("M204-confirm")
        identity = rotation.activity()
        c.step("M204 · proprietarul retrage doar accesul coorganizatorului în timpul confirmării")
        data = directory(owner, base, owner_id)
        require(len(data["members"]) == 3 and not data["invitations"]
                and check_member(data, viewer_id, m.COLLEAGUE, "viewer", limited) == version,
                "Echipa s-a schimbat înainte de revocare.")
        check_member(data, actor_id, local.EMAIL, PARTNER, delegated)
        qa.api._request(owner, base + "/members/" + delegated["id"], method="DELETE",
                        expected=204, csrf=qa.workspace.csrf(owner))
        unchanged()
        for path in ("/bootstrap", "/members", "/tasks"):
            m.forbidden(partner, base + path)
        c.note("actor-revoked", bootstrap=403, members=403, tasks=403, viewerUnchanged=True)

    # Forward only Android's first authenticated read. Never synthesize the refusal or forward a DELETE.
    with socket.create_server(("127.0.0.1", 0), backlog=4) as listener, rotation.reverse(listener.getsockname()[1]):
        listener.settimeout(15)
        c.sleep(7)  # Let the previous direct keep-alive connection expire.
        require(identity == rotation.activity(), "Activitatea s-a schimbat în timpul confirmării.")
        confirm_visible()
        qa.actions.quiet(listener)
        c.step("M204 · confirmarea veche este refuzată în aplicație")
        c.dialog_button("Retrage")
        qa.actions.exchange(listener, "GET", (base + "/tasks").lstrip("/"), 403)
        nodes = c.screen("Acces restricționat")
        hidden(nodes)
        require({local.EMAIL, "Acest cont nu are acces la eveniment.", "Înapoi la evenimente",
                 "Schimbă contul"} <= {n.get("text") for n in nodes}, "Cont sau acțiuni diferite după refuz.")
        unchanged()
        qa.actions.quiet(listener)
        c.note("android-denied", taskList=403, additionalRequests=0, editorHidden=True, viewerUnchanged=True)

    # Account and denial pages contain the actor's address. Record checks only.
    with rotation.reverse(port):
        c.step("M204 · revenire, repornire și recitire înainte de curățare")
        c.click("Înapoi la evenimente")
        hidden(c.screen(login.EMPTY))
        login.stop_localqa()
        c.launch()
        rotation.tap(login.welcome())
        hidden(c.screen(login.EMPTY))
        c.click("Deconectare")
        login.welcome()
        login.qa.no_saved_session()
        unchanged()
        require(qa.inbox(local.EMAIL) == actor_mail and qa.inbox(m.COLLEAGUE) == viewer_mail,
                "Mesaj suplimentar pentru colaboratori.")
        c.note("verified-before-cleanup", restart=True, logout=True, viewerUnchanged=True, newMail=0)


def run():
    require(m.HEIGHT == HEIGHT and not os.getenv("ADB_TRACE") and local.PKG == "ro.sarbato.mobile.localqa"
            and local.SERIAL == "emulator-5580" and re.fullmatch(r"a[0-9a-f]{6}@qa\.test", local.EMAIL)
            and login.ADDRESS == local.EMAIL == qa.actions.ADDRESS and not qa.private_env()
            and qa.actions.rotation is rotation, "Profil localQa sau mediu de test incorect.")
    m.team.load("android-workspace-tour").installed_apk()
    with qa.private_api(journey=True):
        rotation.preflight(HEIGHT)
        login.qa.no_saved_session()
        host, port = rotation.API
        require(host == "127.0.0.1" and port != 4000 and qa.api._BASE == f"http://{host}:{port}/api/v1",
                "Instanța privată nu a fost identificată.")
        info = local.mail("info")
        require(isinstance(info, dict) and info and not any(info.get(k) for k in
                ("RelayEnabled", "SMTPRelayEnabled", "SMTPForwardEnabled", "ForwardEnabled")),
                "Livrarea exclusiv prin Mailpit local nu este confirmată.")
        c.step("M204 · trei conturi noi prin Mailpit local")
        with qa.new_account(OWNER, "Test9" + secrets.token_hex(16)) as (owner, owner_id, _), \
                qa.new_account(local.EMAIL, local.PASSWORD) as actor, \
                qa.new_account(m.COLLEAGUE, "Test9" + secrets.token_hex(16)) as viewer:
            require(len({owner_id, actor[1], viewer[1]}) == 3, "Conturile de probă coincid.")
            base = "/workspaces/" + m.team.studio.create_workspace(owner)
            try:
                exercise(owner, owner_id, base, actor, viewer, port)
            except (Exception, SystemExit, KeyboardInterrupt):
                try:
                    with rotation.reverse(port):
                        c.failure_logout()
                except (Exception, SystemExit):
                    c.note("logout-not-confirmed")
                raise
            finally:
                failed = sys.exc_info()[0] is not None
                try:
                    cleanup(owner, base, owner_id, actor[1], viewer[1])
                except (Exception, SystemExit) as error:
                    c.note("cleanup-not-confirmed", error=type(error).__name__)
                    if not failed:
                        raise
                finally:
                    login.stop_localqa()


if __name__ == "__main__":
    if len(sys.argv) != 2:
        sys.exit("android-team-loss.py OUTPUT")
    c.target = Path(sys.argv[1])
    c.target.mkdir(mode=0o700, parents=True, exist_ok=False)
    signal.signal(signal.SIGTERM, lambda *_: sys.exit(143))
    try:
        run()
        print("PASS M204 · confirmare refuzată după pierderea accesului, coleg păstrat înainte de curățare.")
    except (Exception, SystemExit, KeyboardInterrupt) as exc:
        frames = [(Path(f.filename).name, f.lineno) for f in traceback.extract_tb(exc.__traceback__)]
        c.note("failure", error=type(exc).__name__, lines=frames)
        print("FAIL M204", c.stage, type(exc).__name__, frames)
        sys.exit(1)
    finally:
        (c.target / "audit.json").write_text(json.dumps(c.diagnostics, ensure_ascii=False, indent=2), encoding="utf-8")
