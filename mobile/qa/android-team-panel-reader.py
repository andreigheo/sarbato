#!/usr/bin/env python3
"""M204 · native labels and TalkBack focus on the synthetic, cancellable removal sheet."""
from importlib.util import module_from_spec, spec_from_file_location
from io import BytesIO
import json
from pathlib import Path
import signal
import sys
import traceback

sys.dont_write_bytecode = True
from PIL import Image, ImageChops
from android_profiles import _access, talkback

spec = spec_from_file_location("panel_rotation", Path(__file__).with_name("android-team-panel-rotate.py"))
r = module_from_spec(spec)
spec.loader.exec_module(r)
ui, fixture, m, c, qa, rotation, require = r.ui, r.fixture, r.m, r.c, r.qa, r.rotation, r.require
ASSIGNEE = "Alege alt responsabil"
ACTIONS = ("Reatribuie selecția", "Retrage accesul", "Renunță")
ORDER = (ASSIGNEE, m.TASK, *ACTIONS)
KINDS = ("Spinner", "CheckBox", "Button", "Button", "Button")


def guard():
    require(ui.SERIAL == _access.SERIAL == m.local.SERIAL == "emulator-5580"
            and ui.PKG == _access.PKG == m.local.PKG == "ro.sarbato.mobile.localqa"
            and ui.display() == r.BASE, "Profil localQa diferit de 500×1057, 200 dpi.")
    package = _access.TALKBACK.split("/")[0]
    require("package:" + package in _access.shell("pm", "list", "packages", package).splitlines(),
            "TalkBack nu este instalat. Proba nu instalează servicii.")
    original = _access.save_settings()
    settings = original[0]
    require(not _access.bound() and settings["secure", _access.SERVICES] in ("", "null")
            and all(settings["secure", key] in ("0", "null") for key in (_access.TOUCH, _access.ENABLED)),
            "Servicii de accesibilitate deja configurate. Proba nu le modifică.")
    return original


def labels(choice, state):
    # UiAutomation can suspend TalkBack. Only read the native tree outside the reader session.
    require(not _access.bound(), "Inspecția ierarhiei ar putea întrerupe cititorul.")
    nodes = c.screen(r.HEADING)
    texts = [n.get("text") for n in nodes]
    require(all(texts.count(label) == 1 for label in
                (r.HEADING, m.COLLEAGUE, c.TITLE, "Sarcini active vizibile · 1", ASSIGNEE)),
            "Titlul, colegul, evenimentul sau eticheta responsabilului lipsesc ori sunt ambigue.")
    selector, value = r.selector(nodes)
    require(value == choice, "Alegere diferită în lista responsabililor.")
    controls = [n for n in nodes if n.get("clickable") == "true"]
    require(tuple(n.get("class") for n in controls) == tuple("android.widget." + k for k in KINDS)
            and controls[0] is selector, "Număr, tip sau ordine neașteptată a comenzilor.")
    boxes = {}
    edge = 0
    for label, kind, node in zip(ORDER, KINDS, controls):
        require(node.get("focusable") == "true" and node.get("password") != "true",
                "Comandă fără focus sau câmp neașteptat.")
        description = node.get("content-desc", "")
        if label == ASSIGNEE:
            caption = nodes[texts.index(ASSIGNEE)]
            require(description in ("", value, ASSIGNEE) and caption.get("class") == "android.widget.TextView"
                    and texts.index(ASSIGNEE) < nodes.index(node), "Eticheta listei nu precedă selecția.")
        else:
            require(description in ("", label) and node.get("text") == label,
                    "Descriere diferită de eticheta vizibilă a comenzii.")
        if kind == "CheckBox":
            require(node.get("checkable") == node.get("checked") == "true", "Bifa sarcinii s-a pierdut.")
        edge = m.target(node, label, edge)
        boxes[label] = ui.bounds(node.attrib)
        # A separate caption and the selected name are not proof of what TalkBack speaks.
        # Never include the synthetic assignee's address in the diagnostic log.
        c.note("panel-control", state=state, visibleLabel=label, role=kind, bounds=boxes[label],
               labelSource="precedingTextView" if label == ASSIGNEE else "controlText",
               contentDescription=("selectedValue" if description == choice else description or None),
               pronunciationVerified=False,
               checked=node.get("checked") == "true" if kind == "CheckBox" else None)
    r.capture(state, nodes)
    return boxes


