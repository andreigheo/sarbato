#!/usr/bin/env python3
"""M256–258. Read-only team and plan, reversible contact edits in one fresh QA organization."""
from importlib.util import module_from_spec, spec_from_file_location
import json
from pathlib import Path
import re
import secrets
import signal
import sys
from time import monotonic, sleep
import traceback
from urllib.request import Request

sys.dont_write_bytecode = True
spec = spec_from_file_location("contact_fixture", Path(__file__).with_name("android-vendor-offer-flow.py"))
fixture = module_from_spec(spec)
spec.loader.exec_module(fixture)
runner, c, w, qa, require = fixture.runner, fixture.c, fixture.w, fixture.qa, fixture.require
HEIGHT, NAME = 1056, fixture.ORG
MENU, TEAM, FORM = "Meniu furnizor", "Echipa organizației", "Datele organizației"
CONTACT, WEBSITE = "Email de contact", "Site web"
SAVE, QUESTION = "Salvează modificările", "Actualizezi datele organizației?"
PLAN = "Abonamentul organizației"
EMAIL = "contact" + secrets.token_hex(5) + "@qa.test"
URL = "https://atelier.example.test"


def menu():
    return w.wait_page(MENU, "Furnizor · " + NAME, "Proprietar")


def team(capture=False):
    c.click(TEAM)
    for iteration in range(2):
        nodes = w.wait_page(TEAM, NAME, "Membri activi · 1")
        controls = c.inspect_controls(("Test Mobil · Tu", "Proprietar · Activ", "Reîncarcă echipa"), nodes)
        require(not c.rotation.fields(nodes) and not any("@" in n.get("text", "") for n in nodes)
                and not any(n.get("text", "").startswith(("Invită", "Elimină", "Suspendă")) for n in nodes),
                "Controale de editare sau email în ecranul echipei.")
        if iteration == 0:
            c.rotation.tap(controls["Reîncarcă echipa"])
        elif capture:
            c.capture("M256-team", HEIGHT)
    c.back()
    menu()


def contact(email, site):
    nodes = w.wait_page(FORM, NAME, "România · Proprietar", "Nume afișat")
    c.inspect_controls(("Nume afișat", CONTACT, WEBSITE, SAVE), nodes)
    # Never put email addresses in a capture or the control names in the audit.
    fields = c.rotation.fields(nodes)
    if len(fields) != 3:
        fields = [c.controls(label, editor=True) for label in ("Nume afișat", CONTACT, WEBSITE)]
    require([n.get("text", "") for n in fields] == [NAME, email, site], "Datele afișate diferă de organizație.")


def change(label, before, after):
    choices = {CONTACT: (runner.local.EMAIL, EMAIL), WEBSITE: ("", URL)}
    require((before, after) in (choices[label], choices[label][::-1]), "Valoare de contact neautorizată.")
    node = c.controls(label, editor=True)
    require(node.get("text", "") == before, "Valoarea anterioară diferă.")
    c.rotation.tap(node)
    sleep(.3)
    if before:
        c.local.shell("input", "keyevent", "KEYCODE_MOVE_END", *(["KEYCODE_DEL"] * len(before)))
    if after:
        c.local.shell("input", "text", after)
    sleep(.3)
    if b"mInputShown=true" in c.local.shell("dumpsys", "input_method"):
        c.back()
    require(c.controls(label, editor=True).get("text", "") == after, "Valoarea introdusă diferă.")


def confirm(accept):
    c.click(SAVE)
    nodes = c.screen(QUESTION)
    require(any(n.get("text") == NAME for n in nodes), "Confirmare pentru altă organizație.")
    c.dialog_button("Salvează" if accept else "Anulează")


