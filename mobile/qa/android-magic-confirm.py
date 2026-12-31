#!/usr/bin/env python3
"""M030 localQa — confirmare din link sintetic, numai previzualizare și Tab."""
from importlib.util import module_from_spec, spec_from_file_location
import os
from pathlib import Path
import re
import signal
import socket
import sys
from time import sleep

sys.dont_write_bytecode = True
from android_profiles import _access, _layout as ui, _load, profile, talkback


def load(name):
    spec = spec_from_file_location(name, Path(__file__).with_name(f"android-{name}.py"))
    module = module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


invalid = load("magic-invalid")
tabs = load("login-keyboard-accessibility")
layout = load("verification-retry-layout")
link, local, rotation, require = invalid.share, invalid.local, invalid.rotation, invalid.require
privacy, windows = layout.privacy, _load("links")
NOTICE = "Continuă doar dacă ai cerut acest link și l-ai primit la adresa ta de email."
BACK = "Înapoi"
ORDER = (invalid.REMEMBER, invalid.LOGIN, BACK)
LABELS = (invalid.TITLE, NOTICE, *ORDER)
KINDS = ("TextView", "TextView", "CheckBox", "Button", "Button")
SIZE = (500, 1055)
stage = "precondiții"


def foreground():
    require(windows.foreground() == link.TARGET, "Confirmarea nu este în prim-plan.")
    tabs.ime.ime(False)


def frame(size=SIZE, tall=False):
    nodes = [n.attrib for n in local.snapshot()]
    require(nodes and not rotation.fields(nodes) and all(
        n["package"] == link.PKG and n["password"] == "false"
        and n["content-desc"] in ("", "Sarbato") and n["text"] in ("", *LABELS)
        and (n["clickable"] != "true" or n["text"] in ORDER)
        and all(invalid.MARKER not in value for value in n.values()) for n in nodes),
        "Captură refuzată — conținut străin, date sau control neașteptat.")
    scroll = ui.find(nodes, "ScrollView")
    require(scroll, "Lipsește zona derulabilă.")
    rect = left, top, right, bottom = ui.bounds(scroll)
    require(0 <= left < right <= size[0] and 0 <= top < bottom < size[1]
            and (not tall or top > 0), "Zona sigură sau decupajul nu sunt respectate.")
    visible, last, edge = {}, -1, top
    for node in nodes:
        label = node["text"]
        if not label:
            continue
        index = LABELS.index(label)
        box = x, y, r, b = ui.bounds(node)
        require(index > last and node["class"] == "android.widget." + KINDS[index]
                and left < x < r < right and edge <= y < b <= bottom,
                "Clasă, ordine sau poziție incorectă la confirmare.")
        last, edge = index, b
        if label == invalid.REMEMBER:
            require(node["checkable"] == "true" and node["checked"] == "false",
                    "Opțiunea de memorare trebuie să fie nebifată.")
        if top < y and b < bottom:
            if label in ORDER:
                target = tabs.ime.reachable(nodes, node) if size == SIZE else ui.reachable(node, rect)
                require(target and node["enabled"] == node["focusable"] == "true",
                        f"Control inactiv, fără focus sau sub 48 dp — {label} {box}.")
            visible[label] = box
    if size == SIZE:
        require(tuple(visible) == LABELS and bottom == 1025, "Confirmare incompletă la 500×1055.")
    foreground()
    return rect, scroll["scrollable"] == "true", visible


def traverse(out, name):
    with profile(name):
        size, dpi, font, night, tall = ui.PROFILES[name]
        if font != "2.0":
            _access.put("system", "font_scale", "2.0")
            sleep(2)
        require(ui.display() == (size, dpi, "2.0", night, tall), f"Profil {name} incorect.")
        dimensions = tuple(map(int, size.split("x")))
        seen, previous = set(), None
        for step in range(24):
            state = rect, scrollable, visible = frame(dimensions, tall)
            end = not scrollable or (BACK in visible and state == previous)
            if not step or end or visible.keys() - seen:
                suffix = "top" if not step else "bottom" if end else f"{step:02d}"
                ui.capture(out / f"{name}-{suffix}.png", *dimensions)
            seen.update(visible)
            if end:
                require(seen == set(LABELS) and BACK in visible,
                        f"{name} — elemente incomplete {sorted(set(LABELS) - seen)} sau final inaccesibil.")
                print(f"PASS M030 {name} 200% — ținte ≥48 dp, Înapoi {visible[BACK]}.", flush=True)
                return
            previous = state
            layout.swipe(rect, up=False)  # marginea liberă, în afara tuturor controalelor
        raise RuntimeError(f"{name} — derulare fără final stabil.")


