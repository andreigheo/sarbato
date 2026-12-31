#!/usr/bin/env python3
"""M283–285. One private invitation image, two blocks, a new divider and a cold restart."""
from hashlib import sha256
from http.client import HTTPConnection
from importlib.util import module_from_spec, spec_from_file_location
from pathlib import Path
from time import monotonic, sleep
from urllib.parse import urlsplit
from urllib.request import Request
from uuid import UUID, uuid4
import json
import re
import signal
import sys
import traceback

from PIL import Image

sys.dont_write_bytecode = True
spec = spec_from_file_location("blocks_gallery", Path(__file__).with_name("android-gallery-flow.py"))
gallery = module_from_spec(spec)
spec.loader.exec_module(gallery)
model = gallery.load("android-model-flow")
runner, c, w, qa, require = model.runner, model.c, model.w, model.qa, model.require
HEIGHT = 1056
MEDIA, ART, DIVIDER = "Imagine și text", "Ilustrație", "Separator"
ALT = "Descriere accesibilă"
ALTS = ("MovSiPiersica", "DouaBenziColorate")
APPLY, DIRTY, SAVED = "Aplică modificările", "Modificări nesalvate", "Schiță salvată"
FLOWERS = "❧  ✿  ☙"


def write(owner, path, body, method="POST"):
    headers = {"Content-Type": "application/json", "X-CSRF-Token": qa.workspace.csrf(owner)}
    if method == "POST":
        headers["Idempotency-Key"] = str(uuid4())
    req = Request(qa.api._BASE + path, method=method, headers=headers, data=json.dumps(body).encode())
    with owner.open(req, timeout=16) as response:
        require(response.status == (201 if method == "POST" else 200), "Scriere neconfirmată.")
        return json.load(response)["data"]


def upload(owner, base):
    # The same two-tone calibration target as M226, without a guest or album.
    image = gallery.test_pattern()
    checksum = sha256(image).hexdigest()
    workspace = str(UUID(base.split("/")[-1]))
    session = write(owner, "/uploads", dict(workspaceId=workspace, purpose="INVITATION_MEDIA",
                    originalFileName="Culori.png", contentType="image/png", sizeBytes=len(image),
                    checksumSha256=checksum))
    route = "/uploads/" + str(UUID(session["id"]))
    signed = session["upload"]
    url = urlsplit(signed["url"])
    require(session["purpose"] == "INVITATION_MEDIA" and session["status"] == "UPLOADING"
            and signed["method"] == "PUT" and signed["headers"]["Content-Type"] == "image/png"
            and url.scheme == "http" and url.netloc == "127.0.0.1:59000" and url.query and not url.fragment
            and re.fullmatch(r"/[^/]+/private/workspaces/" + workspace + r"/\d{4}-\d\d-\d\d/[0-9a-f-]{36}", url.path),
            "Destinația locală a imaginii nu a fost confirmată.")
    media = str(UUID(url.path.split("/")[-1]))
    storage = HTTPConnection("127.0.0.1", 59000, timeout=16)
    try:
        storage.request("PUT", url.path + "?" + url.query, image, {"Content-Type": "image/png"})
        require(storage.getresponse().status == 200, "MinIO nu a confirmat imaginea.")
    finally:
        storage.close()
    write(owner, route + "/complete", dict(checksumSha256=checksum))
    deadline = monotonic() + 120
    while True:
        row = qa.api._request(owner, route)
        require(row["status"] == "COMPLETED" and row["purpose"] == "INVITATION_MEDIA"
                and row["workspaceId"] == workspace and row["storageObjectId"] == media
                and row["expectedChecksum"] == checksum, "Altă sesiune de încărcare.")
        if row["objectStatus"] == "AVAILABLE" and row["scanStatus"] == "CLEAN":
            break
        require(row["objectStatus"] == "VERIFYING" and monotonic() < deadline, "Imaginea nu a devenit disponibilă.")
        sleep(2)
    verify_media(owner, base, media)
    return media


def verify_media(owner, base, media):
    with owner.open(qa.api._BASE + base + "/invitation-media/" + media, timeout=16) as response:
        expected = gallery.test_pattern()
        require(response.status == 200 and response.headers.get_content_type() == "image/png"
                and response.read(len(expected) + 1) == expected, "Imaginea privată nu a fost recitită integral.")
    c.note("verified-media", size=len(expected))


def seed(owner, base, media):
    blocks = [dict(id="hero", type="hero", visible=True, title="Copertă", content=dict(names=c.TITLE))]
    for kind, title in (("media_text", MEDIA), ("artwork", ART)):
        blocks.append(dict(id=str(uuid4()), type="custom", visible=True, title=title,
                           content=dict(blockKind=kind, mediaId=media, url="")))
    data = dict(slug="qa-blocks-" + uuid4().hex, accessPolicy="TOKEN_ONLY",
                availableLanguages=["ro"], defaultLanguage="ro", settings=dict(template="nocturne"),
                document=dict(sections=blocks))
    write(owner, base + model.SITE + "/draft", data, "PUT")
    site = model.draft(owner, base, 1)
    require(site["draft"]["document"]["sections"] == blocks, "Secțiuni inițiale diferite.")
    return site


