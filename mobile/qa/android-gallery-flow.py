#!/usr/bin/env python3
"""Synthetic guest photo. android-gallery-flow.py OUTPUT [moderation] for M226 or M105."""
from hashlib import sha256
from http.client import HTTPConnection
from importlib.util import module_from_spec, spec_from_file_location
from pathlib import Path
from struct import pack
from time import monotonic, sleep
from urllib.parse import urlsplit
from uuid import UUID, uuid4
from zlib import compress, crc32
import json
import re
import signal
import sys
import traceback

sys.dont_write_bytecode = True


def load(name):
    spec = spec_from_file_location(name, Path(__file__).with_name(name + ".py"))
    module = module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


storage = load("android-documents-flow")
guest = load("android-guest-flow")
runner, c, w, qa, require = storage.runner, storage.c, storage.w, storage.qa, storage.require
# The private account, workspace factory and temporary plan must share one runner.
guest.c, guest.workspace, guest.qa, guest.HEIGHT = c, w, qa, 1056
MODERATION = __name__ == "__main__" and sys.argv[2:] == ["moderation"]
HEIGHT = 1055 if MODERATION else 1056
ALBUM = "AlbumForum"
PHOTO = "CuloriScena"
PAGE = "Fotografii primite"
EMPTY = "Nu există fotografii în această listă."
PERMISSION = "Am verificat permisiunile pentru fotografiile selectate."


def test_pattern():
    # A small PNG calibration pattern without EXIF, people or file-system input.
    def chunk(tag, data):
        return pack(">I", len(data)) + tag + data + pack(">I", crc32(tag + data))
    pixels = b"".join(b"\x00" + bytes((72 + y, 17 + y, 56 + y)) * 80
                      + bytes((255, 227 - y, 196 - y)) * 80 for y in range(90))
    return (b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", pack(">IIBBBBB", 160, 90, 8, 2, 0, 0, 0))
            + chunk(b"IDAT", compress(pixels)) + chunk(b"IEND", b""))


def guest_call(link, route, payload=None):
    # Do not reuse the owner session. No proxy, redirects, file logs or cookie jars.
    host, port = c.rotation.API
    require(host == "127.0.0.1" and port != 4000 and re.fullmatch(
        r"http://127\.0\.0\.1:3000/guest\?token=[A-Za-z0-9_-]{43}", link), "Invitație neidentificată.")
    connection = HTTPConnection(host, port, timeout=16)
    try:
        path = "/api/v1/guest/" + route + "?" + urlsplit(link).query
        if payload is None:
            connection.request("GET", path)
        else:
            connection.request("POST", path, json.dumps(payload).encode(),
                               {"Content-Type": "application/json", "Idempotency-Key": str(uuid4())})
        response = connection.getresponse()
        require(response.status in (200, 201), "Cererea invitatului nu a fost confirmată.")
        return json.load(response)
    finally:
        connection.close()


def upload(link, workspace, event, member):
    image = test_pattern()
    checksum = sha256(image).hexdigest()
    result = guest_call(link, "moments", dict(weddingEventId=event, guestId=member, caption=PHOTO,
                        originalFileName="Scena.png", contentType="image/png", mediaType="IMAGE",
                        sizeBytes=len(image), checksumSha256=checksum))
    moment, signed = result["moment"], result["upload"]
    key = str(UUID(moment["id"]))
    target = urlsplit(signed["url"])
    require(moment["workspaceId"] == workspace and moment["weddingEventId"] == event
            and moment["guestId"] == member and moment["status"] == "UPLOADING"
            and signed["method"] == "PUT" and signed["headers"]["content-type"] == "image/png"
            and target.scheme == "http" and target.netloc == "127.0.0.1:59000"
            and f"/private/guest-moments/{workspace}/{key}/" in target.path
            and target.query and not target.fragment, "Adresă de stocare locală neconfirmată.")
    connection = HTTPConnection("127.0.0.1", 59000, timeout=16)
    try:
        connection.request("PUT", target.path + "?" + target.query, image, {"Content-Type": "image/png"})
        require(connection.getresponse().status == 200, "MinIO nu a confirmat imaginea.")
    finally:
        connection.close()
    completed = guest_call(link, f"moments/{key}/complete", dict(checksumSha256=checksum))
    require(completed["id"] == key and completed["status"] != "UPLOADING", "Încărcare incompletă.")
    return key


