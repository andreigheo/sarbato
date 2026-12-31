#!/usr/bin/env python3
"""M047 localQa — TalkBack și Tab după HTTP 400 TOKEN_INVALID, fără retrimitere."""
import argparse
from importlib.util import module_from_spec, spec_from_file_location
from io import BytesIO
import os
from pathlib import Path
import re
import signal
import socket
import sys

sys.dont_write_bytecode = True
from android_profiles import _access, talkback

spec = spec_from_file_location("retry", Path(__file__).with_name("android-verification-retry.py"))
retry = module_from_spec(spec)
spec.loader.exec_module(retry)
link, local, qa = retry.link, retry.local, retry.qa
rotation, privacy, require = retry.rotation, retry.privacy, retry.require
ORDER = (retry.RETRY, retry.BACK)


def validated_page():
    instance = retry.rejected_page()
    buttons = [n for n in retry.ui.snapshot() if n["class"] == "android.widget.Button"]
    require(tuple(n["text"] for n in buttons) == ORDER, "Ordine sau număr de butoane incorect.")
    targets = {}
    for node in buttons:
        rect = retry.ui.bounds(node)
        left, top, right, bottom = rect
        require(node["focusable"] == node["enabled"] == node["clickable"] == "true"
                and 0 <= left < right <= 500 and 0 <= top < bottom <= 1025
                and min(right - left, bottom - top) >= 60,
                "Buton fără focus, inactiv sau sub 48 dp.")
        targets[node["text"]] = rect
    return instance, targets


def keyboard_focus(reader):
    dump = reader.shell("dumpsys", "activity", link.TARGET)
    require("mResumed=true" in dump and "View Hierarchy:" in dump, "Activitatea linkului nu este vizibilă.")
    states = re.findall(r"^\s*android\.widget\.Button\{[\da-fA-F]+\s+V\S+\s+(\S+)",
                        dump.split("View Hierarchy:", 1)[1], re.M)
    require(len(states) == len(ORDER), "Butoanele native s-au schimbat.")
    focused = [label for label, state in zip(ORDER, states) if state[1:2] == "F"]
    require(len(focused) <= 1, "Focus nativ ambiguu.")
    return focused[0] if focused else None


def trace(listener):
    from PIL import Image

    link.intents.wait_for(local, "Button", retry.RETRY)
    qa.no_saved_session()
    instance, targets = validated_page()
    captures = []
    # UI Automator suspendă TalkBack. Între validări folosim doar Tab și dumpsys.
    with talkback() as reader:
        # Dacă primul buton are deja focus, parcurgem ciclul până revenim la el prin Tab.
        initial = keyboard_focus(reader)
        for _ in range(6):
            reader.tab()
            label = keyboard_focus(reader)
            if not captures and (label is None or (initial == retry.RETRY and label == retry.BACK)):
                continue
            require(label == ORDER[len(captures)], "Ordine Tab incorectă după refuz.")
            require(retry.pending.activity() == instance
                    and "mInputShown=false" in reader.shell("dumpsys", "input_method"),
                    "Activitate schimbată sau tastatură vizibilă.")
            qa.quiet(listener)
            reader.check()
            png = reader.adb("exec-out", "screencap", "-p")
            reader.check()
            require(keyboard_focus(reader) == label and retry.pending.activity() == instance,
                    "Focus sau activitate schimbată în timpul capturii.")
            with Image.open(BytesIO(png)) as image:
                require(image.format == "PNG" and image.size == (500, 1055), "Cadru TalkBack incorect.")

                def green(x, y):
                    r, g, b = image.getpixel((x, y))[:3]
                    return g > max(r, b) + 45

                rings = [key for key, (l, t, r, b) in targets.items()
                         if all(any(green(x + d, (t + b) // 2) for d in range(5))
                                for x in (l, r - 5))]
                require(rings == [label], "Inel TalkBack absent, ambiguu sau diferit de focusul Tab.")
            captures.append(png)
            if len(captures) == len(ORDER):
                break
        require(len(captures) == len(ORDER), "Traseu Tab incomplet.")
    # Restaurarea profilului poate recrea activitatea după ultima captură.
    require(not _access.bound() and validated_page()[1] == targets,
            "TalkBack a rămas activ sau pagina respinsă s-a schimbat.")
    return captures


def run(out):
    require(local.PKG == link.PKG == _access.PKG == "ro.sarbato.mobile.localqa"
            and local.SERIAL == privacy.local.SERIAL == _access.SERIAL == "emulator-5580"
            and rotation.API == ("127.0.0.1", 4000) and link.ORIGIN == "http://127.0.0.1:3000"
            and retry.ADDRESS == "probe@example.test" and not os.getenv("ADB_TRACE"),
            "Este necesar localQa pe Sarbato fără ADB_TRACE.")
    privacy.preflight()
    require(_access.night() == "no" and not _access.bound(), "Pornește cu night no și TalkBack oprit.")
    qa.no_saved_session()
    out.mkdir(parents=True, exist_ok=True)
    require(not any(out.glob("tab-*.png")), "Există deja capturi Tab.")
    marker = retry.secrets.token_urlsafe(32)
    with socket.create_server(("127.0.0.1", 0), backlog=2) as listener, \
            rotation.reverse(listener.getsockname()[1]):
        try:
            link.private_share(link.ORIGIN + "/verify-email?token=" + marker
                               + "&email=" + retry.quote(retry.ADDRESS, safe=""))
            confirm = link.preview(retry.ADDRESS)
            link.check_history(marker)
            retry.double_confirm(listener, confirm, marker)
            captures = trace(listener)
            qa.no_saved_session()
            link.check_history(marker)
            qa.quiet(listener)
        finally:
            local.shell("am", "force-stop", link.PKG)
        qa.quiet(listener)
    link.check_history(marker)
    for step, (label, png) in enumerate(zip(ORDER, captures), 1):
        with (out / f"tab-{step:02d}.png").open("xb") as file:
            file.write(png)
        print(f"TalkBack Tab {step} — {label}", flush=True)
    print("PASS M047 — dublu tap, un POST 400 TOKEN_INVALID, ambele butoane focalizate, fără retrimitere.")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__, allow_abbrev=False)
    parser.add_argument("out", type=Path)
    signal.signal(signal.SIGTERM, signal.default_int_handler)
    try:
        run(parser.parse_args().out)
    except (rotation.Failure, privacy.Failure, link.intents.Failure, local.VerificationError) as error:
        sys.exit(f"FAIL M047 — {error}")
    except (Exception, KeyboardInterrupt):
        sys.exit("FAIL M047 — probă întreruptă sau infrastructură TalkBack indisponibilă.")