def focus(reader):
    dump = reader.shell("dumpsys", "activity", link.TARGET)
    require("mResumed=true" in dump and "View Hierarchy:" in dump, "Activitatea linkului nu este activă.")
    rows = re.findall(r"^\s*android\.widget\.(CheckBox|Button)\{[\da-fA-F]+\s+V\S+\s+(\S+)",
                      dump.split("View Hierarchy:", 1)[1], re.M)
    require(tuple(kind for kind, _ in rows) == KINDS[2:], "Controale native schimbate.")
    active = [label for label, (_, flags) in zip(ORDER, rows) if flags[1:2] == "F"]
    require(len(active) <= 1, "Focus nativ ambiguu.")
    return active[0] if active else None


def accessibility(out, initial):
    targets = {label: initial[label] for label in ORDER}
    pictures = []
    # UI Automator suspendă TalkBack. Între validările arborelui folosim numai Tab și dumpsys.
    with talkback() as reader:
        for _ in range(7):
            reader.tab()
            label = focus(reader)
            if not pictures and label != ORDER[0]:
                # Focalizarea inițială poate preceda primul Tab. Începem la bifă.
                continue
            require(label == ORDER[len(pictures)], "Ordine Tab incorectă.")
            foreground()
            png = reader.adb("exec-out", "screencap", "-p")
            reader.check()
            require(focus(reader) == label, "Focus schimbat în timpul capturii.")
            tabs.inspect_png(png, targets, label)
            pictures.append(png)
            if len(pictures) == len(ORDER):
                break
    require(len(pictures) == len(ORDER) and not _access.bound() and frame()[2] == initial,
            "Traseu Tab incomplet sau confirmare schimbată.")
    for step, (label, png) in enumerate(zip(ORDER, pictures), 1):
        with (out / f"tab-{step:02d}.png").open("xb") as file:
            file.write(png)
        print(f"PASS M030 Tab {step} — {label} {targets[label]}.", flush=True)


def run(out):
    global stage
    require(not os.getenv("ADB_TRACE") and local.PKG == link.PKG == ui.PKG == "ro.sarbato.mobile.localqa"
            and local.SERIAL == ui.SERIAL == "emulator-5580" and invalid.LOGIN == ui.LOGIN
            and re.fullmatch(r"[a-zA-Z0-9_-]{43}", invalid.MARKER)
            and invalid.VALID == "http://127.0.0.1:3000/magic-link?token=" + invalid.MARKER,
            "Țintă localQa sau marker sintetic incorect.")
    privacy.preflight()
    require(ui.display() == tabs.BASE and not _access.bound(), "Profil inițial incorect sau TalkBack activ.")
    link.qa.no_saved_session()
    out.mkdir(parents=True, exist_ok=True)
    # Santinelă pasivă. Nu acceptăm și nu transmitem nicio cerere.
    with socket.create_server(("127.0.0.1", 0)) as guard, rotation.reverse(guard.getsockname()[1]):
        try:
            stage = "VIEW sintetic"
            invalid.deliver("VIEW", invalid.VALID)
            invalid.intents.wait_for(local, "Button", invalid.LOGIN)
            initial = frame()[2]
            link.quiet(guard)
            ui.capture(out / "android.png", *SIZE)
            for stage in ("compact", "tall", "landscape"):
                traverse(out, stage)
                link.quiet(guard)
                require(frame()[2] == initial, "Confirmarea s-a schimbat după restaurarea profilului.")
            stage = "TalkBack"
            accessibility(out, initial)
            link.quiet(guard)
            tabs.roles.key("BACK")
            require(b"mResumed=true" not in local.shell("dumpsys", "activity", link.TARGET),
                    "Înapoi nu a închis confirmarea.")
        finally:
            local.shell("am", "force-stop", link.PKG)
            link.quiet(guard)
    privacy.offline()
    link.qa.no_saved_session()
    require(ui.display() == tabs.BASE, "Profilul inițial nu a fost restaurat.")
    print("PASS M030 — previzualizare sintetică, fără conexiuni API sau sesiune.")


if __name__ == "__main__":
    if len(sys.argv) != 2:
        sys.exit("Utilizare — python3 -B mobile/qa/android-magic-confirm.py DIRECTOR")
    signal.signal(signal.SIGTERM, signal.default_int_handler)
    try:
        run(Path(sys.argv[1]))
    except (RuntimeError, privacy.Failure, rotation.Failure, invalid.intents.Failure) as error:
        sys.exit(f"FAIL M030 — {stage} — {error}")
    except (Exception, KeyboardInterrupt) as error:
        sys.exit(f"FAIL M030 — {stage} — {type(error).__name__}")
