#!/usr/bin/env python3
"""Studio M160–161 and M163–165 with two real draft versions and a private group."""
from copy import deepcopy
from importlib.util import module_from_spec, spec_from_file_location
from pathlib import Path
from urllib.request import Request
from uuid import UUID, uuid4
import json
import signal
import sys
import traceback

sys.dont_write_bytecode = True
spec = spec_from_file_location("model_runner", Path(__file__).with_name("android-budget-flow.py"))
runner = module_from_spec(spec)
spec.loader.exec_module(runner)
c, w, qa, require = runner.c, runner.w, runner.qa, runner.require
HEIGHT = 1056
SUBTITLE, STORY = "AtelierPrincipal", "AtelierPrivat"
GROUP, VARIANT, PERSONAL = "Grupul Verde", "InvitatiVerzi", "AtelierVerde"
CHOICES = ("Paleta de culori", "Fontul titlurilor", "Spațierea", "Modelul de bază")
SITE = "/invitation-site"


def capture(label):
    c.capture(label, HEIGHT)
    c.note("capture", name=label)


def enter_studio():
    runner.login.stop_localqa()
    c.launch()
    c.rotation.tap(runner.login.welcome())
    w.wait_page("Evenimentele mele", c.TITLE)
    c.click(c.TITLE)
    # A resumed draft can push the plan below the first viewport.
    c.controls("PLANUL TĂU")
    w.enter_more()
    c.click("Studio de invitații")


def catalog(name, query):
    c.screen("Biblioteca de modele")
    c.fill("Caută un model", query)
    c.click("Aplică filtrele")
    c.controls(name)
    c.click(name)
    c.controls("Compară și alege elementele")


def draft(owner, base, number):
    site = qa.api._request(owner, base + SITE)
    require(site["workspaceId"] == base.split("/")[-1] and site["status"] == "draft"
            and site["published"] is None and site["accessPolicy"] == "token_only"
            and site["draft"]["versionNumber"] == number, "Schița nu este privată sau versiunea diferă.")
    history = qa.api._request(owner, base + SITE + "/versions")
    require(not history.get("nextCursor") and [row["versionNumber"] for row in history["items"]]
            == list(range(number, 0, -1)) and len({row["contentHash"] for row in history["items"]}) == number
            and history["items"][0]["id"] == site["draft"]["id"], "Istoric incorect.")
    return site


def initial_draft(owner, base):
    enter_studio()
    c.step("M115–117 · filtrare și favorite în cont")
    route = "/me/invitation-favorites"
    initial = qa.api._request(owner, route)
    require(initial["userId"] == runner.current_fixture[0] and not initial["templateIds"], "Favorite inițiale neașteptate.")
    c.screen("Biblioteca de modele")
    c.fill("Caută un model", "nocturne")
    c.click("Aplică filtrele")
    c.controls("Nocturne")
    capture("M115")
    c.click("Nocturne")
    c.screen("Nocturne")
    capture("M117")
    c.click("Salvează modelul")
    c.controls("Elimină din salvate")
    require(qa.api._request(owner, route) == dict(initial, templateIds=["nocturne"]), "Favoritul nu este în cont.")
    enter_studio()
    c.screen("Biblioteca de modele")
    bookmark, = (n for n in c.rotation.snapshot() if n.get("content-desc") == "Doar modele salvate")
    c.rotation.tap(bookmark)
    c.controls("Modele salvate")
    c.controls("Nocturne")
    capture("M116")
    c.click("Nocturne")
    c.click("Elimină din salvate")
    c.controls("Salvează modelul")
    require(qa.api._request(owner, route) == initial and qa.api._request(owner, base + SITE) is None,
            "Eliminarea nu a fost confirmată sau a scris în invitație.")
    c.click("Folosește acest model")
    c.screen("Modificări nesalvate")
    c.click("Copertă")
    c.controls("Numele secțiunii", editor=True)
    c.fill("Subtitlu", SUBTITLE)
    c.click("Aplică modificările")
    c.screen("Modificări nesalvate")
    c.click("Adaugă o secțiune")
    c.screen("Adaugă o secțiune")
    c.click("Poveste")
    c.controls("Numele secțiunii", editor=True)
    c.fill("Text", STORY)
    c.click("Aplică modificările")
    c.screen("Modificări nesalvate")
    require(qa.api._request(owner, base + SITE) is None, "Salvare prematură.")
    c.click("Salvează schița")
    c.screen("Schiță salvată")
    site = draft(owner, base, 1)
    cover, story = site["draft"]["document"]["sections"]
    require(site["draft"]["settings"]["template"] == "nocturne" and cover["type"] == "hero"
            and cover["content"]["names"] == c.TITLE and cover["content"]["subtitle"] == SUBTITLE
            and story["type"] == "story" and story["content"]["body"] == STORY,
            "Conținutul inițial nu corespunde.")
    return site