def enter():
    w.restore()
    w.enter_more()
    c.click("Instrumente și coordonare")
    w.wait_page("Organizare", c.TITLE)
    c.click("După eveniment")
    w.wait_page("După eveniment", c.TITLE)
    c.click(PAGE)
    w.wait_page(PAGE, "Album nou", "Toate")


def inspect_photo():
    from PIL import Image, ImageChops

    nodes = w.wait_page("Fotografie primită", "160 × 90 px")
    require(any(n.get("content-desc") == "Trimis de " + guest.NAMES[0] + " · Detalii expeditor" for n in nodes),
            "Expeditorul verificat nu este identificat.")

    def frame(nodes, action, name):
        image, = [n for n in nodes if n.get("content-desc") == PHOTO + " · " + action]
        x, y, right, bottom = map(int, re.findall(r"\d+", image.get("bounds")))
        require(image.get("clickable") == image.get("focusable") == "true"
                and right-x >= 450 and bottom-y >= 470, "Imagine inaccesibilă sau incompletă.")
        c.capture(name, HEIGHT)
        with Image.open(c.target / (name + ".png")) as shot:
            pixels = shot.crop((x+10, y+10, right-10, bottom-10)).convert("RGB")
        return image, pixels

    image, fit = frame(nodes, "Mărește fotografia", "M105")
    c.rotation.tap(image)
    image, zoom = frame(c.rotation.snapshot(), "Vezi fotografia întreagă", "M105-zoom")
    left, top, right, bottom = map(int, re.findall(r"\d+", image.get("bounds")))
    cx, cy = (left + right) // 2, (top + bottom) // 2
    c.local.shell("input", "swipe", str(cx), str(cy), str(cx - 128), str(cy), "750")
    moved, pan = frame(c.rotation.snapshot(), "Vezi fotografia întreagă", "M105-pan")
    require(image.get("bounds") == moved.get("bounds") and pan.size == zoom.size,
            "Glisarea a mutat pagina în locul fotografiei.")
    # The synthetic test_pattern has a vertical boundary between dark plum
    # and orange. Measure its displacement on three lines away from the edges.
    def boundary(pixels, y):
        return next((x for x in range(pixels.width) if pixels.getpixel((x, y))[0] > 195), pixels.width)

    shifts = []
    for y in (zoom.height // 4, zoom.height // 2, 3 * zoom.height // 4):
        start = boundary(zoom, y)
        shifts.append(start - boundary(pan, y))
        require(abs(start - zoom.width // 2) <= 10 and 110 <= shifts[-1] <= 136,
                "Glisarea nu a deplasat fotografia mărită spre stânga.")
    c.note("photo-pan", horizontal_pixels=shifts)
    c.rotation.tap(moved)
    _, restored = frame(c.rotation.snapshot(), "Mărește fotografia", "M105-fit")
    require(fit.size == zoom.size == restored.size and not ImageChops.difference(fit, restored).getbbox()
            and sum(v > 20 for v in ImageChops.difference(fit, zoom).convert("L").tobytes()) > 30000,
            "Mărirea sau revenirea la fotografia întreagă nu corespunde.")


def fill_reason(value):
    field = c.controls("Motiv", editor=True)
    require(field.get("text", "") in ("", "Opțional"), "Motiv preexistent.")
    c.local.type_at(*c.intents.center(field), value)
    require(any(n.get("text") == value for n in c.rotation.fields(c.rotation.snapshot())),
            "Motivul introdus nu a fost păstrat exact.")


def moderation(get, current, approved, link):
    def history(row, expected):
        records = row["moderation"]
        require(len(records) == len(expected) and all(v["status"] == "DECIDED" for v in records)
                and [(v["decision"], v["reasonCode"]) for v in records] == expected
                and not get("/galleries")["items"] and not guest_call(link, "gallery")["items"]
                and not get("/campaigns")["items"], "Istoric greșit sau publicare neprevăzută.")

    c.step("M105 · aprobare fără publicare, ascundere și restabilire")
    expected = [("APPROVE", "ImagineTest")]
    history(approved, expected)
    for tab in ("De verificat", "Publicate"):
        c.click(tab)
        w.wait_page(PAGE, EMPTY)
    c.click("Toate")
    w.wait_page(PAGE, PHOTO, "Aprobat · 0 raportări")
    before = approved
    for label, code, reason, state, state_label in (
            ("Ascunde fotografia", "HIDE", "Verificare", "HIDDEN", "Ascuns"),
            ("Restabilește fotografia", "RESTORE", "Clarificat", "APPROVED", "Aprobat")):
        c.click(PHOTO)
        w.wait_page("Fotografie primită", PHOTO, "Vezi fotografia")
        if code == "RESTORE":
            c.click(label)
            c.screen("Verifică fotografia înainte de aprobare.")
            c.dialog_button("Am înțeles")
            require(current() == before, "Restabilire fără previzualizare.")
            c.click("Vezi fotografia")
            w.wait_page("Fotografie primită", "160 × 90 px")
        fill_reason(reason)
        c.click(label)
        nodes = c.screen(label)
        require(any("Motiv · " + reason in n.get("text", "") for n in nodes), "Motiv omis în confirmare.")
        c.capture("M105-" + code.lower(), HEIGHT)
        c.dialog_button("Anulează")
        require(current() == before, "Starea s-a schimbat după anulare.")
        c.click(label)
        c.dialog_button("Confirmă")
        w.wait_page(PAGE, PHOTO, state_label + " · 0 raportări")
        after = current()
        require(after["status"] == after["media"]["moderationStatus"] == state
                and after["version"] == before["version"] + 1 and after["media"]["version"] == before["media"]["version"] + 1
                and after["media"]["id"] == before["media"]["id"] and bool(after["hiddenAt"]) == (code == "HIDE"),
                "Starea fotografiei sau a fișierului nu corespunde.")
        expected.insert(0, (code, reason))
        history(after, expected)
        before = after
    enter()
    c.click(PHOTO)
    w.wait_page("Fotografie primită", PHOTO, "Aprobat")
    c.click("Istoricul moderării")
    c.screen("Restabilire · Clarificat\n\nAscundere · Verificare\n\nAprobare · ImagineTest")
    c.capture("M105-history", HEIGHT)
    c.dialog_button("Am înțeles")
    require(current() == before, "Istoricul s-a schimbat după repornire.")
    history(before, expected)
    c.note("verified", decisions=3, photos=1, approved=1, albums=0, published=0)


def logout():
    w.restore()
    c.click("Schimbă evenimentul")
    w.wait_page("Evenimentele mele", c.TITLE)
    c.click("Deconectare")
    runner.login.welcome()
    runner.login.qa.no_saved_session()


def exercise(owner):
    c.sign_in()
    base, household, members, _, _, link = guest.fixture(owner)
    grants = runner.test_plan(owner, base, "PRO")
    require({"guest_moment.read", "guest_moment.moderate", "gallery.read", "gallery.write",
             "gallery.publish", "wedding_day.read", "guest.read"} <= grants, "Acces incomplet la album.")
    workspace = str(UUID(base.split("/")[-1]))

    def get(route):
        return qa.api._request(owner, base + route)

    session, = [v for v in get("/event-day/command-center")["availableEvents"] if v["title"] == w.SESSION]
    event = str(UUID(session["id"]))
    require(not get("/guest-moments")["items"] and not get("/galleries")["items"]
            and not guest_call(link, "gallery")["items"], "Galerie preexistentă.")
    frame = "M105" if MODERATION else "M226"
    c.step(frame + " fotografie de test, scanare locală și previzualizare")
    photo = upload(link, workspace, event, members[0])

    def current():
        row, = get("/guest-moments")["items"]
        require(row["id"] == photo and row["workspaceId"] == workspace and row["weddingEventId"] == event
                and row["guestId"] == members[0] and row["householdId"] == household
                and row["caption"] == PHOTO and not row["publishedAt"], "Fotografie greșită sau publicată.")
        return row

    deadline = monotonic() + 120
    pending = current()
    while pending["status"] != "PENDING_REVIEW":
        require(pending["status"] not in ("REJECTED", "DELETED") and monotonic() < deadline,
                "Scanarea fotografiei nu s-a încheiat cu succes.")
        sleep(2)
        pending = current()
    media = pending["media"]
    require(media["moderationStatus"] == "AUTOMATED_SAFE" and media["derivativeAvailable"]
            and (media["width"], media["height"]) == (160, 90), "Previzualizare neconfirmată.")

    enter()
    c.controls(PHOTO)
    c.capture("M105-list" if MODERATION else "M226", HEIGHT)
    c.click("Publicate")
    w.wait_page(PAGE, EMPTY)
    c.click("De verificat")
    w.wait_page(PAGE, PHOTO, "Așteaptă verificarea · 0 raportări")
    c.click(PHOTO)
    w.wait_page("Fotografie primită", PHOTO, "Vezi fotografia")
    c.click("Verifică expeditorul")
    c.screen(guest.NAMES[0] + " · " + guest.GROUP)
    c.dialog_button("Am înțeles")
    c.click("Aprobă fotografia")
    c.screen("Verifică fotografia înainte de aprobare.")
    c.dialog_button("Am înțeles")
    require(current() == pending, "Aprobare înainte de previzualizare.")
    with storage.local_storage():
        c.click("Vezi fotografia")
        if MODERATION:
            inspect_photo()
        fill_reason("ImagineTest")
        c.capture(frame + "-preview", HEIGHT)
        if MODERATION:
            for label in ("Respinge fotografia", "Șterge fotografia"):
                c.click(label)
                nodes = c.screen(label)
                require(any("Nu vei putea anula" in n.get("text", "") for n in nodes), "Lipsește avertizarea.")
                c.dialog_button("Anulează")
                require(current() == pending, "Respingere sau ștergere după anulare.")
        c.click("Aprobă fotografia")
        c.dialog_button("Anulează")
        require(current() == pending, "Aprobare fără confirmare.")
        c.click("Aprobă fotografia")
        c.dialog_button("Confirmă")
        w.wait_page(PAGE, PHOTO, "Aprobat · 0 raportări")
        approved = current()
        require(approved["version"] == pending["version"] + 1 and approved["status"] == "APPROVED"
                and approved["media"]["moderationStatus"] == "APPROVED", "Aprobare neconfirmată.")
        if MODERATION:
            moderation(get, current, approved, link)
            return logout()
        c.step("M226 album în ciornă pentru organizatori")
        c.click("Album nou")
        nodes = c.screen("Alege momentul")
        option, = [n for n in nodes if n.get("text", "").startswith(w.SESSION + " · ")]
        c.rotation.tap(option)
        w.wait_page("Album nou", w.SESSION, "Vizibilitate · Doar organizatori")
        c.fill("Nume", ALBUM)
        c.click("Creează albumul")
        w.wait_page(PAGE, ALBUM, "Ciornă · 0 fotografii")
        initial, = get("/galleries")["items"]
        require(initial["workspaceId"] == workspace and initial["weddingEventId"] == event
                and initial["name"] == ALBUM and initial["visibility"] == "PRIVATE_ORGANIZERS"
                and initial["status"] == "DRAFT" and not initial["items"] and not initial["householdIds"],
                "Albumul nu este privat sau nu este gol.")
        c.click(PHOTO)
        c.click("Adaugă în album")
        c.screen("Verifică fotografia înainte de a o selecta.")
        c.dialog_button("Am înțeles")
        c.click("Verifică expeditorul")
        c.screen(guest.NAMES[0] + " · " + guest.GROUP)
        c.dialog_button("Am înțeles")
        c.click("Vezi fotografia")
        nodes = w.wait_page("Fotografie primită", PHOTO, "Aprobat")
        require(any(node.get("content-desc") == PHOTO + " · Mărește fotografia" for node in nodes),
                "Imaginea selectată nu este vizibilă.")
        c.capture("M226-approved", HEIGHT)
        c.click("Adaugă în album")
        c.screen("Album în ciornă")
        c.click(ALBUM)
        w.wait_page(ALBUM, "Doar organizatori · Ciornă", "Salvează selecția")
        c.click("Salvează selecția")
        c.screen("1 fotografie · Doar organizatori")
        c.dialog_button("Anulează")
        require(get("/galleries")["items"] == [initial], "Album modificat fără confirmare.")
        c.click("Salvează selecția")
        c.dialog_button("Salvează")
        w.wait_page(PAGE, ALBUM, "Ciornă · 1 fotografie")
    saved, = get("/galleries")["items"]
    item, = saved["items"]
    require(saved["id"] == initial["id"] and saved["version"] == initial["version"] + 1
            and saved["status"] == "DRAFT" and saved["visibility"] == "PRIVATE_ORGANIZERS"
            and item["moment"]["id"] == photo and item["media"]["id"] == media["id"]
            and item["position"] == 0, "Selecția nu a persistat.")
    c.step("M226 permisiune explicită, anularea publicării și recitire")
    c.click(ALBUM)
    w.wait_page(ALBUM, PERMISSION, "Publică albumul")
    c.click("Publică albumul")
    c.screen("Verifică permisiunile pentru album.")
    c.dialog_button("Am înțeles")
    c.click(PERMISSION)
    c.click("Publică albumul")
    c.screen("1 fotografie · Doar organizatori")
    c.capture("M226-confirm", HEIGHT)
    c.dialog_button("Anulează")
    enter()
    c.controls("Ciornă · 1 fotografie")
    c.click(ALBUM)
    rows = w.wait_page(ALBUM, PERMISSION)
    require(any(n.get("text", "").endswith(" · " + PHOTO) and n.get("checked") == "true" for n in rows)
            and any(n.get("text") == PERMISSION and n.get("checked") == "false" for n in rows),
            "Selecția sau acordul nu este în starea așteptată.")
    require(get("/galleries")["items"] == [saved] and current() == approved
            and not guest_call(link, "gallery")["items"] and not get("/campaigns")["items"],
            "Album expus sau efecte neașteptate.")
    c.note("verified", photos=1, approved=1, albums=1, published=0)
    logout()


if __name__ == "__main__":
    if len(sys.argv) < 2 or sys.argv[2:] not in ([], ["moderation"]):
        sys.exit(__doc__)
    c.target = Path(sys.argv[1])
    c.target.mkdir(parents=True, exist_ok=False)
    signal.signal(signal.SIGTERM, lambda *_: sys.exit(143))
    try:
        runner.run(exercise, HEIGHT)
        print("PASS M105 · moderare, mărire și istoric fără album." if MODERATION else
              "PASS fotografie moderată, album privat, permisiuni, anularea publicării și recitire.")
    except (Exception, SystemExit) as exc:
        frames = [f.lineno for f in traceback.extract_tb(exc.__traceback__)]
        c.note("failure", error=type(exc).__name__, lines=frames)
        print("FAIL album", c.stage, type(exc).__name__, frames)
        sys.exit(1)
    finally:
        (c.target / "audit.json").write_text(json.dumps(c.diagnostics, ensure_ascii=False, indent=2))
