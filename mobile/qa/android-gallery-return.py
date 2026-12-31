#!/usr/bin/env python3
"""G07. Resume one guest activity across album withdrawal, API outage and link expiry."""
from contextlib import contextmanager
from http.client import HTTPConnection
from importlib.util import module_from_spec, spec_from_file_location
from pathlib import Path
from time import monotonic, sleep
from urllib.parse import urlsplit
from uuid import UUID
import json
import os
import re
import signal
import sys
import traceback

sys.dont_write_bytecode = True
spec = spec_from_file_location("guide", Path(__file__).with_name("android-guest-guide-flow.py"))
guide = module_from_spec(spec)
spec.loader.exec_module(guide)
gallery, g, c, w, qa = guide.gallery, guide.g, guide.c, guide.w, guide.qa
runner, require, local = gallery.runner, c.require, c.local
resume = gallery.load("android-guest-return")
resume.c, resume.local, resume.require = c, local, require
g.ILLUSTRATED = False
HEIGHT = 1055
VIEWER = "Grupul Indigo"
NAME = "Irina Test"
PHOTO, ALBUM = gallery.PHOTO, gallery.ALBUM
REPORT = "Raportează fotografia"
EMPTY = "Nu sunt încă fotografii."
RETRY = "Reîncarcă"


@contextmanager
def api_unreachable():
    # Remove only this run's dedicated API relay. The MinIO mapping stays intact.
    port, relay = c.rotation.DEVICE_PORT, f"tcp:{c.rotation.API[1]}"

    def routes():
        return [r.split()[-2:] for r in local.adb("reverse", "--list").decode().splitlines()
                if len(r.split()) >= 2 and r.split()[-2] == port]

    require(port != relay and routes() == [[port, relay]], "Releu privat neidentificat.")
    try:
        local.adb("reverse", "--remove", port)
        c.rotation.port_free()
        sleep(7)  # let idle HTTP connections close
        yield
        c.rotation.port_free()
    finally:
        if not routes():
            local.adb("reverse", "--no-rebind", port, relay)
        require(routes() == [[port, relay]], "Releul privat nu a fost restabilit.")
        c.note("relay-restored")


def denied(link, endpoint, status):
    # Independent guest session. Never follow, print or save a signed preview URL.
    host, port = c.rotation.API
    require(host == "127.0.0.1" and port != 4000, "API privată neidentificată.")
    connection = HTTPConnection(host, port, timeout=16)
    try:
        connection.request("GET", "/api/v1/guest/" + endpoint + "?" + urlsplit(link).query)
        response = connection.getresponse()
        require(response.status == status, "Refuzul accesului nu a fost confirmat.")
        data = json.load(response)
        require(isinstance(data, dict) and not {"items", "url", "data", "household"}.intersection(data)
                and (status != 401 or data.get("code") == "TOKEN_INVALID"), "Refuz incorect.")
    finally:
        connection.close()


def visitor(write, version):
    # The uploader is entitled to a separate private preview even after withdrawal.
    group = str(UUID(write("/households", dict(name=VIEWER, side="COMMON", preferredLanguage="ro"))["id"]))
    first, last = NAME.split()
    person = write("/guests", dict(householdId=group, firstName=first, lastName=last, side="COMMON",
                   preferredLanguage="ro", isChild=False, isPlusOne=False, plusOneAllowed=False,
                   needsTransport=False, needsAccommodation=False, email=None, phone=None))
    recipient, = write("/invitation-recipients", dict(householdIds=[group], guestIds=[],
                       invitationVersionId=version))["recipientIds"]
    recipient = str(UUID(recipient))
    grant, = write(f"/invitation-recipients/{recipient}/access-links", dict(channels=["MANUAL"]))["items"]
    link = grant["url"]
    require(grant["channel"] == "MANUAL" and re.fullmatch(
        r"http://127\.0\.0\.1:3000/guest\?token=[A-Za-z0-9_-]{43}", link), "Link neconfirmat.")
    bootstrap = g.public_read(link, "rsvp/bootstrap")
    require(bootstrap["household"]["id"] == group and [v["id"] for v in bootstrap["household"]["members"]]
            == [person["id"]] and bootstrap["rsvp"]["submissionId"] is None, "Grup incorect.")
    return group, person["id"], recipient, link