def green(image):
    red, channel, blue = image.convert("RGB").split()
    return ImageChops.subtract(channel, ImageChops.lighter(red, blue)).point(lambda n: 255 if n > 45 else 0)


def ring(image, baseline):
    # The dialog has its own window, separate from the editor's activity hierarchy.
    # Measure Android's green accessibility frame without attaching another service.
    # Permission checks in the dimmed editor are also green. Remove only
    # pixels already present on the same panel before TalkBack was enabled.
    mask = ImageChops.subtract(green(image), baseline)
    rect = mask.getbbox()
    if not rect:
        return None
    x, y, right, bottom = rect
    width, height = right - x, bottom - y
    count = mask.histogram()[255]
    if min(width, height) < 24 or count < 2 * (width + height):
        return None
    if mask.crop((x + 9, y + 9, right - 9, bottom - 9)).getbbox():
        return None
    return rect


def focus(reader, boxes, step, baseline):
    reader.check()
    data = reader.adb("exec-out", "screencap", "-p")
    with Image.open(BytesIO(data)) as image:
        require(image.format == "PNG" and image.size == (500, 1057), "Alt profil în timpul citirii.")
        rect = ring(image, baseline)
    reader.check()
    matches = [key for key, box in boxes.items() if rect and all(abs(a-b) <= 5 for a, b in zip(rect, box))]
    require(len(matches) <= 1, "Focalizare ambiguă în panou.")
    label = matches[0] if matches else None
    c.note("reader-focus", step=step, input="initial" if step == 0 else "Tab",
           control=label, frame=rect, talkback=True, touchExploration=True)
    if step == 0 and rect and label is None:
        require(all(rect[2] <= x or rect[3] <= y or rect[0] >= right or rect[1] >= bottom
                    for x, y, right, bottom in boxes.values()),
                "Contur inițial neidentificat peste o comandă.")
    return label, data


def walk(reader, boxes, baseline):
    # Accessibility focus may already be on the spinner before the keyboard gets focus.
    # Otherwise the first Tab must reach it. Never skip a control to find it on a later cycle.
    first, data = focus(reader, boxes, 0, baseline)
    require(first in (None, ASSIGNEE), "Prima comandă focalizată înainte de Tab nu este selectorul.")
    if first is not None:
        yield 0, first, data
    expected = 1 if first else 0
    for step in range(1, len(ORDER) + 1):
        reader.tab()
        label, data = focus(reader, boxes, step, baseline)
        if step == 1 and first == label == ASSIGNEE:
            c.note("first-tab", control=ASSIGNEE, alreadyFocused=True)
            continue
        require(label == ORDER[expected], "Focus pierdut sau ordine diferită în panou.")
        yield step, label, data
        expected += 1
        if expected == len(ORDER):
            return


def trace(choice):
    original = guard()
    activity = rotation.activity()
    boxes = labels(choice, "reader-before")
    with Image.open(c.target / "M204-reader-before.png") as original_panel:
        baseline = green(original_panel)
    c.note("baseline", greenPixels=baseline.histogram()[255], bounds=baseline.getbbox())
    visited = []
    c.note("reader-scope", nativeLabels=True, visualFocus=True, pronunciationVerified=False,
           initialState="preparedSelection")
    try:
        with talkback() as reader:
            # Tab is the only input while reading. Never send Enter or click a destructive action.
            for step, label, data in walk(reader, boxes, baseline):
                path = c.target / ("M204-reader-initial.png" if step == 0 else
                                   f"M204-reader-tab-{len(visited):02d}.png")
                with path.open("xb") as file:
                    file.write(data)
                visited.append(label)
                c.note("initial-focus" if step == 0 else "tab", control=label,
                       step=step, png=path.name, role=KINDS[len(visited)-1])
            require(tuple(visited) == ORDER, "Comenzile nu au fost parcurse integral cu TalkBack.")
            reader.check()
    finally:
        require(not _access.bound() and _access.save_settings() == original and ui.display() == r.BASE,
                "Serviciile sau profilul nu au revenit la starea inițială.")
        c.note("reader-restored", settings=True, talkbackOff=True)
    require(rotation.activity() == activity and labels(choice, "reader-after") == boxes,
            "Panoul sau comenzile s-au schimbat după citire.")


