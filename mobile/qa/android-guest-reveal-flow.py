#!/usr/bin/env python3
"""M286–288. Private manual links, reduced motion and static reveal controls."""
from importlib.util import module_from_spec, spec_from_file_location
import json
from pathlib import Path
import re
import secrets
import signal
import sys
import traceback
from uuid import UUID

from PIL import Image, ImageChops

sys.dont_write_bytecode = True
spec = spec_from_file_location("reveal_links", Path(__file__).with_name("android-invitation-links-flow.py"))
links = module_from_spec(spec)
spec.loader.exec_module(links)
g, c, w, qa, login, require = links.g, links.c, links.w, links.qa, links.login, links.require
# Bind the isolated wedding builder to this run's private Nest instance.
wedding = g.load("android-preflight-flow")
wedding.qa = wedding.model.qa = qa
wedding.c, wedding.w = c, w
c.TITLE = "Ana & Mihai"
g.HEIGHT = 1281
OPEN = "Deschide invitația"
REPLAY = "Revezi deschiderea"
REDUCED = "Panourile invitației · Mișcare redusă"
PARTIAL = "Panourile invitației · Deschidere parțială"
SKIP = "Sari la invitație"
GROUP = "Familia Test"


def fixture(owner, mode):
    base, site = wedding.prepare(owner)
    write = links.options.write
    household = write(owner, base, "/households", dict(name=GROUP, side="COMMON", preferredLanguage="ro"))
    group = str(UUID(household["id"]))
    people = []
    for name in ("Maria", "Andrei"):
        person = write(owner, base, "/guests", dict(householdId=group, firstName=name, lastName="Test",
                       preferredLanguage="ro", side="COMMON", email=None, phone=None, isChild=False,
                       isPlusOne=False, plusOneAllowed=False, needsTransport=False, needsAccommodation=False))
        people.append(str(UUID(person["id"])))
    form = write(owner, base, "/rsvp-form", dict(config=dict(deadline=None, languages=["ro"],
                 attendanceEnabled=True, perEventAttendance=True, allowEdits=True, plusOneQuestion=False,
                 menuSelection=False, allergyCollection=False, accessibilityCollection=False,
                 transportQuestion=False, accommodationQuestion=False, guestMessage=False)), "PUT")
    write(owner, base, "/rsvp-form/publish", {}, version=form["version"])
    experience = dict(opening=mode, enabled=True, replay="first_visit",
                      style="envelope" if mode == "matched" else "split_panels",
                      panelColor="#8B1023", backgroundColor="#FFF9ED", accentColor="#B88630",
                      monogram="A & M", texture="linen", durationMs=2800)
    # M168 is the folded, unmodified Bujor cover. Editor overrides intentionally
    # opt out of this compact treatment to preserve customized lettering.
    settings = (dict(template="bujor", experience=experience) if mode == "matched"
                else dict(site["draft"]["settings"], experience=experience))
    payload = dict(slug=site["slug"], accessPolicy="TOKEN_ONLY", defaultLanguage="ro",
                   availableLanguages=["ro"], document=site["draft"]["document"], settings=settings)
    draft = write(owner, base, "/invitation-site/draft", payload, "PUT", site["version"])
    require(draft["accessPolicy"] == "token_only" and draft["published"] is None
            and draft["id"] == site["id"], "Schița nu este privată.")
    saved = write(owner, base, "/invitation-site/publish", {}, version=draft["version"])
    version = str(UUID(saved["published"]["id"]))
    require(saved["accessPolicy"] == "token_only" and saved["workspaceId"] == base.split("/")[-1]
            and version == draft["draft"]["id"], "Versiune publicată neașteptată.")
    recipients = write(owner, base, "/invitation-recipients", dict(householdIds=[group], guestIds=[],
                                                                 invitationVersionId=version))
    recipient, = recipients["recipientIds"]
    recipient = str(UUID(recipient))
    entry, = write(owner, base, "/invitation-recipients/" + recipient + "/access-links",
                   dict(channels=["MANUAL"]))["items"]
    link = entry["url"]
    require(entry["channel"] == "MANUAL" and re.fullmatch(
        r"http://127\.0\.0\.1:3000/guest\?token=[A-Za-z0-9_-]{43}", link), "Link manual local neconfirmat.")
    public = g.public_read(link, "invitation")
    invitation = public["invitation"]
    require(public["household"]["id"] == group and invitation["baseVersionId"] == version
            and invitation["settings"]["template"] == "bujor" and invitation["document"] == payload["document"]
            and all(invitation["experience"][k] == v for k, v in experience.items())
            and public["interaction"]["shouldPlayReveal"] is True
            and public["interaction"]["invitationOpenedAt"] is None, "Prima vizită sau coperta nu corespunde.")
    return base, group, people, recipient, version, link


