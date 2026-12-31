#!/usr/bin/env python3
"""M211. DocumentsUI only, synthetic PNG, local PDF preview and cancellation."""
from importlib.util import module_from_spec, spec_from_file_location
from pathlib import Path
from time import monotonic, sleep
import json
import re
import shlex
import signal
import struct
import sys
import traceback
import zlib

from PIL import Image

sys.dont_write_bytecode = True
spec = spec_from_file_location("scan_media", Path(__file__).with_name("android-palette-flow.py"))
media = module_from_spec(spec)
spec.loader.exec_module(media)
runner, c, w, qa, require = media.runner, media.c, media.w, media.qa, media.require
HEIGHT = 1056
OPEN = "Scanează dintr-o imagine"
CORNERS = ((78, 101), (510, 67), (552, 773), (48, 773))


def make_png():
    # A skewed white page on charcoal. The red header follows the slanted top
    # edge so its alignment in Android's final preview measures rectification.
    def chunk(tag, data):
        return struct.pack(">I", len(data)) + tag + data + struct.pack(">I", zlib.crc32(tag + data))

    data = bytearray()
    for y in range(840):
        data.append(0)
        left = 78 - 30 * (y - 101) / 672
        right = 510 + 42 * (y - 67) / 706
        for x in range(600):
            top = 101 - 34 * (x - 78) / 432
            if y < top or y > 773 or x < left or x > right:
                data.extend(b"\x19\x24\x30")
            elif .09 < (y - top) / (773 - top) < .22 and left + 18 < x < right - 18:
                data.extend(b"\xe8\x26\x30")
            else:
                data.extend(b"\xff\xff\xff")
    return (b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", struct.pack(">IIBBBBB", 600, 840, 8, 2, 0, 0, 0))
            + chunk(b"IDAT", zlib.compress(data)) + chunk(b"IEND", b""))


def source_uri(name, image, original=None):
    require(re.fullmatch(r"QA[0-9a-f]{16}\.png", name), "Nume PNG invalid.")
    data = c.local.shell(shlex.join(["content", "query", "--uri", media.DOWNLOADS, "--projection", "_id",
                                    "--where", "_display_name='" + name + "'"])).strip()
    match = re.fullmatch(rb"Row: 0 _id=(\d+)", data)
    require(match is not None, "Imaginea originală lipsește sau nu este unică.")
    uri = media.DOWNLOADS + "/" + match[1].decode("ascii")
    require((original is None or uri == original) and c.local.adb("exec-out", "content", "read", "--uri", uri) == image,
            "Imaginea originală a fost înlocuită sau modificată.")
    c.note("original-intact", size=len(image))
    return uri


def picker():
    return [n for n in c.local.snapshot() if n.get("package") in media.PICKERS and n.get("enabled") == "true"]


def close_picker():
    for _ in range(4):
        if not picker():
            return
        c.back()
        sleep(.45)
    require(not picker(), "Selectorul nu s-a închis.")


def choose(name=None, action=OPEN):
    # No camera actions, thumbnail coordinates, first-file fallback or picker screenshots.
    c.click(action)
    deadline = monotonic() + 28
    drawer = downloads = False
    while monotonic() < deadline:
        nodes = picker()
        if nodes and name is None:
            close_picker()
            return
        for node in nodes:
            if node.get("text") in (name, Path(name).stem) or name in (node.get("content-desc") or "").split(", "):
                media.tap(node)
                return
        toggle = next((n for n in nodes if n.get("resource-id", "").endswith(":id/sub_menu_list")
                       or n.get("content-desc", "").casefold() in
                       {"list view", "switch to list view", "afișare listă", "vizualizare listă"}), None)
        if toggle is not None:
            media.tap(toggle)
        elif not downloads:
            if not drawer:
                button = next((n for n in nodes if n.get("content-desc", "").casefold() in
                               {"show roots", "afișează rădăcinile", "show navigation drawer"}
                               or n.get("class") == "android.widget.ImageButton"
                               and n.get("bounds", "").startswith("[0,")), None)
                if button is not None:
                    media.tap(button)
                    drawer = True
            else:
                folder = next((n for n in nodes if n.get("text") in {"Downloads", "Descărcări"}
                               and n.get("resource-id") == "android:id/title"), None)
                if folder is not None:
                    media.tap(folder)
                    downloads = True
        sleep(.45)
    raise c.rotation.Failure("Selectorul sau imaginea de probă lipsește.")


