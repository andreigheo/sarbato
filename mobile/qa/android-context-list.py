#!/usr/bin/env python3
"""M021. One private wedding owner and a read-only role in a second account's organization."""
from importlib.util import module_from_spec, spec_from_file_location
from pathlib import Path
from uuid import UUID
import hashlib
import json
import os
import re
import secrets
import signal
import sys
import traceback

sys.dont_write_bytecode = True
spec = spec_from_file_location("vendor", Path(__file__).with_name("android-vendor-invite-flow.py"))
vendor = module_from_spec(spec)
spec.loader.exec_module(vendor)
c, qa, login, local, rotation, require = vendor.c, vendor.qa, vendor.login, vendor.local, vendor.rotation, vendor.require
c.TITLE = "Ana & Mihai"
vendor.ORGANIZATION = "Studio Ritm"
PROFILE = dict(firstName="Ana", lastName="Dima")
DATE = "2027-09-12"
DAY = "12 septembrie 2027"
CITY = "Brașov"
WELCOME = "Bun venit, Ana!"
QUESTION = "Unde vrei să intri?"
EVENTS = "Evenimentele mele"
VENDOR = "Cont de furnizor"
ORGS = "Organizațiile mele"
SPACES = "Spațiile mele"
CREATE = "Creează un eveniment"
PROFESSIONAL = "Adaugă un profil profesional"
INVITATION = "Deschide o invitație"


def verify(owner, viewer, user_id, org_id, workspace):
    vendor.verify_contexts(owner, viewer, user_id, org_id, workspace)
    user = qa.api._request(viewer, "/me")["user"]
    event, = qa.api._request(viewer, "/workspaces")
    base = "/workspaces/" + workspace
    require(all(user[k] == v for k, v in PROFILE.items()) and user["email"] == local.EMAIL
            and event["eventType"] == "wedding" and event["eventDate"] == DATE and event["location"] == CITY
            and event["status"] == "active" and qa.api._request(viewer, base + "/invitation-site") is None
            and not qa.api._request(viewer, base + "/campaigns")["items"]
            and not qa.api._request(viewer, base + "/invitation-recipients")["items"],
            "Profil, eveniment sau distribuire neașteptată.")
    c.note("verified-contexts", workspaces=1, organizations=1, event_role="couple_owner",
           organization_role=vendor.ROLE, platform=False, recipients=0, campaigns=0)


def prepare(owner, address, viewer, user_id, initial):
    c.step("M021 · nuntă privată și acces de vizualizare la o organizație separată")
    vendor.no_vendor(viewer)
    require(not qa.api._request(viewer, "/workspaces") and not qa.api._request(owner, vendor.BASE)["items"],
            "Contexte preexistente.")
    qa.api._request(viewer, "/me", method="PATCH", csrf=qa.workspace.csrf(viewer), body=PROFILE)
    wedding = vendor.create(viewer, "/workspaces", dict(title=c.TITLE, eventType="wedding",
                            partnerOneName="Ana", partnerTwoName="Mihai", location=CITY,
                            eventDate=DATE, timezone="Europe/Bucharest"))
    workspace = str(UUID(wedding["id"]))
    organization = vendor.create(owner, vendor.BASE, dict(displayName=vendor.ORGANIZATION,
                                 legalName=vendor.ORGANIZATION, country="România", contactEmail=address))
    org_id = str(UUID(organization["id"]))
    require(organization["displayName"] == vendor.ORGANIZATION and organization["role"] == "vendor_owner"
            and organization["status"] == "ACTIVE", "Organizația nu aparține contului de pregătire.")
    invitation, link, messages = vendor.invite(owner, initial, org_id)
    vendor.preview(viewer, org_id, invitation, link, True)
    # Keep the Mailpit token in memory and submit it only to the private API.
    accepted = qa.api._request(viewer, "/vendor-invitations/accept", method="POST", expected=201,
                               csrf=qa.workspace.csrf(viewer), body={"token": link.split("token=", 1)[1]})
    require(accepted["accepted"] is True and accepted["invitationId"] == invitation
            and accepted["vendorOrganizationId"] == org_id and UUID(accepted["membershipId"]).int != 0,
            "Activarea rolului sintetic nu s-a confirmat.")
    verify(owner, viewer, user_id, org_id, workspace)
    return org_id, workspace, messages