def opened(owner, fixture, original=None):
    base, _, _, recipient, version, link = fixture
    public = g.public_read(link, "invitation")
    state = public["interaction"]
    row, = qa.api._request(owner, base + "/invitation-recipients")["items"]
    first = state["invitationOpenedAt"]
    require(public["invitation"]["baseVersionId"] == version and not state["shouldPlayReveal"]
            and first and state["lastAccessedAt"] and (original is None or original == first)
            and row["id"] == recipient and row["openedAt"] == first and row["status"] == "opened"
            and row["lastAccessedAt"] == state["lastAccessedAt"] and row["rsvpCompletedAt"] is None,
            "Prima deschidere sau ultimul acces diferă între invitat și organizator.")
    return first, state["lastAccessedAt"]


def capture(label):
    nodes = c.local.snapshot()
    require({n.get("package") for n in nodes if n.get("package")} == {c.local.PKG}
            and all(not re.search(r"token=|://|@qa\.test", n.get(k, ""), re.I)
                    for n in nodes for k in ("text", "content-desc")), "Captură nesigură.")
    g.capture(label)


def invitation():
    c.screen("Pentru " + GROUP)
    c.controls(c.TITLE)
    nodes = c.rotation.snapshot()
    require(not any(n.get("text") in (OPEN, "Panouri", "Întredeschide", SKIP)
                    or n.get("content-desc", "").startswith("Panourile invitației") for n in nodes),
            "Animația blochează invitația.")


def panel(description):
    deadline = c.monotonic() + 16
    while c.monotonic() < deadline:
        nodes = c.rotation.snapshot()
        matches = [n for n in nodes if n.get("content-desc") == description]
        if matches and not any(n.get("text") == "Panouri" for n in nodes):
            c.local.shell("input", "swipe", "482", "450", "482", "950", "600")
            c.sleep(.45)
            continue
        if len(matches) == 1:
            x, y, right, bottom = map(int, re.findall(r"-?\d+", matches[0].get("bounds")))
            require(0 <= x < right <= 500 and 0 <= y < bottom <= g.HEIGHT and right-x >= 260
                    and bottom-y >= 260, "Panouri în afara ecranului.")
            return x, y, right, bottom
        c.sleep(.25)
    raise c.rotation.Failure("Starea vizuală a panourilor nu este accesibilă.")


