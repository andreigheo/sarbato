#!/usr/bin/env python3
"""M047 localQa — un singur refuz real al linkului, trei profiluri, fără retrimitere."""
import argparse
from importlib.util import module_from_spec, spec_from_file_location
import os
from pathlib import Path
import secrets
import signal
import socket
import struct
import sys
from time import sleep
from urllib.parse import quote

sys.dont_write_bytecode = True
from android_profiles import _layout as ui, profile

spec = spec_from_file_location("retry", Path(__file__).with_name("android-verification-retry.py"))
retry = module_from_spec(spec)
spec.loader.exec_module(retry)
link, privacy, qa = retry.link, retry.privacy, retry.qa
local, rotation, require = retry.local, retry.rotation, retry.require
LABELS = (local.VERIFY_TITLE, retry.NOTICE, retry.ADDRESS, retry.RETRY, retry.ERROR, retry.BACK)
ALLOWED = {"", "Sarbato", *LABELS}


def frame(size, activity, tall):
    nodes = local.snapshot()
    require(nodes and not rotation.fields(nodes) and all(
        n.get("package") == link.PKG and n.get("password") != "true"
        and n.get("text", "") in ALLOWED and n.get("content-desc", "") in ALLOWED
        for n in nodes), "Captură refuzată — conținut neașteptat.")
    scrolls = [n for n in nodes if n.get("class") == "android.widget.ScrollView"]
    require(len(scrolls) == 1, "Zona derulabilă lipsește sau este ambiguă.")
    scroll = scrolls[0].attrib
    rect = left, top, right, bottom = ui.bounds(scroll)
    require(0 <= left < right <= size[0] and 0 <= top < bottom < size[1]
            and (not tall or top > 0), "Zona sigură sau decupajul nu sunt respectate.")
    visible, last, edge = {}, -1, top
    for node in nodes:
        label = node.get("text")
        if not label:
            continue
        button = label in (retry.RETRY, retry.BACK)
        kind = "Button" if button else "TextView"
        box = x, y, r, b = ui.bounds(node.attrib)
        require(label in LABELS and LABELS.index(label) > last
                and node.get("class") == "android.widget." + kind
                and left < x < r < right and edge <= y < b <= bottom,
                "Ordine, clasă sau poziție incorectă în starea 400.")
        last, edge = LABELS.index(label), b
        # UI Automator poate tăia bounds la marginile ScrollView.
        if top < y and b < bottom:
            if button:
                require(node.get("focusable") == "true" and ui.reachable(node.attrib, rect),
                        f"Acțiune inactivă sau sub 48 dp — {label} {box}")
            visible[label] = box
    require(retry.pending.activity() == activity
            and b"mInputShown=false" in local.shell("dumpsys", "input_method"),
            "Activitate schimbată sau tastatură vizibilă.")
    return rect, scroll.get("scrollable") == "true", visible


