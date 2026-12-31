#!/usr/bin/env python3
"""M026 · reopen declined and revoked local Mailpit invitations without gaining membership."""
from importlib.util import module_from_spec, spec_from_file_location
import json
from pathlib import Path
import re
import secrets
import signal
import sys
import traceback
from urllib.request import Request
from uuid import UUID

sys.dont_write_bytecode = True
spec = spec_from_file_location("team", Path(__file__).with_name("android-team-flow.py"))
team = module_from_spec(spec)
spec.loader.exec_module(team)
c, qa, login, local, rotation, require = team.c, team.qa, team.login, team.local, team.rotation, team.require
HEIGHT = 1055
HEADING = "Invitație în echipă"
ROLE = "Vizualizator"
USED = "Invitația a primit deja un răspuns."
REVOKED = "Organizatorul a retras invitația."
CHECK = "Verifică accesul în cont"


def rejected(session, path, status, code):
    # This opener talks only to the loopback Nest instance, with no proxy or redirect handlers.
    # Do not put an invitation path in exceptions, diagnostics or command arguments.
    with session.open(Request(qa.api._BASE + path, headers={"Accept": "application/json"}), timeout=12) as response:
        payload = json.load(response)
        require(response.status == status and payload.get("code") == code and "data" not in payload,
                "Refuzul HTTP așteptat nu a fost confirmat.")


def audit(owner, owner_id, viewer, viewer_id, base, pending):
    data = qa.api._request(owner, base + "/members")
    member, = data["members"]
    require(member["userId"] == owner_id and member["role"] == "couple_owner"
            and member["status"] == "active" and owner_id != viewer_id, "Alt membru în echipă.")
    if pending:
        invite, = data["invitations"]
        require(invite["email"] == local.EMAIL and invite["workspaceTitle"] == c.TITLE
                and base == "/workspaces/" + invite["workspaceId"] and invite["status"] == "pending"
                and invite["role"] == "viewer", "Invitația în așteptare este incorectă.")
    else:
        require(data["invitations"] == [], "Invitația refuzată este încă în așteptare.")
    me = qa.api._request(viewer, "/me")
    require(me["user"]["id"] == viewer_id and me["user"]["email"] == local.EMAIL
            and me["contexts"]["workspaces"] is False and qa.api._request(viewer, "/workspaces") == []
            and qa.api._request(viewer, "/me/preferences")["lastActiveWorkspaceId"] is None,
            "Contul invitat a primit acces sau spațiu activ.")
    rejected(viewer, base + "/bootstrap", 403, "FORBIDDEN")
    c.note("access-verified", pending=pending, members=1, workspaces=0, bootstrap=403)
    return data["invitations"]


def safe_nodes(token):
    nodes = [n for n in local.snapshot() if n.get("package") == local.PKG]
    require(nodes and not any(token in text or "token=" in text or "://" in text
                              for n in nodes for text in (n.get("text", ""), n.get("content-desc", ""))),
            "Link expus sau ecran neidentificat.")
    return nodes


def open_link(link):
    # The helper cold-starts localQa and transfers the URL once via a private FIFO.
    team.share.private_share(link)
    c.screen(HEADING)
    c.click("Verifică invitația")


def confirmation(token):
    c.click("Refuză")
    c.screen("Refuză invitația?")
    nodes = safe_nodes(token)
    require(any(n.get("text") == f"{c.TITLE} · {ROLE}\n{local.EMAIL}" for n in nodes),
            "Confirmarea nu identifică evenimentul, rolul și contul.")


def empty_account(token):
    c.screen(login.EMPTY)
    nodes = safe_nodes(token)
    require(not any(c.TITLE in n.get(key, "") for n in nodes for key in ("text", "content-desc")),
            "Evenimentul refuzat este vizibil în cont.")


def unavailable(viewer, link, message, status, code, capture):
    token = link.partition("?token=")[2]
    open_link(link)
    c.screen(message)
    c.controls(CHECK)
    nodes = safe_nodes(token)
    require(not any(n.get("text") in (ROLE, "Refuză", "Acceptă invitația", "Recitește invitația")
                    or c.TITLE in n.get("text", "") or c.TITLE in n.get("content-desc", "") for n in nodes),
            "Acțiuni de răspuns sau date de eveniment la redeschidere.")
    c.capture(capture, HEIGHT)
    rejected(viewer, "/team-invitations/" + token, status, code)
    c.click(CHECK)
    empty_account(token)
    c.note("unavailable", preview=status, code=code)