def capture(name, label):
    nodes = c.local.snapshot()
    require({n.get("package") for n in nodes if n.get("package")} == {c.local.PKG},
            "Captura este permisă numai în Sarbato.")
    photo, = (n for n in nodes if n.get("content-desc") == label)
    bounds = tuple(map(int, re.findall(r"-?\d+", photo.get("bounds"))))
    c.capture(name, HEIGHT)
    return bounds


def crop():
    w.wait_page("Scanează documentul", "Rotește 90°", "Resetează colțurile")
    x, y, right, bottom = capture("M211", "Fotografia documentului")
    require((right - x, bottom - y) == (460, 540), "Cadru de ajustare incomplet.")
    scale = min((right - x - 60) / 600, (bottom - y - 60) / 840)

    def point(u, v):
        return str(round((x + right) / 2 + (u - 300) * scale)), str(round((y + bottom) / 2 + (v - 420) * scale))

    with Image.open(c.target / "M211.png") as screen:
        red, green, blue = screen.convert("RGB").getpixel(tuple(map(int, point(300, 180))))
        require(red > 180 and max(green, blue) < 90, "Marcajul color nu este vizibil.")
    for start, end in zip(((0, 0), (600, 0), (600, 840), (0, 840)), CORNERS):
        c.local.shell("input", "swipe", *point(*start), *point(*end), "520")
    c.click("Rotește 90°")
    require(c.controls("Rotește 90°").get("content-desc") == "Rotește 90°. Rotire curentă 90 grade",
            "Rotire neconfirmată.")
    require(c.controls("Alb-negru").get("checked") == "false", "Filtru activ implicit.")
    c.click("Alb-negru")
    require(c.controls("Alb-negru").get("checked") == "true", "Filtru inactiv.")


def check_pdf(name, label, padding):
    x, y, right, bottom = capture(name, label)
    scale = min((right - x - padding * 2) / 842, (bottom - y - padding * 2) / 595)
    require(scale > .4, "Pagina A4 nu este complet vizibilă.")
    if label == "Pagina îndreptată":
        require(abs(bottom - y - 2 * padding - 595 * scale) <= 1,
                "Previzualizarea lasă spațiu vertical suplimentar în jurul foii.")
    c.note("pdf-bounds", frame=name, bounds=[x, y, right, bottom], scale=round(scale, 4))
    with Image.open(c.target / (name + ".png")) as screen:
        pixels = screen.convert("RGB")

    # Rotated header must be vertical near the right edge, surrounded by
    # white paper. An uncorrected trapezoid leaves dark margins and skew.
    centers = []
    for row in (.15, .35, .50, .65, .85):
        stripe = []
        for col in range(7, 94):
            color = pixels.getpixel((round((x + right) / 2 + (col / 100 - .5) * 842 * scale),
                                     round((y + bottom) / 2 + (row - .5) * 595 * scale)))
            require(max(color) - min(color) <= 5, "Previzualizarea conține culoare.")
            if max(color) < 160:
                stripe.append(col)
        require(9 <= len(stripe) <= 15 and min(stripe) >= 70 and max(stripe) <= 90,
                "Rotația sau decuparea paginii este incorectă.")
        centers.append(sum(stripe) / len(stripe))
    require(max(centers) - min(centers) <= 1.5, "Perspectiva paginii nu a fost corectată.")
    c.note("preview-verified", monochrome=True, rotation=90, stripe=centers)
    return centers


def camera_status():
    # Inspect the AVD and package metadata only. Never dispatch IMAGE_CAPTURE.
    avd = Path(__file__).resolve().parents[2] / ".local-dev/sarbato-avd/Sarbato.avd"
    for config in ("config.ini", "hardware-qemu.ini"):
        settings = (avd / config).read_text()
        for side in ("front", "back"):
            require(re.findall(r"(?m)^hw\.camera\." + side + r"\s*=\s*(\S+)", settings) == ["none"],
                    "Profilul AVD nu confirmă absența camerelor.")
    reply = c.local.shell("cmd", "package", "query-activities", "--brief", "-a",
                          "android.media.action.IMAGE_CAPTURE").strip()
    count = re.match(rb"(\d+) activit(?:y|ies) found", reply)
    require(reply == b"No activities found" or count is not None, "Rezultat necunoscut din PackageManager.")
    c.note("avd", cameras=0, capture_handlers=int(count[1]) if count else 0, camera_launched=False)


