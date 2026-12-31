#!/usr/bin/env python3
"""M211 · synthetic rear sensor only. No permission changes, screenshots or image reads."""
from importlib.util import module_from_spec, spec_from_file_location
import json
import os
from pathlib import Path
import re
import signal
import sys
from time import monotonic, sleep
import traceback

sys.dont_write_bytecode = True
spec = spec_from_file_location("camera", Path(__file__).with_name("android-scan-camera-unavailable.py"))
camera = module_from_spec(spec)
spec.loader.exec_module(camera)
c, w, qa, local, runner = camera.c, camera.w, camera.qa, camera.local, camera.runner
require, HEIGHT = camera.require, camera.HEIGHT
AVD = camera.ROOT / ".local-dev/sarbato-avd/Sarbato.avd"
FLASH, SHUTTER = "Bliț", "Fotografiază documentul"


def host_profile():
    # No ADB calls until the local emulator binary, process and both INIs agree.
    require(not any(os.getenv(key) for key in ("ADB_TRACE", "ADB_SERVER_SOCKET", "ANDROID_ADB_SERVER_ADDRESS",
                                                "ANDROID_ADB_SERVER_PORT", "ADB_SERVER_PORT"))
            and local.SERIAL == "emulator-5580" and local.PKG == "ro.sarbato.mobile.localqa"
            and HEIGHT == 1056, "Transport sau profil nepermis.")
    for filename, identity, rear in (("config.ini", "AvdId", {"none", "emulated"}),
                                     ("hardware-qemu.ini", "avd.id", {"emulated"})):
        file = AVD / filename
        require(file.resolve(strict=True) == file, "Configurație externă.")
        data = file.read_text()
        require(not re.search(r"webcam|virtualscene|/dev/video|v4l2", data, re.I),
                "Sursă de imagine nepermisă.")
        for key, allowed in ((identity, {"Sarbato"}), ("hw.camera.front", {"none"}), ("hw.camera.back", rear)):
            values = re.findall(r"(?mi)^\s*" + re.escape(key) + r"\s*=\s*(.*?)\s*$", data)
            require(len(values) == 1 and values[0] in allowed, "Profilul nu confirmă camera sintetică.")

    processes = []
    expected = {"-avd": "Sarbato", "-port": "5580", "-camera-back": "emulated", "-camera-front": "none"}
    for proc in Path("/proc").glob("[0-9]*"):
        try:
            if proc.stat().st_uid != os.getuid():
                continue
            exe = (proc / "exe").readlink()
            if exe.name not in {"qemu-system-x86_64", "qemu-system-x86_64-headless"}:
                continue
            args = (proc / "cmdline").read_bytes().decode().rstrip("\0").split("\0")[1:]
        except (FileNotFoundError, PermissionError, ProcessLookupError):
            continue
        if "Sarbato" not in args and "5580" not in args:
            continue
        for option, value in expected.items():
            require(args.count(option) == 1 and args[args.index(option) + 1:args.index(option) + 2] == [value],
                    "Pornire QEMU ambiguă sau fără cameră sintetică.")
        require(not any(re.search(r"webcam|virtualscene|/dev/video|v4l2|hw\.camera|^@|^-qemu$|^-ports|^-video", a, re.I)
                        or a.startswith(("-avd=", "-port=", "-camera")) and a not in expected for a in args),
                "Opțiuni QEMU suplimentare de profil sau cameră.")
        # Bind the running QEMU to this checkout's AVD, not another AVD named Sarbato.
        for fd in (proc / "fd").iterdir():
            try:
                if fd.readlink().is_relative_to(AVD):
                    break
            except FileNotFoundError:
                continue
        else:
            raise c.rotation.Failure("QEMU nu are deschis profilul local Sarbato.")
        start = (proc / "stat").read_text().rsplit(")", 1)[1].split()[19]
        processes.append((proc.name, start))
    require(len(processes) == 1, "Nu există un singur proces QEMU Sarbato sintetic.")
    return processes[0]