def exercise(owner, owner_id, base, actor, viewer, port):
    c.step("M204 · coorganizator și vizualizator cu sarcină activă")
    delegated, _ = fixture.invite(owner, base, actor, m.local.EMAIL, fixture.PARTNER)
    limited, _ = fixture.invite(owner, base, viewer, m.COLLEAGUE, "viewer")
    require({"task.read", "task.write", "task.assign", "team.remove", "team.update_role"} <= set(delegated["capabilities"])
            and "task.read" in limited["capabilities"] and "team.remove" not in limited["capabilities"],
            "Roluri efective nepotrivite pentru probă.")
    path, task = r.create_task(owner, base, limited["id"])

    def readback():
        data = fixture.directory(owner, base, owner_id)
        require(len(data["members"]) == 3 and not data["invitations"], "Echipa s-a schimbat.")
        for (client, uid, _), address, role, access in ((actor, m.local.EMAIL, fixture.PARTNER, delegated),
                                                      (viewer, m.COLLEAGUE, "viewer", limited)):
            fixture.check_member(data, uid, address, role, access)
            active = qa.api._request(client, base + "/bootstrap")["membership"]
            require(active["id"] == access["id"] and active["roleTemplate"] == role
                    and set(active["capabilities"]) == set(access["capabilities"]), "Acces efectiv schimbat.")
        require(qa.api._request(owner, path) == task, "Sarcina a fost modificată.")
        return {member["id"]: member["version"] for member in data["members"]}

    initial = readback()
    with rotation.reverse(port):
        c.sign_in(expected="Evenimentele mele")
        m.open_team()
        m.open_member()
        m.selected_role()
        m.press("Revocă accesul")
        spinner, current = r.portrait()
        choice = r.MEMBER if current == r.OWNER else r.OWNER
        rotation.tap(spinner)
        option, _ = c.intents.wait_for(m.local, "CheckedTextView", choice)
        rotation.tap(option)
        rotation.tap(m.checked(m.TASK, False))
        c.step("M204 · nume, roluri native, Tab și conturul de focalizare TalkBack")
        trace(choice)
        require(readback() == initial, "Apartenență modificată în timpul citirii.")
        c.back()
        nodes = c.screen("Drepturi în echipă")
        require(any(n.get("text") == m.COLLEAGUE for n in nodes), "Alt coleg după închidere.")
        m.selected_role()
        c.back()
        c.screen("Membri")
        c.screen(m.ROLE)
        c.back()
        c.screen("Mai mult")
        c.click("Schimbă evenimentul")
        c.screen("Evenimentele mele")
        c.click("Deconectare")
        m.login.welcome()
        m.login.qa.no_saved_session()
        require(readback() == initial, "Apartenență modificată după anulare.")
        c.note("verified-before-cleanup", members=3, taskUnchanged=True, accessUnchanged=True, logout=True)


if __name__ == "__main__":
    if len(sys.argv) != 2:
        sys.exit("android-team-panel-reader.py OUTPUT")
    c.target = Path(sys.argv[1])
    c.target.mkdir(mode=0o700, parents=True, exist_ok=False)
    signal.signal(signal.SIGTERM, lambda *_: sys.exit(143))
    fixture.exercise = exercise
    try:
        saved = guard()
        fixture.run()
        require(guard() == saved, "Setări finale de accesibilitate diferite.")
        print("PASS M204 · comenzi etichetate, cinci opriri cu TalkBack, profil și selecție păstrate.")
    except (Exception, SystemExit, KeyboardInterrupt) as exc:
        frames = [(Path(f.filename).name, f.lineno) for f in traceback.extract_tb(exc.__traceback__)]
        c.note("failure", error=type(exc).__name__, frames=frames)
        print("FAIL M204", c.stage, type(exc).__name__, frames, flush=True)
        sys.exit(1)
    finally:
        (c.target / "audit.json").write_text(json.dumps(c.diagnostics, ensure_ascii=False, indent=2), encoding="utf-8")
