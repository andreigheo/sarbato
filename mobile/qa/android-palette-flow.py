#!/usr/bin/env python3
"""M218. A synthetic PNG, on-device color extraction and a private workspace."""
from contextlib import contextmanager
from importlib.util import module_from_spec, spec_from_file_location
from pathlib import Path
from time import monotonic, sleep
from uuid import UUID, uuid4
import json
import os
import re
import shlex
import signal
import struct
import subprocess
import sys
import traceback
import zlib
from PIL import Image

sys.dont_write_bytecode = True
spec = spec_from_file_location("decor", Path(__file__).with_name("android-decor-flow.py"))
decor = module_from_spec(spec)
spec.loader.exec_module(decor)
runner, c, w, qa, require = decor.runner, decor.c, decor.w, decor.qa, decor.require
HEIGHT = 1056
PICKERS = {"com.android.documentsui", "com.google.android.documentsui"}
DOWNLOADS = "content://media/external_primary/downloads"
COLORS = ("#71783D", "#BC623E", "#F5E2C8", "#471437")


def make_png():
    # Match the extraction grid exactly. Distinct frequencies ensure stable order.
    # A fully transparent fifth stripe must never produce a black swatch.
    def chunk(tag, data):
        return struct.pack(">I", len(data)) + tag + data + struct.pack(">I", zlib.crc32(tag + data))

    row = b"".join(bytes.fromhex(value[1:] + "FF") * width
                   for value, width in zip(COLORS, (22, 17, 12, 8))) + bytes(5 * 4)
    require(len(row) == 64 * 4, "Lățime PNG incorectă.")
    return (b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", struct.pack(">IIBBBBB", 64, 64, 8, 6, 0, 0, 0))
            + chunk(b"IDAT", zlib.compress((b"\0" + row) * 64)) + chunk(b"IEND", b""))