def exercise(owner):
    base, author, people, _, version, source = g.fixture(owner)
    grants = runner.test_plan(owner, base, "PRO")
    require({"guest_moment.read", "guest_moment.moderate", "gallery.read", "gallery.write",
             "gallery.publish", "wedding_day.read", "guest.read"} <= grants, "Acces incomplet.")

    def get(path):
        return qa.api._request(owner, base + path)["items"]

    def write(path, data, expected=None, method="POST"):
        return guide.write(owner, base, path, data, expected, method)

    c.step("G07 · fotografie sintetică, două grupuri și un album restrâns")
    group, person, recipient, link = visitor(write, version)
    workspace = str(UUID(base.split("/")[-1]))
    event, = g.public_read(source, "invitation")["events"]
    require(author != group and event["title"] == w.SESSION and not get("/guest-moments")
            and not get("/galleries"), "Date preexistente sau grup greșit.")
    event_id = str(UUID(event["id"]))
    photo = gallery.upload(source, workspace, event_id, people[0])
    preview = f"moments/{photo}/preview"
    deadline = monotonic() + 120
    while True:
        pending, = get("/guest-moments")
        if pending["status"] == "PENDING_REVIEW":
            break
        require(pending["status"] not in ("REJECTED", "DELETED") and monotonic() < deadline,
                "Scanarea fotografiei nu a reușit.")
        sleep(2)
    media = pending["media"]
    require(pending["id"] == photo and pending["householdId"] == author and pending["caption"] == PHOTO
            and media["moderationStatus"] == "AUTOMATED_SAFE" and media["derivativeAvailable"]
            and (media["width"], media["height"]) == (160, 90), "Fotografie neconfirmată.")
    write(f"/guest-moments/{photo}/transitions", dict(transition="APPROVE", reason="ImagineTest"),
          pending["version"])
    album = write("/galleries", dict(name=ALBUM, weddingEventId=event_id, visibility="HOUSEHOLDS",
                                     householdIds=[group]))
    album_id = str(UUID(album["id"]))
    route = "/galleries/" + album_id
    saved = write(route + "/items", dict(guestMomentIds=[photo]), album["version"], "PUT")
    require(saved["status"] == "DRAFT" and not gallery.guest_call(link, "gallery")["items"],
            "Album expus înaintea publicării.")
    current_version = saved["version"]

    def publish(visible):
        nonlocal current_version
        write(route + ("/publish" if visible else "/unpublish"), {}, current_version)
        row, = get("/galleries")
        require(row["id"] == album_id and row["householdIds"] == [group] and row["visibility"] == "HOUSEHOLDS"
                and row["version"] == current_version + 1 and row["status"] == ("PUBLISHED" if visible else "DRAFT"),
                "Starea albumului nu corespunde.")
        current_version = row["version"]
        rows = gallery.guest_call(link, "gallery")["items"]
        require(not gallery.guest_call(source, "gallery")["items"], "Album expus celuilalt grup.")
        if visible:
            collection, = rows
            item, = collection["items"]
            require(collection["id"] == album_id and item["moment"]["id"] == photo and
                    item["moment"]["caption"] == PHOTO and item["media"]["derivativeAvailable"],
                    "Fotografia publicată nu este cea așteptată.")
        else:
            require(not rows, "Album vizibil după retragere.")
            denied(link, preview, 404)
        c.note("album", visible=visible, version=current_version)

    publish(True)
    g.share.private_share(link, allow_resume=True)
    c.screen("Pentru " + VIEWER)
    task, identity = resume.activity(True), resume.instance(False)

    def background():
        local.shell("input", "keyevent", "KEYCODE_HOME")
        resume.activity(False, task)
        resume.instance(True, identity)

    def foreground():
        resume.activity(False, task)
        resume.instance(True, identity)
        local.shell("am", "task", "focus", task[1].decode("ascii"))
        resume.activity(True, task)
        resume.instance(False, identity)

    forbidden = (VIEWER, NAME, g.GROUP, *g.NAMES, group, person, recipient, version, workspace, c.TITLE,
                 w.SESSION, PHOTO, ALBUM, photo, album_id, REPORT, "Ghidul zilei", "Confirmă prezența")
    violations = []

    def inspect(nodes):
        fields = [n.get(key, "").casefold() for n in nodes for key in ("text", "content-desc", "hint")]
        require(not any(value.casefold() in field for value in ("token=", "://", link.split("=")[1],
                        source.split("=")[1]) for field in fields), "Adresă privată vizibilă.")
        return any(v.casefold() in field for v in forbidden for field in fields)

    def visible(name, picture=False):
        nodes = c.screen(PHOTO if picture else "Galerie")
        inspect(nodes)
        if picture:
            image, = [n for n in nodes if n.get("class") == "android.widget.ImageView" and
                      n.get("content-desc") == PHOTO]
            x, y, right, bottom = map(int, re.findall(r"\d+", image.get("bounds")))
            require(right - x >= 150 and bottom - y >= 80 and any(n.get("text") == REPORT for n in nodes),
                    "Fotografie absentă sau inaccesibilă.")
        else:
            require({PHOTO, ALBUM, "Actualizează"} <= {n.get("text") for n in nodes}, "Album incomplet.")
        c.capture(name, HEIGHT)
        c.note(name, same_instance=True, picture=picture)

    def protected(name, *markers):
        foreground()
        deadline = monotonic() + 24
        while monotonic() < deadline:
            nodes = c.rotation.snapshot()
            if inspect(nodes):
                # Only synthetic content. Preserve independent evidence on a vulnerable APK.
                c.capture(name + "-exposed", HEIGHT)
                c.note(name, same_instance=True, exposed=True)
                violations.append(name)
                return False
            if set(markers) <= {n.get("text") for n in nodes}:
                c.capture(name, HEIGHT)
                c.note(name, same_instance=True, exposed=False)
                return True
            sleep(.25)
        raise c.rotation.Failure("Starea protejată nu a fost confirmată.")

    c.step("G07 · revenire în lista publicată, apoi retragerea albumului")
    c.click("Ghidul zilei")
    c.screen("Ghidul zilei")
    c.click("Fotografii")
    c.screen("Fotografii")
    c.click("Galeria publicată")
    visible("list")
    background()
    foreground()
    visible("list-resumed")
    background()
    publish(False)
    protected("list-withdrawn", "Galerie", EMPTY)
    publish(True)
    c.click("Actualizează")
    c.controls(PHOTO)
    with gallery.storage.local_storage():
        c.step("G07 · fotografia deschisă, revenire valabilă și retragerea albumului")
        c.click(PHOTO)
        visible("photo", True)
        background()
        foreground()
        visible("photo-resumed", True)
        background()
        publish(False)
        restored_list = protected("photo-withdrawn", "Galerie", EMPTY)
        publish(True)
        if not restored_list:
            c.back()
            c.screen("Galerie")
        c.click("Actualizează")
        c.click(PHOTO)
        visible("photo-republished", True)
        before = get("/galleries"), get("/guest-moments")
        c.step("G07 · revenire fără conexiune la API și reîncărcare")
        background()
        with api_unreachable():
            offline = protected("offline", "Invitație indisponibilă", RETRY)
        if offline:
            c.click(RETRY)
        visible("photo-online", True)
        c.step("G07 · expirarea accesului vizitatorului cu fotografia deschisă")
        background()
        g.expire_fixture(runner.current_fixture[0], base, group, recipient)
        for endpoint in ("gallery", preview):
            denied(link, endpoint, 401)
        g.public_read(link, "invitation", expired=True)
        if protected("expired", resume.EXPIRED, resume.CLOSE):
            c.click(resume.CLOSE)
    require(before == (get("/galleries"), get("/guest-moments")) and not get("/campaigns")
            and all(row["submission"] is None for row in get("/rsvp-dashboard")),
            "Album, moderare, distribuire sau răspuns schimbat.")
    runner.login.qa.no_saved_session()
    c.note("audit", failures=violations, gallery=401, preview=401, campaigns=0, submissions=0)
    require(not violations, "Date vizibile după pierderea accesului.")


if __name__ == "__main__":
    if len(sys.argv) != 2:
        sys.exit("android-gallery-return.py OUTPUT")
    c.target = Path(sys.argv[1])
    c.target.mkdir(parents=True, exist_ok=False)
    signal.signal(signal.SIGTERM, lambda *_: sys.exit(143))
    try:
        require(not os.getenv("ADB_TRACE") and not qa.private_env()
                and g.share.PKG == local.PKG == "ro.sarbato.mobile.localqa"
                and g.share.local.SERIAL == local.SERIAL == "emulator-5580"
                and re.fullmatch(r"a[0-9a-f]{6}@qa\.test", local.EMAIL), "Profil localQa incorect.")
        runner.run(exercise, HEIGHT)
        print("PASS G07 · galerie și fotografie, retragere, lipsa conexiunii și expirare.")
    except (Exception, SystemExit) as exc:
        lines = [f.lineno for f in traceback.extract_tb(exc.__traceback__)]
        c.note("failure", error=type(exc).__name__, lines=lines)
        print("FAIL G07 galerie", c.stage, type(exc).__name__, lines)
        sys.exit(1)
    finally:
        (c.target / "audit.json").write_text(json.dumps(c.diagnostics, ensure_ascii=False, indent=2))