def contexts():
    nodes = c.screen(QUESTION)
    texts = [n.get("text") for n in nodes]
    require(all(texts.count(value) == 1 for value in (WELCOME, QUESTION, EVENTS, c.TITLE, VENDOR, ORGS))
            and "Administrarea platformei" not in texts and login.EMPTY not in texts,
            "Contextele afișate diferă de drepturile contului.")
    return nodes


def wedding_list():
    nodes = c.screen(DAY)
    texts = {n.get("text") for n in nodes}
    cards = [[child.get("text") for child in node.iter("node") if child.get("text")]
             for node in nodes if node.get("clickable") == node.get("enabled") == "true"
             and any(child.get("text") == c.TITLE for child in node.iter("node"))]
    require(cards == [[c.TITLE, DAY, CITY, "Proprietar"]] and {EVENTS, "AD"} <= texts
            and not texts.intersection({VENDOR, vendor.ORGANIZATION}),
            "Lista evenimentelor conține date din organizație sau omite nunta.")


def open_contexts():
    c.step("M021 · evenimentele mele, nuntă și revenire")
    c.click(EVENTS)
    wedding_list()
    vendor.capture("M021-events", EVENTS, c.TITLE, DAY, CITY)
    c.click(c.TITLE)
    nodes = c.screen("PLANUL TĂU")
    # eventHeading replaces each detail separator with an ImageSpan. API 35+
    # preserves normal spaces, older versions bind the next word using NBSP.
    separator = " · " if int(local.shell("getprop", "ro.build.version.sdk")) >= 35 else " ·\u00a0"
    subtitle = separator.join(("Nuntă · Proprietar", DAY, CITY))
    headings = [n.get("text") for n in nodes if n.get("class") == "android.widget.TextView" and n.get("text")]
    require(headings[:2] == [c.TITLE, subtitle] and all(n.get("text") != vendor.ORGANIZATION for n in nodes),
            "Eveniment sau rol incorect.")
    vendor.capture("M021-wedding", c.TITLE, "PLANUL TĂU")
    c.back()
    # Clearing the selected event returns a multi-role account to its root selector.
    contexts()
    c.step("M021 · organizația autorizată și revenire la spațiile mele")
    c.click(VENDOR)
    c.controls(vendor.ORGANIZATION)
    vendor.capture("M021-organizations", ORGS, vendor.ORGANIZATION, "Furnizor · Vizualizator")
    c.click(vendor.ORGANIZATION)
    nodes = c.screen("Azi")
    require(not {c.TITLE, "PLANUL TĂU", "Proprietar", "Manager"}.intersection(n.get("text") for n in nodes),
            "Date din nuntă sau rol greșit în organizație.")
    vendor.capture("M021-vendor", vendor.ORGANIZATION, "Azi")
    c.back()
    c.click("Înapoi la spațiile mele")
    contexts()
    c.note("returned", wedding=True, vendor=True)


def secondary_actions():
    c.step("M021 · revenire directă din alegerea tipului de eveniment")
    c.click(CREATE)
    nodes = c.screen("Ce organizezi?")
    require([n.get("text") for n in nodes if n.get("class") == "android.widget.RadioButton"
             and n.get("checked") == "true"] == ["Nuntă"], "Tip inițial incorect.")
    vendor.capture("M021-create-event", "Ce organizezi?", "Continuă")
    c.back()
    contexts()
    vendor.capture("M021-create-back", WELCOME, QUESTION, EVENTS, VENDOR)
    c.step("M021 · schimbarea punctului de intrare după anulare")
    c.click(EVENTS)
    wedding_list()
    c.click(CREATE)
    c.screen("Ce organizezi?")
    c.back()
    wedding_list()
    vendor.capture("M020-create-back", EVENTS, DAY, CITY)
    c.click(SPACES)
    contexts()
    c.step("M021 · revenire fără creare de profil profesional")
    c.click(PROFESSIONAL)
    nodes = c.screen("Profil profesional")
    require(len(rotation.fields(nodes)) >= 2, "Formularul profesional este incomplet.")
    vendor.capture("M021-create-profile", "Profil profesional", "Nume legal", "Nume public")
    c.back()
    contexts()
    c.step("M021 · formular de invitație fără accesarea vreunui link")
    c.click(INVITATION)
    nodes = c.screen("Ai o invitație?")
    field, = rotation.fields(nodes)
    require(field.get("text", "") in ("", field.get("hint"), "Linkul invitației"),
            "Câmpul conține un link preexistent.")
    vendor.capture("M021-open-invitation", "Ai o invitație?", "Linkul invitației")
    c.back()
    contexts()
    c.note("secondary-actions", event_created=False, organization_created=False, opened_link=False)