def tap(node):
    x, y, right, bottom = map(int, re.findall(r"-?\d+", node.get("bounds")))
    require(node.get("package") in PICKERS and node.get("enabled") == "true"
            and 0 <= x < right <= 500 and 0 <= y < bottom <= HEIGHT, "Control inaccesibil.")
    c.local.tap((x + right) // 2, (y + bottom) // 2)


@contextmanager
def local_png():
    # One MediaStore row, never a directory or a wildcard. No picker dumps in the audit.
    image = make_png()
    name = "QA" + uuid4().hex[:16] + ".png"
    def content(*args):
        return c.local.shell(shlex.join(["content", *args])).strip()

    def find():
        data = content("query", "--uri", DOWNLOADS, "--projection", "_id",
                       "--where", "_display_name='" + name + "'")
        if data == b"No result found.":
            return None
        match = re.fullmatch(rb"Row: 0 _id=(\d+)", data)
        require(match is not None, "Fișierul de test nu poate fi identificat unic.")
        return DOWNLOADS + "/" + match[1].decode("ascii")

    require(find() is None, "Numele PNG este deja folosit.")
    uri = None
    try:
        # Defer termination until we know the exact URI needed by the cleanup.
        previous = signal.pthread_sigmask(signal.SIG_BLOCK, {signal.SIGTERM, signal.SIGINT})
        try:
            content("insert", "--uri", DOWNLOADS, "--bind", "_display_name:s:" + name,
                    "--bind", "mime_type:s:image/png", "--bind", "relative_path:s:Download/")
            uri = find()
        finally:
            signal.pthread_sigmask(signal.SIG_SETMASK, previous)
        require(uri is not None, "MediaStore nu a înregistrat fișierul.")
        subprocess.run(["adb", "-s", c.local.SERIAL, "shell", "-T", "content", "write", "--uri", uri],
                       input=image, timeout=16, check=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        require(c.local.adb("exec-out", "content", "read", "--uri", uri) == image,
                "Conținutul PNG nu corespunde.")
        yield name
    finally:
        current = find()
        if current is not None:
            require(current == uri, "Fișier înlocuit în timpul probei.")
            content("delete", "--uri", uri)
            require(find() is None, "Fișierul nu a fost curățat.")
            c.note("png-removed")


def select_file(name):
    c.click("Culori din fotografie")
    opened = False
    downloads = False
    deadline = monotonic() + 26
    while monotonic() < deadline:
        nodes = [n for n in c.local.snapshot() if n.get("package") in PICKERS and n.get("enabled") == "true"]
        files = [n for n in nodes if n.get("text") in {name, name.removesuffix(".png")}
                 or name in (n.get("content-desc") or "").split(", ")]
        if files:
            tap(files[0])
            return
        # Grid thumbnails sometimes expose only a date. Switch to the list
        # and match the exact generated filename before making a selection.
        toggle = next((node for node in nodes if node.get("resource-id", "").endswith(":id/sub_menu_list")
                       or node.get("content-desc", "").casefold() in
                       {"list view", "switch to list view", "afișare listă", "vizualizare listă"}), None)
        if toggle is not None:
            tap(toggle)
            sleep(.5)
            continue
        if not downloads:
            folder = next((n for n in nodes if n.get("text") in {"Downloads", "Descărcări"}
                           and n.get("resource-id") == "android:id/title"), None)
            if folder is not None and opened:
                tap(folder)
                downloads = True
            elif not opened:
                drawer = next((n for n in nodes if n.get("content-desc", "").casefold() in
                               {"show roots", "afișează rădăcinile", "show navigation drawer"}
                               or n.get("class") == "android.widget.ImageButton"
                               and n.get("bounds", "").startswith("[0,")), None)
                if drawer is not None:
                    tap(drawer)
                    opened = True
        sleep(.5)
    c.note("picker-timeout", drawer=opened, downloads=downloads,
           controls=sorted({n.get("resource-id","").partition(":id/")[2] for n in nodes}))
    for _ in range(4):
        if not any(n.get("package") in PICKERS for n in c.local.snapshot()):
            break
        c.local.shell("input", "keyevent", "KEYCODE_BACK")
    raise c.rotation.Failure("PNG absent din selectorul Android.")


# Match android-test-plan.cjs's local runtime guard. Read only the new QA
# workspace, including unfinished transfers that would not appear in Documents.
READ_STORAGE = r"""
const fs = require("node:fs");
const path = require("node:path");
const api = require("node:module").createRequire(path.resolve("apps/api/package.json"));
const env = api("dotenv").parse(fs.readFileSync(".env"));
const url = new URL(env.DATABASE_URL);
const [userId,workspaceId,title] = process.argv.slice(1);
if ((env.NODE_ENV ?? "development") !== "development" ||
    (env.DATABASE_PURPOSE ?? "persistent-runtime") !== "persistent-runtime" ||
    url.protocol !== "postgresql:" || url.hostname !== "127.0.0.1" || url.hash ||
    !["", "?schema=public"].includes(url.search) || !/^Forum[0-9a-f]{8}$/.test(title)) process.exit(2);
const { DatabaseService } = api("./dist/common/database.service.js");
const db = new DatabaseService({NODE_ENV:"development", DATABASE_PURPOSE:"persistent-runtime",
                                DATABASE_URL:env.DATABASE_URL});
async function verify() {
  await db.onModuleInit();
  try {
    await db.withContext({userId,workspaceId}, async tx => {
      const current = await tx.workspace.count({where:{id:workspaceId,title,createdById:userId,
        createdAt:{gte:new Date(Date.now() - 15*60*1000)}}});
      if (current !== 1) throw Error();
      const sessions = await tx.fileUploadSession.count({where:{userId,workspaceId}});
      const objects = await tx.storedObject.count({where:{workspaceId}});
      if (sessions || objects) throw Error();
    });
  } finally { await db.onModuleDestroy(); }
  process.stdout.write("ok");
}
verify().catch(() => process.exit(2));
"""


def no_upload(owner, base):
    user, owner_handle, _ = runner.current_fixture
    workspace, = qa.api._request(owner, "/workspaces")
    require(owner is owner_handle and workspace["role"] == "couple_owner"
            and workspace["eventType"] == "conference" and workspace["title"] == c.TITLE
            and base == "/workspaces/" + workspace["id"], "Alt eveniment.")
    result = subprocess.run(["node", "-e", READ_STORAGE, str(UUID(user)), str(UUID(workspace["id"])), c.TITLE],
                            cwd=Path(__file__).resolve().parents[2], env={"PATH": os.environ["PATH"]},
                            timeout=18, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL)
    require(result.returncode == 0 and result.stdout == b"ok", "Stocarea goală nu a putut fi confirmată.")
    w.assert_empty(owner, base)
    c.note("verified-storage", sessions=0, objects=0)


def exercise(owner):
    c.sign_in()
    base, grants = w.prepare(owner)
    require({"invitation.read", "invitation.write"} <= grants, "Acces incomplet la decor.")

    def read(version):
        state = qa.api._request(owner, base + "/creative-state")
        require(base == "/workspaces/" + state["workspaceId"] and state["version"] == version
                and not state["boards"] and not state["conceptTitle"] and not state["conceptDescription"],
                "Evenimentul, versiunea sau panourile diferă.")
        return state

    initial = read(0)
    require(initial["id"] is None and not initial["palette"], "Paletă preexistentă.")
    no_upload(owner, base)
    w.restore()
    decor.open_decor()
    c.controls("Fotografia rămâne pe dispozitiv.")
    c.step("M218 · fotografie locală sintetică, patru culori opace")
    with local_png() as name:
        select_file(name)
        nodes = w.wait_page("Paletă din poză", "Salvează selecția", "Salvează și deschide invitația", *COLORS)
        require(any(n.get("content-desc") == "Culori din fotografie" for n in nodes), "Lipsește previzualizarea locală.")
        boxes = [n for n in nodes if n.get("class") == "android.widget.CheckBox"]
        require(tuple(n.get("text") for n in boxes) == COLORS and all(n.get("checked") == "true" for n in boxes),
                "Culori extrase incorect sau transparență interpretată ca nuanță.")
        c.capture("M218", HEIGHT)
        preview, = [n for n in nodes if n.get("content-desc") == "Culori din fotografie"]
        x, y, right, bottom = map(int, re.findall(r"-?\d+", preview.get("bounds")))
        edge = min(right-x,bottom-y)
        left = (x + right - edge) / 2
        top = (y + bottom - edge) / 2
        def markers(label, selected):
            with Image.open(c.target / (label + ".png")) as photo:
                image = photo.convert("RGB")
                for i, column in enumerate((10,30,44,54)):
                    px, py = round(left+(column+.5)*edge/64), round(top+31.5*edge/64)
                    expected = tuple(bytes.fromhex(COLORS[i][1:]))
                    require(all(abs(a-b) < 4 for a,b in zip(image.getpixel((px,py)),expected)), "Altă culoare sub marcaj.")
                    whites = sum(min(image.getpixel((px,py+d))) >= 248 for d in range(12,21))
                    require((whites >= 2) == (i < selected), "Marcajul nu reflectă selecția.")
        markers("M218",4)
        require(read(0) == initial, "Selecția locală a salvat date înainte de confirmare.")
        no_upload(owner, base)

    c.step("M218 · selecție parțială după eliminarea imaginii locale")
    c.click(COLORS[-1])
    require(c.controls(COLORS[-1]).get("checked") == "false", "Culoarea nu s-a debifat.")
    c.capture("M218-selected", HEIGHT)
    markers("M218-selected",3)
    c.click("Salvează selecția")
    w.wait_page(decor.PANELS, "Paletă · 3/20")
    saved = read(1)
    UUID(saved["id"])
    selected = COLORS[:-1]
    require(tuple(item["hex"] for item in saved["palette"]) == selected
            and len({UUID(item["id"]) for item in saved["palette"]}) == len(selected)
            and all(set(item) == {"id", "name", "hex"} and item["name"] == "Fotografie · " + item["hex"]
                    for item in saved["palette"]) and name not in json.dumps(saved),
            "Paleta salvată conține date suplimentare sau culori incorecte.")
    no_upload(owner, base)
    c.step("M218 · recitire independentă după repornire")
    w.restore()
    decor.open_decor()
    c.controls("Paletă · 3/20")
    c.capture("palette-restored", HEIGHT)
    for value in selected:
        c.controls("Fotografie · " + value + " · " + value)
    require(read(1) == saved, "Paleta diferă după repornire.")
    no_upload(owner, base)
    c.step("M218 · completează paleta și deschide invitația")
    with local_png() as second_name:
        select_file(second_name)
        nodes = w.wait_page("Paletă din poză", COLORS[-1], "Salvează și deschide invitația")
        remaining, = [n for n in nodes if n.get("class") == "android.widget.CheckBox"]
        require(remaining.get("text") == COLORS[-1] and remaining.get("checked") == "true",
                "Nuanțele deja salvate nu au fost excluse.")
    c.click("Salvează și deschide invitația")
    w.wait_page("Biblioteca de modele", "Conferință", "Temă, stil și culoare")
    complete = read(2)
    require(complete["palette"][:3] == saved["palette"] and len(complete["palette"]) == 4 and
            complete["palette"][-1]["hex"] == COLORS[-1], "Completarea a modificat culorile inițiale.")
    no_upload(owner, base)
    require(qa.api._request(owner, base + "/invitation-site") is None, "Studioul a creat o schiță.")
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
        print("PASS M218 culori locale, selecție, stocare goală și recitire.")
    except (Exception, SystemExit) as exc:
        frames = [f.lineno for f in traceback.extract_tb(exc.__traceback__)]
        c.note("failure", error=type(exc).__name__, lines=frames)
        print("FAIL M218", c.stage, type(exc).__name__, frames)
        sys.exit(1)
    finally:
        (c.target / "audit.json").write_text(json.dumps(c.diagnostics, ensure_ascii=False, indent=2))