def exercise(owner):
    c.sign_in()
    workspace, _ = w.prepare(owner)
    identifier = fixture.organization(owner)
    base = fixture.vendor.BASE + "/" + identifier
    user_id, handle, _ = runner.current_fixture
    original_email = runner.local.EMAIL
    require(owner is handle and re.fullmatch(r"a[0-9a-f]{6}@qa\.test", original_email)
            and re.fullmatch(r"StudioQA[0-9a-f]{8}", NAME) and not qa.inbox(EMAIL),
            "Conturile nu aparțin probei private.")

    def get(route=""):
        return qa.api._request(owner, base + route)

    initial = get()
    permissions = {"vendor.organization.read", "vendor.organization.write", "vendor.members.read",
                   "vendor.profile.read", "vendor.subscription.read"}
    require(initial["id"] == identifier and initial["role"] == "vendor_owner" and initial["status"] == "ACTIVE"
            and permissions <= set(initial["capabilities"]) and initial["displayName"] == initial["legalName"] == NAME
            and initial["contactEmail"] == original_email and initial["websiteUrl"] is None
            and initial["country"] == "România" and initial["profile"] is None,
            "Organizația sintetică sau accesul nu corespunde.")
    members = get("/members")
    member, = members["items"]
    require(member["userId"] == str(user_id) and member["name"] == "Test Mobil" and member["email"] == original_email
            and member["role"] == "vendor_owner" and member["status"] == "ACTIVE", "Proprietar neașteptat.")
    subscription = get("/subscription")
    require(subscription["vendorOrganizationId"] == identifier, "Abonament străin.")
    replacement = dict(contactEmail=EMAIL, websiteUrl=URL)
    previous = dict(contactEmail=original_email, websiteUrl=None)

    def verify(expected, writes):
        state = get()
        version = initial["version"] + writes
        require(state == dict(initial, **expected, version=version, updatedAt=state["updatedAt"]),
                "Modificări suplimentare ale organizației.")
        current = get("/subscription")
        require(all(subscription.get(k) == current.get(k) for k in (
            "vendorOrganizationId", "planId", "priceId", "status", "version"))
            and get("/members") == members and get("/profile") is None
            and not get("/rfqs")["items"] and not get("/offers")["items"] and not qa.inbox(EMAIL),
            "Echipa, profilul sau abonamentul s-au schimbat ori există mesaje.")
        workspace_data = qa.api._request(owner, workspace + "/bootstrap")
        require(workspace_data["workspace"]["id"] == workspace.split("/")[-1]
                and workspace_data["workspace"]["title"] == c.TITLE
                and workspace_data["subscription"]["plan"] == "FREE"
                and qa.api._request(owner, "/me")["user"]["email"] == original_email,
                "Au fost schimbate contul sau conferința organizatorului.")
        c.note("verified", writes=writes, members=1, profile=False, subscription="unchanged")

    def commit(values, writes):
        confirm(True)
        deadline = monotonic() + 16
        while get()["version"] == initial["version"] + writes - 1 and monotonic() < deadline:
            sleep(.25)
        verify(values, writes)
        contact(values["contactEmail"], values["websiteUrl"] or "")
        c.back()
        menu()

    c.step("M256 · proprietarul organizației și reîncărcarea echipei")
    fixture.restore()
    c.capture("M247", HEIGHT)
    c.click("Mai mult")
    nodes = menu()
    c.capture("M256", HEIGHT)
    c.inspect_controls(("Recenzii", PLAN, FORM, TEAM), nodes)
    c.capture("M256-management", HEIGHT)
    team(capture=True)
    verify(previous, 0)
    c.step("M256 · anularea confirmării păstrează formularul, fără scriere")
    c.click(FORM)
    contact(original_email, "")
    change(CONTACT, original_email, EMAIL)
    change(WEBSITE, "", URL)
    try:
        confirm(False)
        c.screen(SAVE, "Button")
        require(c.controls(CONTACT, editor=True).get("text") == EMAIL
                and c.controls(WEBSITE, editor=True).get("text") == URL, "Anularea a șters valorile completate.")
        verify(previous, 0)
        c.step("M256 · salvare și recitire după repornire")
        commit(replacement, 1)
        fixture.restore()
        c.click("Mai mult")
        menu()
        c.click(FORM)
        contact(EMAIL, URL)
        c.back()
        menu()
        c.step("M258 · verificarea separării între contact și facturare")
        c.click(PLAN)
        detail = "Abonamentul aparține organizației " + NAME + " și se facturează separat de serviciile evenimentelor."
        w.wait_page("Abonament furnizor", detail)
        c.capture("M258-contact", HEIGHT)
        c.click("Date de facturare")
        nodes = w.wait_page("Date de facturare", "Denumire legală")
        c.inspect_controls(("Denumire legală", "Țară", "Email de facturare nou"), nodes)
        require(c.controls("Email de facturare nou", editor=True).get("text", "") == "",
                "Contactul a populat datele de facturare.")
        c.back()
        w.wait_page("Abonament furnizor", detail)
        c.back()
        menu()
        verify(replacement, 1)
        c.step("M256 · restaurarea emailului și eliminarea site-ului temporar")
        c.click(FORM)
        contact(EMAIL, URL)
        change(CONTACT, EMAIL, original_email)
        change(WEBSITE, URL, "")
        commit(previous, 2)
    finally:
        # A failed run may restore only its own exact intermediate revision.
        current = get()
        if current == dict(initial, **replacement, version=initial["version"]+1, updatedAt=current["updatedAt"]):
            request = Request(qa.api._BASE + base, method="PATCH", data=json.dumps(previous).encode(),
                              headers={"Content-Type": "application/json", "If-Match": str(current["version"]),
                                       "X-CSRF-Token": qa.workspace.csrf(owner)})
            with owner.open(request, timeout=16) as response:
                require(response.status == 200, "Restaurarea organizației a eșuat.")
            c.note("contact-restored-after-failure")
            verify(previous, 2)
    fixture.restore()
    c.click("Mai mult")
    menu()
    c.click(FORM)
    contact(original_email, "")
    c.back()
    menu()
    team()
    verify(previous, 2)
    w.assert_empty(owner, workspace)
    c.click("Deconectare")
    runner.login.welcome()
    runner.login.qa.no_saved_session()


if __name__ == "__main__":
    c.target = Path(sys.argv[1])
    c.target.mkdir(parents=True, exist_ok=False)
    signal.signal(signal.SIGTERM, lambda *_: sys.exit(143))
    try:
        runner.run(exercise, HEIGHT)
        print("PASS M256/M258 · echipă în citire, contact restaurat, facturare și profil separate.")
    except (Exception, SystemExit) as exc:
        frames = [f.lineno for f in traceback.extract_tb(exc.__traceback__)]
        c.note("failure", error=type(exc).__name__, lines=frames)
        print("FAIL contact furnizor", c.stage, type(exc).__name__, frames)
        sys.exit(1)
    finally:
        (c.target / "audit.json").write_text(json.dumps(c.diagnostics, ensure_ascii=False, indent=2))
