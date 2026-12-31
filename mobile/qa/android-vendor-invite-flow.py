#!/usr/bin/env python3
"""G03 · M028 and M021 with localQa, synthetic accounts, private NestJS and Mailpit."""
from importlib.util import module_from_spec, spec_from_file_location
from pathlib import Path
from urllib.request import Request
from uuid import UUID, uuid4
import hashlib
import json
import os
import re
import secrets
import signal
import sys
import traceback

sys.dont_write_bytecode = True
spec = spec_from_file_location("team", Path(__file__).with_name("android-team-flow.py"))
team = module_from_spec(spec)
spec.loader.exec_module(team)
c, qa, share, local, rotation, login, require = (
    team.c, team.qa, team.share, team.local, team.rotation, team.login, team.require
)
c.TITLE = "Forum" + secrets.token_hex(4)
ORGANIZATION = "Atelier" + secrets.token_hex(4)
ROLE = "vendor_viewer"
ROLE_NAME = "Vizualizator furnizor"
BASE = "/vendor-organizations"


def create(owner, path, body):
    # The fixture opener has neither redirect handlers nor a proxy.
    request = Request(qa.api._BASE + path, method="POST", data=json.dumps(body).encode(),
                      headers={"Content-Type": "application/json", "Idempotency-Key": str(uuid4()),
                               "X-CSRF-Token": qa.workspace.csrf(owner)})
    with owner.open(request, timeout=12) as response:
        require(response.status == 201, "Crearea datelor private a eșuat.")
        return json.load(response)["data"]


def invite(owner, previous, org_id):
    created = create(owner, BASE + "/" + org_id + "/invitations", {"email": local.EMAIL, "role": ROLE})
    require(created["email"] == local.EMAIL and created["role"] == ROLE and created["status"] == "PENDING",
            "Invitația creată nu corespunde.")
    subject = "Invitație în " + ORGANIZATION
    current = qa.actions.wait_delivery(previous, subject)
    mail = qa.message(local.EMAIL, (current.keys() - previous.keys()).pop(), subject)
    links = re.findall(r"(?<!\S)http://127\.0\.0\.1:3000/vendor-invitation\?token=[A-Za-z0-9_-]{43}(?=\s|$)", mail)
    require(len(links) == 1 and ROLE_NAME in mail, "Invitația locală lipsește sau este ambiguă.")
    return str(UUID(created["id"])), links[0], current


def preview(viewer, org_id, invitation, link, available):
    # Send the token only in the body to this private NestJS. Never open the URL.
    request = Request(qa.api._BASE + "/vendor-invitations/preview", method="POST",
                      data=json.dumps({"token": link.split("token=", 1)[1]}).encode(),
                      headers={"Content-Type": "application/json", "X-CSRF-Token": qa.workspace.csrf(viewer)})
    with viewer.open(request, timeout=12) as response:
        result = json.load(response)
        if not available:
            require(response.status == 404 and result["code"] == "TOKEN_INVALID", "Invitația rămâne activă.")
            return
        require(response.status == 201, "Previzualizare indisponibilă.")
        record = result["data"]
        require(record["id"] == invitation and record["vendorOrganizationId"] == org_id
                and record["organizationName"] == ORGANIZATION and record["roleName"] == ROLE_NAME,
                "Destinatarul a primit o altă invitație.")
    return record


def capture(name, *markers):
    nodes = [node for node in local.snapshot() if node.get("package") == local.PKG]
    labels = [node.get(k, "") for node in nodes for k in ("text", "content-desc", "hint")]
    require(all(marker in labels for marker in markers), "Ecran neconfirmat înainte de captură.")
    require(all("@" not in text.replace(local.EMAIL, "") for text in labels),
            "Alt destinatar în captură.")
    require(not any(re.search(r"https?://|token=|vendor-invitation|[a-zA-Z0-9_-]{43}", text, re.I)
                    or local.PASSWORD in text for text in labels)
            and not any(node.get("password") == "true" for node in nodes), "Captură nesigură.")
    c.capture(name)


def no_vendor(viewer):
    me = qa.api._request(viewer, "/me")
    require(me["contexts"]["vendorOrganizations"] is False and not qa.api._request(viewer, BASE)["items"],
            "Acces la organizație înainte de acceptare.")