def choices(*values):
    for label, value in zip(CHOICES, values, strict=True):
        node = c.controls(label)
        require(node.get("checkable") == "true" and node.get("checked") == str(value).lower(),
                "Selecția elementelor diferă.")


def compare():
    c.click("Compară și alege elementele")
    w.wait_page("Compară modelele", "Înainte", "După")
    choices(True, True, True, False)
    c.click("Fontul titlurilor")
    c.click("Spațierea")
    choices(True, False, False, False)


def ready_preview(device, marker):
    nodes = w.wait_page("Previzualizare", "Telefon", "Tabletă", "Calculator", marker)
    selected = [node.get("text") for node in nodes if node.get("selected") == "true"
                and node.get("text") in ("Telefon", "Tabletă", "Calculator")]
    require(selected == [device], "Este activ alt format de previzualizare.")
    c.sleep(.55)


def verify_partial(first, second):
    catalog_path = Path(__file__).resolve().parents[1] / "android/src/main/assets/catalog.json"
    reference, = (m["design"] for m in json.loads(catalog_path.read_text()) if m["id"] == "minimal")
    expected = deepcopy(first["draft"]["settings"])
    style = expected["editorStyle"]
    require(all(reference[k] != style[k] for k in ("template", "headingFont", "spacing", "accent")),
            "Modelele nu mai diferențiază toate opțiunile.")
    for key in ("accent", "background", "surface", "text"):
        expected["colors"][key] = style[key] = reference[key]
    style["palette"] = reference["palette"]
    require(first["id"] == second["id"] and second["version"] == first["version"] + 1
            and second["draft"]["id"] != first["draft"]["id"]
            and second["draft"]["document"] == first["draft"]["document"]
            and second["draft"]["settings"] == expected, "S-a modificat altceva în afara paletei.")
    c.note("verified", versions=2, changed="palette", preserved=["font", "spacing", "template", "document"])


def select_palette(owner, base, first):
    c.click("Schimbă modelul")
    catalog("Minimal contemporan", "minimal")
    capture("M160")
    compare()
    capture("M161")
    for action in ("Vezi invitația actuală", "Previzualizează selecția"):
        c.click(action)
        ready_preview("Telefon", "Ecran îngust")
        c.controls(SUBTITLE)
        c.back()
        w.wait_page("Compară modelele", "Înainte", "După")
        choices(True, False, False, False)
    c.back()
    c.screen("Minimal contemporan")
    c.back()
    c.screen("Biblioteca de modele")
    c.back()
    c.screen("Schiță salvată")
    require(draft(owner, base, 1) == first, "Revenirea din comparație a modificat invitația.")
    c.step("M161 · validare și aplicare selectivă")
    c.click("Schimbă modelul")
    catalog("Minimal contemporan", "minimal")
    compare()
    c.click("Paleta de culori")
    choices(False, False, False, False)
    c.click("Aplică selecția")
    c.screen("Alege cel puțin un element.")
    c.dialog_button("Am înțeles")
    c.click("Paleta de culori")
    choices(True, False, False, False)
    c.click("Aplică selecția")
    c.screen("Modificări nesalvate")
    require(draft(owner, base, 1) == first, "Aplicarea locală a scris pe server.")
    c.click("Salvează schița")
    c.screen("Schiță salvată")
    second = draft(owner, base, 2)
    verify_partial(first, second)
    return second