def exercise(owner, owner_id, viewer, viewer_id, initial):
    c.step("M026 · invitație privată cu rol de vizualizator")
    c.sign_in()
    workspace = team.studio.create_workspace(owner)
    base = "/workspaces/" + workspace
    link = team.invitation(owner, initial, workspace)
    token = link.partition("?token=")[2]
    require(re.fullmatch(r"[A-Za-z0-9_-]{43}", token), "Invitație locală invalidă.")
    delivered = qa.inbox(local.EMAIL)
    require(len(delivered) == len(initial) + 1, "Mai multe invitații decât s-au cerut.")
    original = audit(owner, owner_id, viewer, viewer_id, base, True)
    open_link(link)
    c.controls(c.TITLE)
    safe_nodes(token)
    c.capture("M026", HEIGHT)
    c.inspect_controls((ROLE, "Acceptă invitația", "Refuză"))
    c.step("M026 · anularea refuzului păstrează invitația activă")
    confirmation(token)
    c.capture("M026-confirm", HEIGHT)
    c.dialog_button("Anulează")
    c.controls("Refuză")
    require(audit(owner, owner_id, viewer, viewer_id, base, True) == original,
            "Anularea a schimbat invitația.")
    c.step("M026 · refuz explicit, lista evenimentelor rămâne goală")
    confirmation(token)
    c.dialog_button("Refuză")
    empty_account(token)
    audit(owner, owner_id, viewer, viewer_id, base, False)
    c.step("M026 · redeschiderea aceleiași invitații după repornire")
    unavailable(viewer, link, USED, 409, "TOKEN_INVALID", "M026-reopened")
    audit(owner, owner_id, viewer, viewer_id, base, False)
    require(qa.inbox(local.EMAIL) == delivered, "Mesaj suplimentar după refuz.")
    c.step("M026 · altă invitație, retrasă de organizator înainte de deschidere")
    other_link = team.invitation(owner, delivered, workspace)
    second_delivery = qa.inbox(local.EMAIL)
    second, = audit(owner, owner_id, viewer, viewer_id, base, True)
    require(other_link != link and second["id"] != original[0]["id"]
            and len(second_delivery) == len(delivered) + 1, "A doua invitație nu este distinctă.")
    qa.api._request(owner, base + "/team-invitations/" + str(UUID(second["id"])),
                    method="DELETE", expected=204, csrf=qa.workspace.csrf(owner))
    audit(owner, owner_id, viewer, viewer_id, base, False)
    unavailable(viewer, other_link, REVOKED, 410, "INVITATION_REVOKED", "M026-revoked")
    audit(owner, owner_id, viewer, viewer_id, base, False)
    require(qa.inbox(local.EMAIL) == second_delivery, "Mesaj suplimentar după retragere.")
    c.note("local-invitations", count=2, additionalMessages=0)
    c.step("M026 · ieșire din sesiunea deschisă prin link și relansare")
    c.click("Deconectare")
    for _ in range(40):
        if not login.persistence.preference():
            break
        c.sleep(.25)
    login.qa.no_saved_session()
    # The share intent has no welcome activity beneath it. Reopen from the launcher.
    c.launch()
    login.welcome()
    login.qa.no_saved_session()


def run(mode=None):
    team.load("android-workspace-tour").installed_apk()
    require(not qa.private_env() and local.PKG == team.share.PKG == "ro.sarbato.mobile.localqa"
            and local.SERIAL == "emulator-5580" and re.fullmatch(r"a[0-9a-f]{6}@qa\.test", local.EMAIL)
            and login.ADDRESS == local.EMAIL == qa.actions.ADDRESS, "Profil Mailpit localQa incorect.")
    with qa.private_api(journey=True):
        rotation.preflight(HEIGHT)
        login.qa.no_saved_session()
        host, port = rotation.API
        require(host == "127.0.0.1" and port != 4000 and qa.api._BASE == f"http://{host}:{port}/api/v1",
                "API privată neidentificată.")
        with qa.new_account("owner" + secrets.token_hex(12) + "@qa.test",
                            "Test9" + secrets.token_hex(16)) as (owner, owner_id, _), \
                qa.new_account(local.EMAIL, local.PASSWORD) as (viewer, viewer_id, initial):
            try:
                if mode and mode.startswith("restricted-"):
                    import android_restricted_checks
                    android_restricted_checks.check(sys.modules[__name__], mode, owner, viewer, viewer_id, initial)
                elif mode in ("limit", "concurrent"):
                    from importlib import import_module
                    import_module("android_team_" + mode).check(sys.modules[__name__], owner, owner_id, viewer, viewer_id, initial)
                elif mode:
                    import android_team_checks
                    android_team_checks.check(sys.modules[__name__], mode, owner, owner_id, viewer, viewer_id, initial)
                else:
                    with rotation.reverse(port):
                        exercise(owner, owner_id, viewer, viewer_id, initial)
            except (Exception, SystemExit):
                try:
                    with rotation.reverse(port):
                        c.TITLE = getattr(c, "cleanup_title", c.TITLE)
                        c.failure_logout()
                except (Exception, SystemExit):
                    c.note("logout-not-confirmed")
                raise
            finally:
                login.stop_localqa()


if __name__ == "__main__":
    c.target = Path(sys.argv[1])
    c.target.mkdir(parents=True, exist_ok=False)
    signal.signal(signal.SIGTERM, lambda *_: sys.exit(143))
    try:
        mode = sys.argv[2] if len(sys.argv) > 2 else None
        require(mode in (None, "loss-accept", "loss-decline", "profiles", "limit", "concurrent", "restricted-return", "restricted-delay", "restricted-profiles", "restricted-foreground"), "Mod necunoscut.")
        run(mode)
        print(("PASS M040 · " if mode.startswith("restricted-") else "PASS M026 · ") + mode if mode else "PASS M026 · anulare, refuz 409, retragere 410, acces interzis 403 și zero spații.")
    except (Exception, SystemExit) as exc:
        frames = [f.lineno for f in traceback.extract_tb(exc.__traceback__) if f.filename == __file__ or "android_team_" in f.filename or "android_restricted" in f.filename]
        c.note("failure", error=type(exc).__name__, lines=frames)
        print("FAIL", c.stage, type(exc).__name__, frames)
        sys.exit(1)
    finally:
        with (c.target / "audit.json").open("x", encoding="utf-8") as file:
            json.dump(c.diagnostics, file, ensure_ascii=False, indent=2)
