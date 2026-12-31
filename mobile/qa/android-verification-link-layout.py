#!/usr/bin/env python3
"""M007 — previzualizare și link invalid pe localQa offline, fără confirmare."""
import argparse
from importlib.util import module_from_spec, spec_from_file_location
import os
from pathlib import Path
import secrets
import signal
import socket
import sys
from time import sleep
from urllib.parse import quote

sys.dont_write_bytecode = True
from android_profiles import _layout as ui, _load, profile
from verification_ui import ADDRESS, roles

spec = spec_from_file_location("link", Path(__file__).with_name("android-verification-link.py"))
link = module_from_spec(spec)
spec.loader.exec_module(link)
local, require = link.local, ui.require
privacy, network, ime = map(_load, ("privacy", "links", "ime"))
BACK = "Înapoi"
NOTICE = "Confirmă adresa doar dacă ai cerut acest email."
PREVIEW = (local.VERIFY_TITLE, NOTICE, ADDRESS, local.VERIFY_CONFIRM, BACK)
INVALID = (link.INVALID, BACK)


def frame(labels, base):
    nodes = ui.snapshot()
    # Refuzăm inclusiv textul neașteptat din descrieri, înainte de orice PNG.
    allowed = {"", "Sarbato", *labels}
    require(not ui.find(nodes, "EditText") and
            all(n[k] in allowed for n in nodes for k in ("text", "content-desc")),
            "Captură refuzată — editor sau conținut neprevăzut.")
    scroll = ui.find(nodes, "ScrollView")
    require(scroll, "Lipsește zona derulabilă a linkului.")
    rect = ui.bounds(scroll)
    visible = {}
    for label in labels:
        button = label in (BACK, local.VERIFY_CONFIRM)
        node = ui.find(nodes, "Button" if button else "TextView", label)
        if not roles.inside(node, rect):
            continue
        if button:
            target = ime.reachable(nodes, node) if base else ui.reachable(node, rect)
            require(target and node["focusable"] == "true", "Buton inactiv sau sub 48 dp.")
        visible[label] = ui.bounds(node)
    boxes = list(visible.values())
    require(all(a[3] <= b[1] for a, b in zip(boxes, boxes[1:])), "Elemente suprapuse sau inversate.")
    return scroll, visible


def capture_page(out, name, labels=PREVIEW):
    base = name not in ui.PROFILES
    size = (500, 1055) if base else tuple(map(int, ui.PROFILES[name][0].split("x")))
    seen, previous, captured = set(), None, None
    for step in range(16):
        scroll, visible = frame(labels, base)
        end = BACK in visible and (scroll["scrollable"] != "true" or visible == previous)
        if base:
            require(set(labels) == visible.keys(), "Ecran incomplet la 500×1055.")
        if base or visible.keys() - seen or (end and visible != captured):
            require(b"mResumed=true" in local.shell("dumpsys", "activity", link.TARGET),
                    "Activitatea linkului nu este în prim-plan.")
            ime.ime(False)
            filename = name if base else f"{name}-{step:02d}"
            ui.capture(out / f"{filename}.png", *size)
            captured = visible
        seen.update(visible)
        if base or end:
            require(seen == set(labels), f"{name} — text sau acțiune incompletă.")
            print(f"PASS {name} — conținut integral, ținte ≥48 dp, Înapoi", visible[BACK], flush=True)
            return
        require(scroll["scrollable"] == "true", f"{name} — final inaccesibil.")
        previous = visible
        # Gest vertical în marginea liberă, departe de confirmare.
        l, t, r, b = ui.bounds(scroll)
        x, delta = str(l + (r - l) // 32), (b - t) // 3
        ui.shell("input", "swipe", x, str(b - delta), x, str(t + delta), "650")
        sleep(.6)
    raise RuntimeError(f"{name} — derulare fără final stabil.")


def run(out):
    require(local.PKG == link.PKG == ui.PKG and local.SERIAL == ui.SERIAL == "emulator-5580"
            and not os.getenv("ADB_TRACE"), "Țintă incorectă sau ADB_TRACE activ.")
    privacy.preflight()
    network.offline()
    require(ui.display() == ("500x1055", "200", "1.0", "no", False), "Profil inițial M003 incorect.")
    out.mkdir(parents=True, exist_ok=True)
    marker = secrets.token_urlsafe(32)
    bare = link.ORIGIN + "/verify-email"
    # Nicio conexiune acceptată sau transmisă mai departe. Orice tentativă eșuează testul.
    with socket.create_server(("127.0.0.1", 0)) as guard, link.rotation.reverse(guard.getsockname()[1]):
        try:
            link.private_share(bare + "?token=" + marker + "&email=" + quote(ADDRESS, safe=""))
            link.preview(ADDRESS)
            capture_page(out, "preview")
            for name in ("compact", "tall", "landscape"):
                with profile(name):
                    capture_page(out, name)
                link.quiet(guard)
            link.preview(ADDRESS)
            roles.key("BACK")
            require(b"mResumed=true" not in local.shell("dumpsys", "activity", link.TARGET),
                    "Înapoi nu a închis previzualizarea.")
            link.quiet(guard)
            link.launch("-a", "android.intent.action.VIEW", "-c", "android.intent.category.BROWSABLE",
                        "-p", link.PKG, "-d", bare)
            capture_page(out, "invalid", INVALID)
            link.rejected(guard, "VIEW implicit fără parametri")
            link.check_history(marker)
        finally:
            local.shell("am", "force-stop", link.PKG)
            link.quiet(guard)
    privacy.offline()
    print("PASS M007 — ambele reveniri, zero conexiuni API, niciun POST.")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("output", type=Path)
    signal.signal(signal.SIGTERM, signal.default_int_handler)
    try:
        run(parser.parse_args().output)
    except (RuntimeError, privacy.Failure, link.rotation.Failure, link.intents.Failure) as error:
        sys.exit(f"FAIL M007 — {error}")
    except (Exception, KeyboardInterrupt):
        sys.exit("FAIL M007 — întrerupere sau infrastructură indisponibilă.")