def audience_fixture(owner, base, second):
    # NestJS requires a published version and published variant for assignment.
    # No contact details, guest grants, distribution, QR generation or guest requests.
    def write(path, data, method="POST", version=None):
        headers = {"Content-Type": "application/json", "X-CSRF-Token": qa.workspace.csrf(owner)}
        if method == "POST":
            headers["Idempotency-Key"] = str(uuid4())
        if version is not None:
            headers["If-Match"] = str(version)
        request = Request(qa.api._BASE + base + path, method=method, headers=headers,
                          data=json.dumps(data).encode())
        with owner.open(request, timeout=16) as response:
            require(response.status == (201 if method == "POST" else 200), "Datele de grup nu au fost salvate.")
            return json.load(response)["data"]

    group = write("/households", {"name": GROUP, "side": "COMMON", "preferredLanguage": "ro"})
    household = str(UUID(group["id"]))
    guests = set()
    for first in ("Ana", "Mihai"):
        guest = write("/guests", dict(firstName=first, lastName="Test", householdId=household,
                                      side="COMMON", preferredLanguage="ro", phone=None, email=None,
                                      isChild=False, isPlusOne=False, plusOneAllowed=False,
                                      needsTransport=False, needsAccommodation=False))
        guests.add(str(UUID(guest["id"])))
    form = write("/rsvp-form", {"config": dict(
        deadline=None, languages=["ro"], attendanceEnabled=True, perEventAttendance=True, allowEdits=True,
        plusOneQuestion=False, menuSelection=False, allergyCollection=False, accessibilityCollection=False,
        transportQuestion=False, accommodationQuestion=False, guestMessage=False)}, "PUT")
    write("/rsvp-form/publish", {}, version=form["version"])
    hero = second["draft"]["document"]["sections"][0]["id"]
    overrides = {"document": {"sections": [{"id": hero, "content": {"subtitle": PERSONAL}}]}}
    variant = write(SITE + "/variants", {"name": VARIANT, "code": "grup-verde", "overrides": overrides})
    variant_id = str(UUID(variant["id"]))
    require(variant["invitationSiteId"] == second["id"] and variant["draft"]["overrides"] == overrides,
            "Varianta nu aparține schiței.")
    try:
        site = write(SITE + "/publish", {}, version=second["version"])
        require(site["accessPolicy"] == "token_only" and site["published"]["id"] == second["draft"]["id"]
                and site["publication"]["variantCount"] == 1, "Altă versiune sau politică de acces.")
        recipients = write("/invitation-recipients", dict(householdIds=[household], guestIds=[],
                           invitationVersionId=site["published"]["id"], invitationVariantId=variant_id))
        recipient, = recipients["recipientIds"]
    finally:
        current = qa.api._request(owner, base + SITE)
        if current["id"] == second["id"] and current["status"] == "published":
            result = write(SITE + "/unpublish", {}, version=current["version"])
            require(result["status"] == "unpublished", "Retragerea publicării locale nu s-a confirmat.")
    return household, guests, str(UUID(recipient)), variant_id


def audit(owner, base, second, identity):
    household, guests, recipient, variant = identity
    site = qa.api._request(owner, base + SITE)
    target, = qa.api._request(owner, base + "/invitation-recipients")["items"]
    group, = qa.api._request(owner, base + "/rsvp-dashboard")["items"]
    require(site["id"] == second["id"] and site["status"] == "unpublished" and site["accessPolicy"] == "token_only"
            and all(site["draft"][k] == second["draft"][k] for k in ("id", "document", "settings", "contentHash"))
            and target["id"] == recipient and target["householdId"] == group["householdId"] == household
            and target["invitationSiteId"] == site["id"] and target["invitationVariantId"] == variant
            and target["invitationVersionId"] == site["draft"]["id"] and not target["activeLinks"]
            and all(target[k] is None for k in ("openedAt", "lastAccessedAt", "rsvpCompletedAt"))
            and group["submission"] is None and {m["guestId"] for m in group["members"]} == guests
            and len(guests) == 2 and all(m["status"] == "no_response" and m["responses"]
                                         and all(r["attendance"] is None for r in m["responses"])
                                         for m in group["members"])
            and not qa.api._request(owner, base + "/campaigns")["items"],
            "Previzualizarea a modificat invitația sau a creat acces ori un răspuns.")
    c.note("private-preview", recipients=1, links=0, access=False, rsvp=False, campaigns=0)
    return site, target, qa.api._request(owner, base + SITE + "/variants")["items"]


