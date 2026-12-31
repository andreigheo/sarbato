#!/usr/bin/env python3
"""M211 · native unavailable-camera path on the camera-less Sarbato AVD only."""
from importlib.util import module_from_spec, spec_from_file_location
import json
import os
from pathlib import Path
import re
import shlex
import signal
import sys
from time import monotonic, sleep
import traceback
from zipfile import ZipFile

sys.dont_write_bytecode = True
spec = spec_from_file_location("scan", Path(__file__).with_name("android-scan-flow.py"))
scan = module_from_spec(spec)
spec.loader.exec_module(scan)
runner, c, w, qa, require = scan.runner, scan.c, scan.w, scan.qa, scan.require
local, HEIGHT = c.local, scan.HEIGHT
ROOT = Path(__file__).resolve().parents[2]
PKG = "ro.sarbato.mobile.localqa"
CAMERA = PKG + "/ro.sarbato.mobile.DocumentCameraActivity"
ENTRY = PKG + "/ro.sarbato.mobile.EntryActivity"
TITLE = "Scanează documentul"
MESSAGE = "Camera nu este disponibilă. Poți alege o imagine din Documente."
BACK = "Înapoi"


def no_camera():
    # Never enumerate devices on any other target. Read only the service's count,
    # not camera clients, logs or the inventory of external capture handlers.
    require(not os.getenv("ADB_TRACE") and local.SERIAL == "emulator-5580" and local.PKG == PKG
            and local.adb("emu", "avd", "name").splitlines()[:1] == [b"Sarbato"]
            and any(local.shell("getprop", key).strip() == b"1" for key in ("ro.kernel.qemu", "ro.boot.qemu")),
            "Este necesar emulatorul Sarbato dedicat.")
    avd = ROOT / ".local-dev/sarbato-avd/Sarbato.avd"
    for config in ("config.ini", "hardware-qemu.ini"):
        settings = (avd / config).read_text()
        for side in ("front", "back"):
            require(re.findall(r"(?m)^hw\.camera\." + side + r"\s*=\s*(\S+)", settings) == ["none"],
                    "Profilul AVD permite folosirea camerei.")
    count = local.shell("dumpsys media.camera | sed -n '/Number of camera devices:/p'")
    require(re.fullmatch(rb"\s*Number of camera devices:\s*0\s*", count),
            "Serviciul Android nu confirmă zero camere.")


def native_only():
    # The common runner checks this APK against the installed package by SHA-256.
    with ZipFile(ROOT / "mobile/android/build/outputs/apk/localQa/Sarbato-localQa.apk") as apk:
        manifest = apk.read("AndroidManifest.xml")
    require(any("DocumentCameraActivity".encode(codec) in manifest for codec in ("utf-8", "utf-16le")),
            "Activitatea nativă lipsește din pachet.")
    source = ROOT / "mobile/android/src/main/java/ro/sarbato/mobile/BudgetDocuments.kt"
    action = source.read_text().split("fun WorkspaceFlow.scanDocument(", 1)[1].split("\n}", 1)[0]
    require("Intent(activity, DocumentCameraActivity::class.java)" in action and "ACTION_IMAGE_CAPTURE" not in action,
            "Nu se confirmă deschiderea exclusiv în aplicație.")


def permission():
    # A previous fixed denial could suppress a permission dialog and hide a regression.
    lines = local.shell("dumpsys package " + PKG + " | grep -F 'android.permission.CAMERA'").splitlines()
    states = [line.strip() for line in lines if b"android.permission.CAMERA:" in line]
    # A newly installed app may have only the declaration until its first request.
    require(any(line.strip() == b"android.permission.CAMERA" for line in lines)
            and len(states) <= 1 and all(b"granted=false" in state for state in states)
            and not any(flag in state for state in states
                        for flag in (b"USER_SET", b"USER_FIXED", b"POLICY_FIXED", b"SYSTEM_FIXED")),
            "Permisiunea camerei nu este în starea inițială neacordată.")
    return tuple(states)


def photos():
    # No image bytes, paths, filenames or unrelated gallery entries. Include
    # pending rows to detect an abandoned destination reserved by scanDocument.
    where = f"owner_package_name='{PKG}' AND _display_name LIKE 'Sarbato-%.jpg'"
    data = local.shell(shlex.join(["content", "query", "--uri",
                                  "content://media/external/images/media?includePending=1",
                                  "--projection", "_id:is_pending:_size", "--where", where])).strip()
    if data == b"No result found.":
        return {}
    rows = {}
    for line in data.splitlines():
        match = re.fullmatch(rb"Row: \d+ _id=(\d+), is_pending=([01]), _size=(\d+|NULL|null)", line)
        require(match and match[1] not in rows, "Starea imaginilor Sarbato nu este confirmată.")
        rows[match[1]] = (match[2], match[3])
    require(rows, "MediaStore nu a răspuns.")
    return rows


def focused(component):
    # Keep only our two allowed component names. Never interact with permission UI.
    deadline = monotonic() + 8
    while monotonic() < deadline:
        data = local.shell("dumpsys window | sed -n '/mCurrentFocus=Window{/p'")
        current = re.search(rb"\bu\d+ ([\w.]+/[\w.$]+)", data)
        if current:
            name = current[1].decode("ascii")
            require(name in (ENTRY, CAMERA), "Fereastră externă sau cerere de permisiune.")
            if name == component:
                return
        sleep(.2)
    raise c.rotation.Failure("Activitatea așteptată nu este în prim-plan.")