def bounds(node):
    return tuple(map(int, re.findall(r"-?\d+", node.get("bounds"))))


def slide(name, initial, unit, position):
    c.controls(f"{name} · {initial} {unit}")
    for _ in range(5):
        bar = next((n for n in c.rotation.snapshot() if n.get("content-desc") == name
                    and n.get("class") == "android.widget.SeekBar" and n.get("enabled") == "true"), None)
        if bar is not None:
            x, y, right, bottom = bounds(bar)
            if 90 < y < bottom < HEIGHT - 70 and right-x > 200:
                break
        # A previous edit can leave the control clipped at either edge.
        end = "890" if bar is not None and y <= 90 else "610"
        c.local.shell("input", "swipe", "482", "750", "482", end, "540")
        sleep(.4)
    else:
        raise c.rotation.Failure("Cursorul nu este accesibil.")
    c.local.tap(round(x + (right - x) * position), (y + bottom) // 2)
    pattern = re.compile(re.escape(name) + r" · (\d+) " + re.escape(unit))
    for _ in range(4):
        for node in c.rotation.snapshot():
            match = pattern.fullmatch(node.get("text", ""))
            if match and int(match[1]) != initial:
                value = int(match[1])
                require(0 < value < 120, "Cursor în afara domeniului.")
                c.note("slider", label=name, value=value)
                return value
        sleep(.3)
    raise c.rotation.Failure("Valoarea cursorului a rămas neschimbată.")


def edit_photo(art):
    label = ART if art else MEDIA
    frame = "M284" if art else "M283"
    c.step(frame + " · " + label)
    c.click(label)
    w.wait_page(label, "Schimbă imaginea")
    c.fill("Titlu", "Paleta" if art else "Atelier")
    if not art:
        c.fill("Text", "DouaCulori")
        # A supplied photo needs alt text unless explicitly decorative.
        c.click(APPLY)
        require(c.controls(ALT, editor=True).get("text") == "", "Descrierea goală a fost acceptată.")
    c.fill(ALT, ALTS[int(art)])
    if art:
        c.fill("Legendă", "Esantion")
    else:
        require(c.controls("Sus").get("selected") == "true", "Poziție inițială incorectă.")
        c.click("Jos")
        require(c.controls("Jos").get("selected") == "true", "Ordinea nu a fost inversată.")
    x = slide("Poziție orizontală", 50, "%", .29 if art else .71)
    y = slide("Poziție verticală", 50, "%", .68 if art else .32)
    require((x < 43 and y > 57) if art else (x > 57 and y < 43), "Punct focal incorect.")
    model.capture(frame)
    c.click(APPLY)
    c.screen(DIRTY)
    return dict(focalX=x, focalY=y)


def divider():
    c.step("M285 · ornament, spațiu și mutare între imagini")
    c.step("M149 · alegerea blocului din biblioteca de secțiuni")
    c.click("Adaugă o secțiune")
    c.screen("Adaugă o secțiune")
    c.click("Bloc nou")
    c.screen("Bloc nou")
    model.capture("M149")
    c.step("M285 · separator din blocuri")
    c.click(DIVIDER)
    w.wait_page(DIVIDER, "Numele secțiunii")
    flowers = c.controls(FLOWERS)
    require(flowers.get("content-desc") == "Flori", "Ornament neidentificat.")
    c.rotation.tap(flowers)
    require(c.controls("Ornament", editor=True).get("text") == FLOWERS, "Ornament neaplicat.")
    padding = slide("Spațiu", 28, "px", .65)
    require(65 <= padding <= 100, "Spațiu neașteptat.")
    model.capture("M285")
    c.click(APPLY)
    c.screen(DIRTY)
    c.click(DIVIDER)
    w.wait_page(DIVIDER, "Numele secțiunii")
    require(c.controls("Spațiu interior", editor=True).get("text") == str(padding), "Spațiul a fost pierdut.")
    c.click("Mută mai sus")
    c.screen(DIRTY)
    return padding


def read(owner, base, initial, media, positions, padding):
    site = model.draft(owner, base, 2)
    draft = site["draft"]
    require(site["id"] == initial["id"] and site["publishedAt"] is None and draft["publishedAt"] is None
            and draft["settings"]["template"] == "nocturne", "Altă invitație sau publicare accidentală.")
    rows = draft["document"]["sections"]
    hero, mixed, separator, artwork = rows
    require([r["id"] for r in (hero, mixed, artwork)] == [r["id"] for r in initial["draft"]["document"]["sections"]]
            and len({r["id"] for r in rows}) == 4 and all(r["visible"] for r in rows)
            and [r["type"] for r in rows] == ["hero", "custom", "custom", "custom"]
            and [r["content"]["blockKind"] for r in rows[1:]] == ["media_text", "divider", "artwork"],
            "Ordinea secțiunilor nu corespunde.")
    for i, row in enumerate((mixed, artwork)):
        block = row["content"]
        require(block["mediaId"] == media and not block.get("url") and block["alt"] == ALTS[i]
                and block["artDirection"]["mobile"] == positions[i], "Imagine, text alternativ sau încadrare pierdută.")
    require(mixed["content"]["mediaPosition"] == "right" and mixed["content"]["body"] == "DouaCulori"
            and mixed["content"]["title"] == "Atelier" and artwork["content"]["caption"] == "Esantion"
            and artwork["content"]["title"] == "Paleta" and separator["content"]["ornament"] == FLOWERS
            and separator["content"]["sectionStyle"]["padding"] == padding, "Conținut diferit la recitire.")
    require(all(not qa.api._request(owner, base + route)["items"] for route in ("/campaigns", "/invitation-recipients"))
            and qa.api._request(owner, base + "/rsvp-form") is None, "Au apărut destinatari, campanii sau formular.")
    return draft


def preview(frame, alt, label, focal):
    # The 160×90 PNG is split at x=80. Confirm the transition lands where the
    # native mobile crop places it, using the actual Android preview dimensions.
    c.controls(label)
    for _ in range(12):
        nodes = c.rotation.snapshot()
        require(not any(n.get("content-desc") == "Imagine indisponibilă sau în verificare" for n in nodes),
                "Imagine indisponibilă după repornire.")
        view = next((n for n in nodes if n.get("content-desc") == alt), None)
        title = next((n for n in nodes if n.get("text") == label), None)
        if view is not None and title is not None:
            x, y, right, bottom = bounds(view)
            if 60 < y < bottom < HEIGHT-55 and bounds(title)[3] <= y:
                break
        c.local.shell("input", "swipe", "482", "710", "482", "595", "500")
        sleep(.4)
    else:
        raise c.rotation.Failure("Descrierea, ordinea sau cadrul imaginii nu corespunde.")
    sleep(.6)
    model.capture(frame)
    with Image.open(c.target / (frame + ".png")) as screen:
        pixels = screen.convert("RGB")
    width, height = right-x, bottom-y
    extent = max(width, height * 160/90)
    split = round(x + extent/2 + (width-extent)*focal["focalX"]/100)
    for offset, light in ((-12, False), (12, True)):
        color = pixels.getpixel((split+offset, (y+bottom)//2))
        require((color[0] > 220 if light else color[0] < 170), "Fotografia nu reflectă punctul focal.")


def exercise(owner):
    c.sign_in()
    base, grants = w.prepare(owner, dated=True)
    require({"invitation.write", "invitation.read", "campaign.read", "invitation.manage_recipients",
             "rsvp.read"} <= grants, "Acces Studio incomplet.")
    w.assert_empty(owner, base)
    c.step("PNG sintetic privat și verificarea scanării")
    media = upload(owner, base)
    initial = seed(owner, base, media)
    model.enter_studio()
    c.screen(SAVED)
    positions = [edit_photo(False), edit_photo(True)]
    padding = divider()
    require(model.draft(owner, base, 1) == initial, "Scriere înainte de salvare.")
    c.click("Salvează schița")
    c.screen(SAVED)
    saved = read(owner, base, initial, media, positions, padding)
    c.step("recitire după repornire și încadrare pe telefon")
    model.enter_studio()
    c.screen(SAVED)
    require(read(owner, base, initial, media, positions, padding) == saved, "Schița s-a schimbat după repornire.")
    verify_media(owner, base, media)
    c.click("Previzualizează")
    c.screen("Previzualizare")
    preview("M283-restored", ALTS[0], "DouaCulori", positions[0])
    preview("M284-restored", ALTS[1], "Paleta", positions[1])
    c.controls("Esantion")
    c.back()
    c.screen(SAVED)
    c.click(DIVIDER)
    w.wait_page(DIVIDER, "Numele secțiunii")
    require(c.controls("Ornament", editor=True).get("text") == FLOWERS
            and c.controls("Spațiu interior", editor=True).get("text") == str(padding), "Separator diferit.")
    model.capture("M285-restored")
    c.back()
    c.screen(SAVED)
    require(read(owner, base, initial, media, positions, padding) == saved, "Previzualizarea a modificat schița.")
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
        print("PASS M283–285 imagini, ordine, descrieri, poziție, separator și recitire fără publicare.")
    except (Exception, SystemExit) as exc:
        frames = [f.lineno for f in traceback.extract_tb(exc.__traceback__)]
        c.note("failure", error=type(exc).__name__, lines=frames)
        print("FAIL M283–285", c.stage, type(exc).__name__, frames)
        sys.exit(1)
    finally:
        (c.target / "audit.json").write_text(json.dumps(c.diagnostics, ensure_ascii=False, indent=2))