def previews():
    c.step("M163 · telefon și ecran îngust")
    c.click("Previzualizează")
    ready_preview("Telefon", "Ecran îngust")
    c.controls(SUBTITLE)
    capture("M163")
    c.click("Ecran îngust")
    ready_preview("Telefon", "Lățime completă")
    c.controls(SUBTITLE)
    capture("M163-narrow")
    c.click("Lățime completă")
    ready_preview("Telefon", "Ecran îngust")
    c.step("M164 · tabletă și revenire la telefon")
    c.click("Tabletă")
    ready_preview("Tabletă", "Previzualizare la lățimea de 768 de unități, micșorată pentru telefon.")
    c.controls(SUBTITLE)
    capture("M164")
    c.controls(STORY)
    c.click("Telefon")
    ready_preview("Telefon", "Ecran îngust")
    c.controls(SUBTITLE)
    c.back()
    c.screen("Schiță salvată")

    c.step("M165 · suprascriere de grup și revenire la conținutul principal")
    c.click("Previzualizare pentru grup")
    w.wait_page("Previzualizare pentru grup", GROUP, VARIANT)
    capture("M165")
    c.click(GROUP)
    ready_preview("Telefon", "Ecran îngust")
    c.controls(PERSONAL)
    require(not any(n.get("text") == SUBTITLE for n in c.local.snapshot()), "Subtitlu de bază rămas în variantă.")
    capture("M165-variant")
    c.controls(STORY)
    c.back()
    w.wait_page("Previzualizare pentru grup", GROUP, VARIANT)
    c.back()
    c.screen("Schiță salvată")
    c.click("Previzualizează")
    ready_preview("Telefon", "Ecran îngust")
    c.controls(SUBTITLE)
    require(not any(n.get("text") == PERSONAL for n in c.local.snapshot()), "Varianta a schimbat invitația de bază.")
    c.back()
    c.screen("Schiță salvată")


def exercise(owner):
    c.sign_in()
    base, grants = w.prepare(owner, dated=True)
    require({"invitation.read", "invitation.write", "invitation.publish", "invitation.manage_recipients",
             "rsvp.configure", "rsvp.read", "guest.write"} <= grants, "Acces Studio incomplet.")
    c.step("M160 · schiță privată cu două secțiuni")
    first = initial_draft(owner, base)
    c.step("M161 · comparație fără scriere")
    second = select_palette(owner, base, first)
    enter_studio()
    c.screen("Schiță salvată")
    c.controls("Nocturne")
    require(draft(owner, base, 2) == second, "Altă schiță după repornire.")
    c.step("M165 · variantă sintetică fără acces public")
    identity = audience_fixture(owner, base, second)
    baseline = audit(owner, base, second, identity)
    enter_studio()
    c.screen("Schiță salvată")
    previews()
    require(audit(owner, base, second, identity) == baseline, "Previzualizarea a modificat datele grupului.")
    enter_studio()
    c.screen("Schiță salvată")
    c.click("Copertă")
    require(c.controls("Subtitlu", editor=True).get("text") == SUBTITLE, "Conținut schimbat după repornire.")
    c.back()
    c.screen("Schiță salvată")
    require(audit(owner, base, second, identity) == baseline, "Modificări după repornire.")
    c.back()
    c.controls("PLANUL TĂU")
    c.click("Schimbă evenimentul")
    w.wait_page("Evenimentele mele", c.TITLE)
    c.click("Deconectare")
    runner.login.welcome()
    runner.login.qa.no_saved_session()


if __name__ == "__main__":
    c.target = Path(sys.argv[1])
    c.target.mkdir(parents=True, exist_ok=False)
    signal.signal(signal.SIGTERM, lambda *_: sys.exit(143))
    try:
        runner.run(exercise, HEIGHT)
        print("PASS M160–161, M163–165 · paletă, persistență, telefon, tabletă și grup fără acces.")
    except (Exception, SystemExit) as exc:
        frames = [f.lineno for f in traceback.extract_tb(exc.__traceback__)]
        c.note("failure", error=type(exc).__name__, lines=frames)
        print("FAIL modele", c.stage, type(exc).__name__, frames)
        sys.exit(1)
    finally:
        (c.target / "audit.json").write_text(json.dumps(c.diagnostics, ensure_ascii=False, indent=2))