def unavailable():
    focused(CAMERA)
    nodes = local.snapshot()
    require({n.get("package") for n in nodes if n.get("package")} == {PKG},
            "Nu se poate verifica în siguranță activitatea camerei.")
    labels = [n.get("text") for n in nodes if n.get("text")]
    commands = [n for n in nodes if n.get("clickable") == "true"]
    require(labels.count(TITLE) == labels.count(MESSAGE) == 1 and set(labels) <= {TITLE, MESSAGE, BACK}
            and not c.rotation.fields(nodes) and len(commands) == 1, "Starea fără cameră este incompletă.")
    button, = commands
    require((button.get("content-desc") or button.get("text")) == BACK and button.get("enabled") == "true",
            "Singura comandă trebuie să fie Înapoi.")
    left, top, right, bottom = map(int, re.findall(r"-?\d+", button.get("bounds")))
    require(0 <= left < right <= 500 and 0 <= top < bottom <= HEIGHT and min(right-left, bottom-top) >= 60,
            "Comanda Înapoi este tăiată sau sub 48 dp.")
    require(not any(marker in n.get(key, "") for n in nodes for key in ("text", "content-desc", "hint")
                    for marker in ("@", "token=", "://")), "Date neașteptate în captură.")
    c.note("unavailable", nativeActivity=True, commands=1, backBounds=[left, top, right, bottom])
    return button


def exercise(owner):
    initial_permission = permission()
    c.sign_in()
    base, _ = w.prepare(owner)
    grants = runner.test_plan(owner, base, "PLUS")
    require({"document.read", "document.write", "document.upload"} <= grants, "Acces incomplet la Documente.")

    def documents():
        focused(ENTRY)
        return w.wait_page("Documente", TITLE, scan.OPEN, "Nu am găsit documente.")

    def unchanged():
        require(permission() == initial_permission and photos() == initial_photos,
                "S-a modificat permisiunea sau a rămas o fotografie Sarbato.")
        require(qa.api._request(owner, "/documents?workspaceId=" + base.split("/")[-1])["items"] == [],
                "Lista de documente a fost modificată.")
        scan.media.no_upload(owner, base)

    c.step("M211 · Documente într-o conferință nouă, fără camere pe emulator")
    w.restore()
    w.enter_more()
    c.click("Documente")
    documents()
    initial_photos = photos()
    unchanged()
    no_camera()
    focused(ENTRY)
    c.step("M211 · deschiderea scanării native fără cerere de permisiune")
    c.click(TITLE)
    focused(CAMERA)
    try:
        button = unavailable()
        require(permission() == initial_permission, "Permisiunea s-a modificat la deschidere.")
        current = photos()
        added = current.keys() - initial_photos.keys()
        require(initial_photos.items() <= current.items() and len(added) <= 1
                and all(current[key][0] == b"1" and current[key][1] in (b"0", b"NULL", b"null") for key in added),
                "Imagine modificată, publicată sau scrisă în timpul scanării.")
        focused(CAMERA)
        c.capture("M211-camera-unavailable", HEIGHT)
        c.note("media-before-back", pendingEmptyRows=len(added), newPhotos=0)
        focused(CAMERA)
        c.rotation.tap(button)
    except (Exception, SystemExit, KeyboardInterrupt):
        # Allow EntryActivity to release its own temporary destination even on
        # failure. Never dismiss a system permission prompt or edit MediaStore.
        try:
            focused(CAMERA)
            c.back()
            documents()
            unchanged()
        except Exception:
            c.note("camera-cleanup-not-confirmed")
        raise
    c.step("M211 · revenire directă la Documente și verificarea stocării")
    documents()
    unchanged()
    c.back()
    w.more()
    c.click("Schimbă evenimentul")
    w.wait_page("Evenimentele mele", c.TITLE)
    c.click("Deconectare")
    runner.login.welcome()
    runner.login.qa.no_saved_session()
    unchanged()
    c.note("verified", cameras=0, cameraPermissionGranted=False, permissionDialogObserved=False,
           newPhotos=0, retainedDestinations=0, documents=0, returnedToDocuments=True, logout=True)


if __name__ == "__main__":
    if len(sys.argv) != 2:
        sys.exit("android-scan-camera-unavailable.py OUTPUT")
    c.target = Path(sys.argv[1])
    c.target.mkdir(mode=0o700, parents=True, exist_ok=False)
    signal.signal(signal.SIGTERM, lambda *_: sys.exit(143))
    try:
        no_camera()
        native_only()
        permission()
        runner.run(exercise, HEIGHT)
        print("PASS M211 · camera indisponibilă, revenire la Documente, fără fotografie sau permisiune acordată.")
    except (Exception, SystemExit, KeyboardInterrupt) as exc:
        frames = [(Path(f.filename).name, f.lineno) for f in traceback.extract_tb(exc.__traceback__)]
        c.note("failure", error=type(exc).__name__, frames=frames)
        print("FAIL M211", c.stage, type(exc).__name__, frames, flush=True)
        sys.exit(1)
    finally:
        (c.target / "audit.json").write_text(json.dumps(c.diagnostics, ensure_ascii=False, indent=2), encoding="utf-8")