def exercise(owner, address, viewer, user_id, initial):
    org_id, workspace, messages = prepare(owner, address, viewer, user_id, initial)
    c.step("M021 · cont cu două contexte active la conectare")
    c.sign_in(expected=QUESTION)
    contexts()
    vendor.capture("M021", WELCOME, QUESTION, EVENTS, c.TITLE, VENDOR, ORGS)
    if sys.argv[2:] == ["revocation"]:
        import android_context_revocation
        return android_context_revocation.check(vendor, owner, viewer, user_id, org_id, workspace)
    if sys.argv[2:] == ["profiles"]:
        import android_context_profiles
        android_context_profiles.check(c)
        contexts()
    open_contexts()
    secondary_actions()
    verify(owner, viewer, user_id, org_id, workspace)
    c.step("M021 · recitire la repornire și deconectare")
    login.stop_localqa()
    c.launch()
    rotation.tap(login.welcome())
    contexts()
    vendor.capture("M021-restart", WELCOME, EVENTS, c.TITLE, VENDOR, ORGS)
    verify(owner, viewer, user_id, org_id, workspace)
    vendor.logout()
    login.welcome()
    require(qa.inbox(local.EMAIL) == messages, "Email suplimentar în Mailpit.")
    c.note("verified", restart=True, logout=True, event_created=False, organization_created=False)


def run(scenario):
    require(not os.getenv("ADB_TRACE") and not qa.private_env() and local.PKG == "ro.sarbato.mobile.localqa"
            and local.SERIAL == "emulator-5580" and re.fullmatch(r"a[0-9a-f]{6}@qa\.test", local.EMAIL)
            and login.ADDRESS == local.EMAIL == qa.actions.ADDRESS, "Profil localQa incorect.")
    apk = Path("mobile/android/build/outputs/apk/localQa/Sarbato-localQa.apk")
    package = local.shell("pm", "path", local.PKG).strip().removeprefix(b"package:")
    digest = hashlib.sha256(apk.read_bytes()).hexdigest()
    require(package.endswith(b"/base.apk") and local.shell("sha256sum", package.decode()).split()[0] == digest.encode(),
            "APK instalat diferit.")
    c.note("apk", sha256=digest)
    print("M021 localQa SHA-256", digest, flush=True)
    with qa.private_api(journey=True):
        rotation.preflight(1055)
        login.qa.no_saved_session()
        host, port = rotation.API
        require(host == "127.0.0.1" and port != 4000 and qa.api._BASE == f"http://{host}:{port}/api/v1",
                "API privată neidentificată.")
        address = "vendor" + secrets.token_hex(12) + "@qa.test"
        with qa.new_account(address, "Test9" + secrets.token_hex(16), "SERVICE_PROVIDER") as (owner, _, _), \
                qa.new_account(local.EMAIL, local.PASSWORD) as (viewer, user_id, initial), rotation.reverse(port):
            try:
                scenario(owner, address, viewer, user_id, initial)
            except (Exception, SystemExit):
                try:
                    vendor.cleanup()
                except (Exception, SystemExit):
                    c.note("logout-not-confirmed")
                raise
            finally:
                login.stop_localqa()


if __name__ == "__main__":
    if len(sys.argv) not in (2, 3) or sys.argv[2:] not in ([], ["profiles"], ["revocation"]):
        sys.exit("Utilizare — android-context-list.py OUT [profiles|revocation]")
    c.target = Path(sys.argv[1])
    c.target.mkdir(parents=True, exist_ok=False)
    signal.signal(signal.SIGTERM, lambda *_: sys.exit(143))
    try:
        run(exercise)
        print("PASS M021 · rol retras, acces păstrat la nuntă după repornire." if sys.argv[2:] == ["revocation"]
              else "PASS M021 · două contexte distincte, reveniri fără creare, repornire și deconectare.")
    except (Exception, SystemExit) as exc:
        lines = [f.lineno for f in traceback.extract_tb(exc.__traceback__)]
        c.note("failure", error=type(exc).__name__, lines=lines)
        print("FAIL M021", c.stage, type(exc).__name__, lines)
        sys.exit(1)
    finally:
        (c.target / "audit.json").write_text(json.dumps(c.diagnostics, ensure_ascii=False, indent=2))