def swipe(rect, up):
    left, top, right, bottom = rect
    # Marginea liberă evită butonul de retrimitere inclusiv la un gest întrerupt.
    x = str(left + (right - left) // 32)
    margin = (bottom - top) // (8 if up else 3)
    a, b = top + margin, bottom - margin
    start, end = (a, b) if up else (b, a)
    ui.shell("input", "swipe", x, str(start), x, str(end), "650")
    sleep(.6)


def traverse(out, name, pid):
    size = tuple(map(int, ui.PROFILES[name][0].split("x")))
    activity = retry.pending.activity()
    require(activity[0] == pid, "Proces schimbat după refuz.")
    args = size, activity, name == "tall"
    seen, previous = set(), None
    for step in range(28):
        state = rect, scrollable, visible = frame(*args)
        # La recreare aplicația poate derula automat spre eroare.
        if not seen:
            if scrollable and (local.VERIFY_TITLE not in visible or previous != state):
                previous = state
                swipe(rect, up=True)
                continue
            require(local.VERIFY_TITLE in visible, f"{name} — titlu inaccesibil.")
            previous = None
        end = not scrollable or (retry.BACK in visible and previous == state)
        if end or visible.keys() - seen:
            png = local.adb("exec-out", "screencap", "-p")
            require(png.startswith(b"\x89PNG\r\n\x1a\n") and struct.unpack(">II", png[16:24]) == size
                    and frame(*args) == state, f"{name} — PNG invalid sau ecran instabil.")
            suffix = "bottom" if end else "top" if not seen else f"{step:02d}"
            with (out / f"{name}-{suffix}.png").open("xb") as file:
                file.write(png)
        seen.update(visible)
        if end:
            require(seen == set(LABELS) and retry.BACK in visible,
                    f"{name} — mesaj, adresă, titlu sau acțiune incompletă.")
            print(f"PASS M047 {name} — mesaj integral, ținte ≥48 dp, Înapoi {visible[retry.BACK]}",
                  flush=True)
            return visible[retry.BACK]
        previous = state
        swipe(rect, up=False)
    raise rotation.Failure(f"{name} — derulare fără final stabil.")


def run(out):
    require(local.PKG == link.PKG == ui.PKG == "ro.sarbato.mobile.localqa"
            and local.SERIAL == privacy.local.SERIAL == ui.SERIAL == "emulator-5580"
            and rotation.API == ("127.0.0.1", 4000) and link.ORIGIN == "http://127.0.0.1:3000"
            and not os.getenv("ADB_TRACE"), "Este necesar localQa pe Sarbato fără ADB_TRACE.")
    privacy.preflight()
    require(ui.display() == ("500x1055", "200", "1.0", "no", False), "Profil inițial incorect.")
    qa.no_saved_session()
    out.mkdir(parents=True, exist_ok=True)
    require(not any(p for name in ui.PROFILES for p in out.glob(f"{name}-*.png")),
            "Capturile există deja.")
    marker = secrets.token_urlsafe(32)
    with socket.create_server(("127.0.0.1", 0), backlog=2) as listener, \
            rotation.reverse(listener.getsockname()[1]):
        try:
            link.private_share(link.ORIGIN + "/verify-email?token=" + marker
                               + "&email=" + quote(retry.ADDRESS, safe=""))
            confirm = link.preview(retry.ADDRESS)
            link.check_history(marker)
            retry.double_confirm(listener, confirm, marker)
            link.intents.wait_for(local, "Button", retry.RETRY)
            pid, _ = retry.rejected_page()
            qa.no_saved_session()
            for name in ("compact", "tall", "landscape"):
                with profile(name):
                    if name == "tall":
                        size, dpi, _, night, cutout = ui.PROFILES[name]
                        ui.configure((size, dpi, "1.5", night, cutout))
                    x, y, r, b = traverse(out, name, pid)
                    if name == "landscape":
                        local.tap((x + r) // 2, (y + b) // 2)
                        sleep(.7)
                        require(b"mResumed=true" not in local.shell("dumpsys", "activity", link.TARGET),
                                "Înapoi nu a închis starea 400.")
                qa.quiet(listener)
                if name != "landscape":
                    require(retry.rejected_page()[0] == pid, "Starea inițială nu s-a păstrat.")
            link.check_history(marker)
        finally:
            local.shell("am", "force-stop", link.PKG)
        qa.quiet(listener)
    qa.no_saved_session()
    link.check_history(marker)
    print("PASS M047 — un POST, HTTP 400 TOKEN_INVALID, Înapoi, fără retrimitere sau sesiune.")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__, allow_abbrev=False)
    parser.add_argument("out", type=Path)
    signal.signal(signal.SIGTERM, signal.default_int_handler)
    try:
        run(parser.parse_args().out)
    except (rotation.Failure, privacy.Failure, link.intents.Failure, local.VerificationError,
            RuntimeError) as error:
        sys.exit(f"FAIL M047 — {error}")
    except (Exception, KeyboardInterrupt):
        sys.exit("FAIL M047 — întrerupere sau infrastructură locală indisponibilă.")