def panels(owner, data, first, last):
    g.step("M286 · redare manuală statică, fără animații de sistem")
    c.click(REPLAY)
    bounds = panel(REDUCED)
    capture("M286")
    links.button(OPEN)
    c.click("Întredeschide")
    g.step("M287 · deschidere parțială, închidere și salt")
    require(panel(PARTIAL) == bounds, "Panourile s-au deplasat.")
    capture("M287")
    with Image.open(c.target / "M286.png") as closed, Image.open(c.target / "M287.png") as partial:
        diff = ImageChops.difference(closed.convert("RGB"), partial.convert("RGB")).crop(bounds)
        changed = sum(diff.convert("L").histogram()[20:])
        # Burgundy fixture on cream stock. A moving seal alone must not pass.
        for offset in (.08, .92):
            for image in (closed, partial):
                strip = image.convert("RGB").crop(bounds)
                samples = [strip.getpixel((int(strip.width * offset), int(strip.height * y / 100)))
                           for y in range(28, 73)]
                require(sum(r > g + 35 and r > b + 24 and g < 125 for r, g, b in samples) >= 30,
                        "Marginea panoului lipsește.")
        require(changed > diff.width * diff.height * .04, "Deschiderea nu schimbă imaginea panourilor.")
    c.click("Închide panourile")
    panel(REDUCED)
    c.click("Întredeschide")
    panel(PARTIAL)
    require(opened(owner, data, first)[1] == last, "Redare marcată înainte de finalizare.")
    c.click(SKIP)
    invitation()
    replayed = opened(owner, data, first)[1]
    require(replayed > last, "Saltul nu a fost înregistrat.")
    c.click(REPLAY)
    panel(REDUCED)
    c.click(OPEN)
    invitation()
    require(opened(owner, data, first)[1] > replayed, "Redare manuală neînregistrată.")
    c.note("verified-panels", reduced=True, changed_pixels=changed, animated=False, skipped=True)


def exercise(owner, mode):
    g.step("invitație manuală privată · " + mode)
    data = fixture(owner, mode)
    links.check_state(owner, *data)
    g.share.private_share(data[-1])
    invitation()
    first, last = opened(owner, data)
    if mode == "panels":
        capture("M286-reduced-entry")
        panels(owner, data, first, last)
    else:
        g.step("M288 · deschidere directă și program")
        c.screen("Direct")
        capture("M288")
        c.click("Vezi programul")
        w.wait_page("Ghidul zilei", c.TITLE, GROUP + " · 2 persoane")
        c.back()
        invitation()
    _, last = opened(owner, data, first)
    g.step("redeschidere la rece · " + mode)
    g.share.private_share(data[-1])
    invitation()
    c.controls("Ghidul zilei")
    require(opened(owner, data, first)[1] > last, "Ultimul acces nu a avansat.")
    links.check_state(owner, *data)
    login.qa.no_saved_session()


def run(modes=("panels", "direct"), check=exercise):
    w.installed_apk()
    require(g.share.PKG == c.local.PKG and g.share.local.SERIAL == c.local.SERIAL, "Expeditor QA incorect.")
    with qa.private_api(journey=True):
        c.rotation.preflight(g.HEIGHT)
        login.qa.no_saved_session()
        host, port = c.rotation.API
        require(host == "127.0.0.1" and port != 4000 and qa.api._BASE == f"http://{host}:{port}/api/v1",
                "API privată neidentificată.")
        with c.rotation.reverse(port):
            for mode in modes:
                email = "reveal" + secrets.token_hex(10) + "@qa.test"
                with qa.new_account(email, "Test9" + secrets.token_hex(16)) as (owner, _, messages):
                    try:
                        check(owner, mode)
                        require(qa.inbox(email) == messages, "Email suplimentar în Mailpit.")
                    finally:
                        login.stop_localqa()


if __name__ == "__main__":
    c.target = Path(sys.argv[1])
    c.target.mkdir(parents=True, exist_ok=False)
    signal.signal(signal.SIGTERM, lambda *_: sys.exit(143))
    try:
        modes = {(): ("panels", "direct"), ("direct",): ("direct",), ("panels",): ("panels",)}[tuple(sys.argv[2:])]
        run(modes=modes)
        print("PASS", ", ".join(modes), "fără distribuire sau RSVP.")
    except (Exception, SystemExit) as exc:
        frames = [f.lineno for f in traceback.extract_tb(exc.__traceback__)]
        c.note("failure", error=type(exc).__name__, lines=frames)
        print("FAIL M286–288", c.stage, type(exc).__name__, frames)
        sys.exit(1)
    finally:
        (c.target / "audit.json").write_text(json.dumps(c.diagnostics, ensure_ascii=False, indent=2))