def check_device(identity):
    require(host_profile() == identity, "Procesul emulatorului s-a schimbat.")
    require(local.adb("emu", "avd", "name").splitlines()[:1] == [b"Sarbato"]
            and any(local.shell("getprop", key).strip() == b"1" for key in ("ro.kernel.qemu", "ro.boot.qemu")),
            "Dispozitivul nu este emulatorul Sarbato.")
    count = local.shell("dumpsys media.camera | sed -n '/Number of camera devices:/p'")
    require(re.fullmatch(rb"\s*Number of camera devices:\s*1\s*", count),
            "Numărul camerelor nu corespunde profilului sintetic.")
    states = local.shell("dumpsys package " + camera.PKG + " | grep -F 'android.permission.CAMERA:'").splitlines()
    require(len(states) == 1 and re.match(rb"\s*android\.permission\.CAMERA: granted=true\b", states[0]),
            "Permisiunea camerei nu este deja acordată.")


def bounds(node):
    x, y, right, bottom = map(int, re.findall(r"-?\d+", node.get("bounds", "")))
    require(0 <= x < right <= 500 and 0 <= y < bottom <= HEIGHT and min(right - x, bottom - y) >= 60,
            "Control incomplet sau mai mic de 48 dp.")
    return x, y, right, bottom


def viewfinder():
    deadline = monotonic() + 24
    while monotonic() < deadline:
        camera.focused(camera.CAMERA)
        nodes = local.snapshot()
        require({n.get("package") for n in nodes if n.get("package")} == {camera.PKG}
                and not c.rotation.fields(nodes), "Altă fereastră în vizor.")
        labels = [n.get("text") for n in nodes if n.get("text")]
        require(set(labels) <= {camera.TITLE}, "Mesaj neașteptat în locul vizorului.")
        if not labels:
            sleep(.25)
            continue
        buttons = [n for n in nodes if n.get("clickable") == "true"]
        controls = {n.get("content-desc"): n for n in buttons}
        require(labels == [camera.TITLE] and len(buttons) == 3 and set(controls) == {camera.BACK, FLASH, SHUTTER},
                "Titlu sau comenzi de cameră incorecte.")
        if controls[SHUTTER].get("enabled") != "true":
            sleep(.25)
            continue
        positions = {key: bounds(n) for key, n in controls.items()}
        back, flash, shutter = (positions[key] for key in (camera.BACK, FLASH, SHUTTER))
        heading, = [n for n in nodes if n.get("text") == camera.TITLE]
        title = tuple(map(int, re.findall(r"-?\d+", heading.get("bounds", ""))))
        # Native bounds only. The live preview and the photograph stay protected.
        require(len(title) == 4 and title[0] >= back[2] and title[2] <= 500
                and abs(title[0] + title[2] - 560) <= 2 and 0 <= title[1] < title[3] <= 94,
                "M211 — titlul nu este centrat în spațiul de după săgeată.")
        expected = {FLASH: (38, 920, 110, 992), SHUTTER: (188, 894, 312, 1018)}
        for label, reference in expected.items():
            deltas = [actual - target for actual, target in zip(positions[label], reference)]
            c.note("control-alignment", label=label, bounds=positions[label], delta=deltas)
            require(max(map(abs, deltas)) <= 2, "M211 — poziție sau diametru diferit în vizor.")
        require(controls[camera.BACK].get("enabled") == "true" and back[2] < 250 and back[3] < HEIGHT // 3
                and flash[2] <= shutter[0] and shutter[1] > HEIGHT // 2
                and abs(shutter[0] + shutter[2] - 500) <= 2
                and abs(flash[1] + flash[3] - shutter[1] - shutter[3]) <= 2,
                "Poziții incorecte ale comenzilor din vizor.")
        c.note("viewfinder", bounds=positions, title=title, flashAvailable=controls[FLASH].get("enabled") == "true")
        return controls
    raise c.rotation.Failure("Declanșatorul nu s-a activat.")