def open_invitation(link):
    share.private_share(link)
    c.screen("Invitație în echipă")
    c.screen("Folosește contul care a primit invitația în organizația furnizorului.")
    c.click("Verifică invitația")
    c.inspect_text(ORGANIZATION, ROLE_NAME)


def verify_contexts(owner, viewer, user_id, org_id, workspace):
    me = qa.api._request(viewer, "/me")
    require(me["user"]["id"] == user_id and me["contexts"]["vendorOrganizations"] is True
            and me["contexts"]["workspaces"] is True and me["contexts"]["platform"] is False
            and not me["globalCapabilities"], "Contexte incorecte.")
    event, = qa.api._request(viewer, "/workspaces")
    require(event["id"] == workspace and event["title"] == c.TITLE and event["role"] == "couple_owner"
            and "workspace.read" in event["capabilities"], "Rolul din eveniment a fost modificat.")
    organization, = qa.api._request(viewer, BASE)["items"]
    require(organization["id"] == org_id and organization["role"] == ROLE
            and organization["displayName"] == ORGANIZATION and organization["status"] == "ACTIVE"
            and "vendor.organization.read" in organization["capabilities"]
            and not any(permission.endswith(".write") for permission in organization["capabilities"]),
            "Drepturi de furnizor incorecte.")
    members = qa.api._request(owner, BASE + "/" + org_id + "/members")["items"]
    member, = (m for m in members if m["userId"] == user_id)
    require(member["role"] == ROLE and member["status"] == "ACTIVE", "Membru neconfirmat de proprietar.")


def logout():
    c.click("Deconectare")
    for _ in range(30):
        if not login.persistence.preference():
            break
        c.sleep(.2)
    login.qa.no_saved_session()


def cleanup():
    try:
        login.qa.no_saved_session()
        return
    except Exception:
        pass
    c.launch()
    rotation.tap(login.welcome())
    c.screen("Evenimentele mele")
    labels = {node.get("text") for node in local.snapshot() if node.get("package") == local.PKG}
    require(c.TITLE in labels or login.EMPTY in labels, "Identitate neconfirmată la curățare.")
    logout()


def exercise(owner, address, viewer, user_id, initial):
    c.step("M028 · pregătire furnizor privat")
    org = create(owner, BASE, {"displayName": ORGANIZATION, "legalName": ORGANIZATION,
                               "country": "România", "contactEmail": address})
    org_id = str(UUID(org["id"]))
    require(org["displayName"] == ORGANIZATION and org["status"] == "ACTIVE"
            and org["role"] == "vendor_owner", "Organizație incorectă.")
    if MODE == "unavailable":
        import android_vendor_unavailable
        return android_vendor_unavailable.check(sys.modules[__name__], owner, address, viewer, user_id, initial, org_id)
    c.sign_in()
    no_vendor(viewer)

    if MODE == "profiles":
        import android_vendor_profiles
        invitation, link, _ = invite(owner, initial, org_id)
        open_invitation(link)
        capture("M028", ORGANIZATION, ROLE_NAME)
        android_vendor_profiles.check(c)
        c.back()
        c.screen(login.EMPTY)
        no_vendor(viewer)
        preview(viewer, org_id, invitation, link, True)
        logout()
        return
    c.step("M028 · refuz și invalidarea invitației")
    first, declined, messages = invite(owner, initial, org_id)
    preview(viewer, org_id, first, declined, True)
    open_invitation(declined)
    capture("M028", ORGANIZATION, ROLE_NAME)
    c.click("Refuză")
    c.dialog_button("Refuză")
    c.screen(login.EMPTY)
    no_vendor(viewer)
    preview(viewer, org_id, first, declined, False)

    c.step("M028 · anulare și acceptare explicită")
    workspace = team.studio.create_workspace(viewer)
    second, accepted, _ = invite(owner, messages, org_id)
    require(second != first and accepted != declined, "Invitația refuzată a fost reutilizată.")
    open_invitation(accepted)
    c.click("Acceptă invitația")
    c.dialog_button("Anulează")
    no_vendor(viewer)
    preview(viewer, org_id, second, accepted, True)
    c.click("Acceptă invitația")
    c.dialog_button("Acceptă")
    c.screen("Unde vrei să intri?")
    verify_contexts(owner, viewer, user_id, org_id, workspace)
    preview(viewer, org_id, second, accepted, False)

    c.step("M021 · evenimente și organizații autorizate")
    c.controls("Cont de furnizor")
    c.sleep(3.6)
    capture("M021", "Evenimentele mele", "Cont de furnizor", c.TITLE)
    c.click("Cont de furnizor")
    c.controls(ORGANIZATION)
    c.click(ORGANIZATION)
    c.controls("Azi")
    capture("M021-vendor", ORGANIZATION, "Azi")
    c.back()
    c.controls("Înapoi la spațiile mele")
    c.click("Înapoi la spațiile mele")
    c.screen("Unde vrei să intri?")
    c.click("Evenimentele mele")
    c.controls(c.TITLE)
    capture("M021-events", "Evenimentele mele", c.TITLE)
    c.click("Spațiile mele")
    c.screen("Unde vrei să intri?")
    verify_contexts(owner, viewer, user_id, org_id, workspace)
    logout()