def after_cancel():
    # An external selector may stop EntryActivity. Revalidation can land on
    # workspace home when there was no URI to deliver.
    deadline = monotonic() + 26
    while monotonic() < deadline:
        labels = {n.get("text") for n in c.rotation.snapshot()}
        require("Am înțeles" not in labels, "Eroare după anularea selectorului.")
        if OPEN in labels:
            break
        if c.TITLE in labels and "PLANUL TĂU" in labels:
            w.enter_more()
            c.click("Documente")
            break
        sleep(.4)
    w.wait_page("Documente", OPEN, "Nu am găsit documente.")


def exercise(owner):
    camera_status()
    c.sign_in()
    base, _ = w.prepare(owner)
    grants = runner.test_plan(owner, base, "PLUS")
    require({"document.read", "document.write", "document.upload"} <= grants, "Acces incomplet.")

    def empty():
        require(qa.api._request(owner, "/documents?workspaceId=" + base.split("/")[-1])["items"] == [],
                "Un document a fost salvat.")
        media.no_upload(owner, base)

    def open_list():
        w.restore()
        w.enter_more()
        c.click("Documente")
        w.wait_page("Documente", OPEN, "Nu am găsit documente.")

    c.step("M211 anularea selectorului fără cameră")
    empty()
    open_list()
    image = make_png()
    media.make_png = lambda: image
    with media.local_png() as name:
        uri = source_uri(name, image)
        try:
            choose()
            after_cancel()
            source_uri(name, image, uri)
            c.step("M211 corecția celor patru colțuri, rotație și alb-negru")
            choose(name)
            crop()
            source_uri(name, image, uri)
            c.click("Previzualizează pagina")
            rows = w.wait_page("Previzualizarea scanării PDF", prefix="O pagină A4 · ")
            require(any(re.fullmatch(r"O pagină A4 · [1-9]\d* KiB", n.get("text", "")) for n in rows),
                    "Lipsește dimensiunea PDF-ului.")
            first = check_pdf("M211-preview", "Pagina îndreptată", 10)
            from android_scan_return import verify_return
            verify_return(c, qa, base, HEIGHT)
            resumed = check_pdf("M211-preview-restored", "Pagina îndreptată", 10)
            require(first == resumed, "Pagina PDF s-a modificat la revenirea după întrerupere.")
            c.click("Înapoi la ajustări")
            w.wait_page("Scanează documentul", "Rotește 90°")
            require(c.controls("Alb-negru").get("checked") == "true", "Filtrul s-a pierdut.")
            c.click("Folosește scanarea")
            w.wait_page("Document nou", "Document-scanat.pdf")
            second = check_pdf("M211-document", "Previzualizarea scanării PDF", 18)
            require(all(abs(a - b) <= 1 for a, b in zip(first, second)), "Ajustările s-au pierdut.")
            source_uri(name, image, uri)
            c.step("M211 anularea unei noi scanări păstrează PDF-ul inițial și descrierea")
            c.click("Titlu, descriere și dosar")
            c.fill("Descriere, opțional", "DescriereScanare")
            choose(action="Scanează din nou")
            w.wait_page("Document nou", "Document-scanat.pdf", "Ascunde detaliile")
            restored = check_pdf("M211-returned", "Previzualizarea scanării PDF", 18)
            require(all(abs(a - b) <= 1 for a, b in zip(second, restored)), "PDF schimbat după anularea selectorului.")
            require(c.controls("Descriere, opțional", editor=True).get("text") == "DescriereScanare"
                    and c.controls("Clasificare privată · organizatori").get("checked") == "true",
                    "Descriere sau clasificare pierdută la revenire.")
            empty()
            c.note("scan-return", preserved=True, private=True, uploaded=False)
            c.step("M211 anulare înainte de încărcare și recitire")
            c.click("Renunță la fotografie")
            w.wait_page("Documente", OPEN, "Nu am găsit documente.")
            source_uri(name, image, uri)
            empty()
            open_list()
            source_uri(name, image, uri)
            empty()
            c.note("verified", camera=False, picker_cancelled=True, draft_cancelled=True, documents=0)
        finally:
            close_picker()
    w.restore()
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
        print("PASS M211 imagine, perspectivă, rotație, alb-negru, previzualizare PDF și anulare fără cameră.")
    except (Exception, SystemExit) as exc:
        frames = [f.lineno for f in traceback.extract_tb(exc.__traceback__)]
        c.note("failure", error=type(exc).__name__, lines=frames)
        print("FAIL M211", c.stage, type(exc).__name__, frames)
        sys.exit(1)
    finally:
        (c.target / "audit.json").write_text(json.dumps(c.diagnostics, ensure_ascii=False, indent=2))