def exercise(owner, identity):
    c.sign_in()
    base, _ = w.prepare(owner)
    grants = runner.test_plan(owner, base, "PLUS")
    require({"document.read", "document.write", "document.upload"} <= grants, "Acces incomplet la Documente.")

    def documents():
        camera.focused(camera.ENTRY)
        w.wait_page("Documente", camera.TITLE, camera.scan.OPEN, "Nu am găsit documente.")

    def unchanged():
        require(camera.photos() == initial, "Destinație rămasă sau fotografie Sarbato modificată.")
        require(qa.api._request(owner, "/documents?workspaceId=" + base.split("/")[-1])["items"] == [],
                "Document creat în timpul probei.")
        camera.scan.media.no_upload(owner, base)

    def pending():
        rows = camera.photos()
        added = rows.keys() - initial.keys()
        require(initial.items() <= rows.items() and len(added) == 1, "Rezervarea temporară nu este unică.")
        key, = added
        require(rows[key][0] == b"1" and rows[key][1] in (b"0", b"NULL", b"null"),
                "Rezervarea nu este privată și goală.")
        return key

    def tap(controls, label):
        require(host_profile() == identity, "Proces QEMU schimbat.")
        camera.focused(camera.CAMERA)
        c.rotation.tap(controls[label])

    c.step("M211 · Documente, profil sintetic și stocare inițială")
    w.restore()
    w.enter_more()
    c.click("Documente")
    documents()
    initial = camera.photos()
    unchanged()
    for action in (camera.BACK, SHUTTER):
        c.step("M211 · vizor sintetic · " + action)
        scan = c.controls(camera.TITLE)
        check_device(identity)
        camera.focused(camera.ENTRY)
        c.rotation.tap(scan)
        try:
            controls = viewfinder()
            row = pending()
            require(controls[FLASH].get("selected") == "false", "Bliț activ implicit.")
            if action == SHUTTER and controls[FLASH].get("enabled") == "true":
                for selected in ("true", "false"):
                    tap(controls, FLASH)
                    controls = viewfinder()
                    require(controls[FLASH].get("selected") == selected, "Starea blițului nu s-a schimbat.")
                c.note("flash-toggle", restored=True)
            require(pending() == row, "Rezervare schimbată înainte de declanșare.")
            tap(controls, action)
            if action == SHUTTER:
                c.step("M211 · decodare în editor și eliminarea fotografiei temporare")
                nodes = w.wait_page(camera.TITLE, "Rotește 90°", "Resetează colțurile")
                camera.focused(camera.ENTRY)
                photo, = [n for n in nodes if n.get("content-desc") == "Fotografia documentului"]
                left, top, right, bottom = bounds(photo)
                require((right - left, bottom - top) == (460, 540), "Cadru de ajustare incomplet.")
                unchanged()
                c.note("editor", photoLoaded=True, pendingRowDeleted=True)
                c.click("Renunță la fotografie")
            documents()
            unchanged()
            c.note("cancelled", via=action, pendingRowDeleted=True, documents=0)
        except (Exception, SystemExit, KeyboardInterrupt):
            # Only the app can clean its own pending destination. Never delete
            # gallery entries or interact with a permission dialog.
            try:
                require(host_profile() == identity, "Proces QEMU schimbat.")
                if camera.photos() != initial:
                    camera.focused(camera.CAMERA)
                    c.back()
                    documents()
                unchanged()
            except Exception:
                c.note("camera-cleanup-not-confirmed")
            raise

    c.back()
    w.more()
    c.click("Schimbă evenimentul")
    w.wait_page("Evenimentele mele", c.TITLE)
    c.click("Deconectare")
    runner.login.welcome()
    runner.login.qa.no_saved_session()
    unchanged()
    check_device(identity)
    c.note("verified", synthetic=True, capturedToEditor=True, screenshots=0, newPhotos=0, documents=0, logout=True)


if __name__ == "__main__":
    if len(sys.argv) != 2:
        sys.exit("android-scan-camera-virtual.py OUTPUT")
    c.target = Path(sys.argv[1])
    c.target.mkdir(mode=0o700, parents=True, exist_ok=False)
    signal.signal(signal.SIGTERM, lambda *_: sys.exit(143))
    try:
        profile = host_profile()
        camera.native_only()
        check_device(profile)
        c.note("profile", avd="Sarbato", port=5580, rear="emulated", front="none", permissionAlreadyGranted=True)
        runner.run(lambda owner: exercise(owner, profile), HEIGHT)
        print("PASS M211 · vizor sintetic, editor, anulare, zero fotografii sau documente păstrate.")
    except (Exception, SystemExit, KeyboardInterrupt) as exc:
        frames = [(Path(f.filename).name, f.lineno) for f in traceback.extract_tb(exc.__traceback__)]
        c.note("failure", error=type(exc).__name__, frames=frames)
        print("FAIL M211", c.stage, type(exc).__name__, frames, flush=True)
        sys.exit(1)
    finally:
        (c.target / "audit.json").write_text(json.dumps(c.diagnostics, ensure_ascii=False, indent=2), encoding="utf-8")