def run():
    require(not os.getenv("ADB_TRACE") and local.PKG == share.PKG == "ro.sarbato.mobile.localqa"
            and local.SERIAL == share.local.SERIAL == "emulator-5580" and re.fullmatch(r"a[0-9a-f]{6}@qa\.test", local.EMAIL)
            and login.ADDRESS == local.EMAIL == qa.actions.ADDRESS, "Profil localQa incorect.")
    apk = Path("mobile/android/build/outputs/apk/localQa/Sarbato-localQa.apk")
    package = local.shell("pm", "path", local.PKG).strip().removeprefix(b"package:")
    digest = hashlib.sha256(apk.read_bytes()).hexdigest()
    require(package.endswith(b"/base.apk") and local.shell("sha256sum", package.decode()).split()[0] == digest.encode(),
            "APK instalat diferit.")
    print("Furnizor localQa SHA-256", digest, flush=True)
    c.note("apk", sha256=digest)
    with qa.private_api(journey=True):
        rotation.preflight()
        login.qa.no_saved_session()
        host, port = rotation.API
        require(host == "127.0.0.1" and port != 4000 and qa.api._BASE == f"http://{host}:{port}/api/v1",
                "API privată neidentificată.")
        address = "vendor" + secrets.token_hex(12) + "@qa.test"
        with qa.new_account(address, "Test9" + secrets.token_hex(16), "SERVICE_PROVIDER") as (owner, _, _), \
                qa.new_account(local.EMAIL, local.PASSWORD) as (viewer, user_id, initial):
            try:
                if MODE.startswith("loss-"):
                    import android_vendor_loss
                    android_vendor_loss.check(sys.modules[__name__], MODE[5:], owner, address, viewer, user_id, initial)
                else:
                    with rotation.reverse(port):
                        exercise(owner, address, viewer, user_id, initial)
            except (Exception, SystemExit):
                try:
                    with rotation.reverse(port):
                        cleanup()
                except (Exception, SystemExit):
                    print("Curățarea localQa după întrerupere nu a fost confirmată.", flush=True)
                raise
            finally:
                login.stop_localqa()
    print("PASS M028 · " + MODE if MODE else "PASS M028, M021 · refuz, anulare, acceptare, contexte și drepturi verificate.", flush=True)


if __name__ == "__main__":
    MODE = sys.argv[2] if len(sys.argv) > 2 else ""
    require(MODE in ("", "profiles", "loss-accept", "loss-decline", "unavailable"), "Mod incorect.")
    if MODE:
        ORGANIZATION = "Studio Ritm"
    c.target = Path(sys.argv[1])
    c.target.mkdir(parents=True, exist_ok=False)
    signal.signal(signal.SIGTERM, lambda *_: sys.exit(143))
    try:
        run()
    except (Exception, SystemExit) as exc:
        frames = [str(x.lineno) for x in traceback.extract_tb(exc.__traceback__) if x.filename == __file__ or "android_vendor_" in x.filename or "android_team_checks" in x.filename]
        print("FAIL furnizor", c.stage, type(exc).__name__, "→".join(frames), flush=True)
        sys.exit(1)
    finally:
        if c.target.is_dir():
            with (c.target / "audit.json").open("x", encoding="utf-8") as file:
                json.dump(c.diagnostics, file, ensure_ascii=False, indent=2)
