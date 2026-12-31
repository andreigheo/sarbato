#!/usr/bin/env python3
"""M202–M203 · Tab cu TalkBack pe o invitație sintetică, fără trimitere."""
from importlib.util import module_from_spec, spec_from_file_location
import json
from pathlib import Path
import re
import signal
import sys
import traceback

sys.dont_write_bytecode = True
from PIL import Image, ImageChops
from android_generation_reader import hierarchy
from android_profiles import _access, talkback

spec = spec_from_file_location("invite_rotation", Path(__file__).with_name("android-team-rotate.py"))
r = module_from_spec(spec)
spec.loader.exec_module(r)
m, c, qa, ui, require = r.m, r.c, r.qa, r.ui, r.require
BACK, VERIFY = "Înapoi", "Verifică accesul"
GROUPS = ("Plan", "Participanți", "Buget", "Documente", "Invitații", "Coordonare", "Logistică")
FORM = ((BACK, "ImageButton"), ("Email", "EditText"), ("Rol", "Spinner"), (VERIFY, "Button"))
RIGHTS = ((BACK, "ImageButton"), *((name, "Button") for name in GROUPS), (r.SEND, "Button"))


def guard():
    require(ui.SERIAL == _access.SERIAL == m.local.SERIAL == "emulator-5580"
            and ui.PKG == _access.PKG == m.local.PKG == "ro.sarbato.mobile.localqa"
            and ui.display() == r.BASE, "Profil localQa diferit de 500 × 1057.")
    package = _access.TALKBACK.split("/")[0]
    require("package:" + package in _access.shell("pm", "list", "packages", package).splitlines(),
            "TalkBack nu este instalat.")
    original = _access.save_settings()
    settings = original[0]
    require(not _access.bound() and settings["secure", _access.SERVICES] in ("", "null")
            and all(settings["secure", key] in ("0", "null") for key in (_access.TOUCH, _access.ENABLED)),
            "Servicii de accesibilitate deja configurate.")
    return original


def labels(frame, order):
    require(not _access.bound(), "Inspecția arborelui ar suspenda TalkBack.")
    nodes = c.screen(r.INVITE) if frame == "M202" else r.rights()
    texts = [n.get("text") for n in nodes]
    controls = [n for n in nodes if n.get("clickable") == "true"]
    require(tuple(n.get("class") for n in controls) == tuple("android.widget." + kind for _, kind in order),
            "Comenzi lipsă sau suplimentare, ori roluri native incorecte.")
    if frame == "M202":
        require(all(texts.count(key) == 1 for key in ("Email", "Rol", "Eveniment"))
                and c.TITLE in texts[texts.index("Eveniment") + 1:], "Eveniment sau etichete incorecte.")
    else:
        require(not any(n.get("class") == "android.widget.CheckBox" for n in nodes),
                "O permisiune dintr-un grup închis este expusă.")
    boxes = {}
    edge = 0
    for (label, kind), node in zip(order, controls):
        require(node.get("focusable") == "true" and node.get("password") != "true", "Control fără focus.")
        edge = m.target(node, label, edge)
        boxes[label] = ui.bounds(node.attrib)
        desc = node.get("content-desc", "")
        if label == BACK:
            require(desc == label, "Lipsește numele butonului Înapoi.")
        elif kind in ("EditText", "Spinner"):
            caption = nodes[texts.index(label)]
            require(caption.get("class") == "android.widget.TextView" and nodes.index(caption) < nodes.index(node),
                    "Etichetă absentă înaintea câmpului.")
            if kind == "EditText":
                require(not node.get("text") and desc in ("", label), "Email inițial neașteptat.")
            else:
                require(desc in ("", label, m.ROLE) and any(n.get("text") == m.ROLE for n in node.iter("node")),
                        "Rolul inițial diferă.")
        elif label in GROUPS:
            require(desc == f"{label} · Doar citire · Extinde" and label in node.get("text", "")
                    and "Doar citire" in node.get("text", ""), "Nume, acces sau stare de grup incorectă.")
            # Some UI Automator versions omit the native stateDescription attribute.
            state = node.get("state-description") or node.get("state-desc")
            require(state in (None, "", "Restrâns"), "Starea nativă contrazice grupul închis.")
            c.note("permission-group", name=label, summary="Doar citire", action="Extinde",
                   nativeState=state or None)
        else:
            require(node.get("text") == label and desc in ("", label), "Nume de comandă diferit de text.")
    return boxes


def keyboard_focus(reader, order):
    # GONE checkboxes are deliberately excluded by hierarchy()'s visible-view filter.
    buttons = [(kind, state) for kind, flags, state in hierarchy(reader)
               if kind in ("Button", "ImageButton", "CheckBox", "EditText", "Spinner")]
    if tuple(kind for kind, _ in buttons) != tuple(kind for _, kind in order):
        c.note("unexpected-controls", buttons=buttons)
    require(tuple(kind for kind, _ in buttons) == tuple(kind for _, kind in order),
            "Ierarhia nativă s-a schimbat în timpul citirii.")
    return [i for i, (_, state) in enumerate(buttons) if state[1:2] == "F"]


def green(path):
    with Image.open(path) as image:
        red, channel, blue = image.convert("RGB").split()
    return ImageChops.subtract(channel, ImageChops.lighter(red, blue)).point(lambda n: 255 if n > 45 else 0)


def ime_visible(reader):
    window = reader.shell("dumpsys", "window")
    frame = re.search(rf"type=ime frame=\[0,(\d+)\]\[500,{m.HEIGHT}\].*?visible=true", window)
    return bool(frame and 0 < int(frame[1]) < m.HEIGHT)


def trace(frame, order):
    original = guard()
    activity = m.rotation.activity()
    boxes = labels(frame, order)
    m.capture(frame + "-reader-before")
    # M203 already has seven green check marks. Only count the added focus outline.
    baseline = green(c.target / f"{frame}-reader-before.png")
    c.note("reader-scope", frame=frame, nativeLabels=True, visualFocus=True, pronunciationVerified=False)
    mismatches = []
    try:
        with talkback() as reader:
            initial = keyboard_focus(reader, order)
            c.note("initial-focus", frame=frame, observed=initial)
            require(initial in ([], [0]), "Focus inițial în mijlocul formularului.")
            for index, (label, kind) in enumerate(order):
                if index or not initial:
                    reader.tab()
                focused = keyboard_focus(reader, order)
                c.note("native-focus", frame=frame, expected=index, observed=focused)
                require(focused == [index], "Ordine Tab incorectă sau oprire în afara formularului.")
                # Gboard can finish starting after Tab leaves Email. Wait on the
                # editor and record both the IME request and its visible inset.
                if kind == "EditText":
                    for _ in range(12):
                        if ime_visible(reader):
                            break
                        c.sleep(.25)
                requested = "mInputShown=true" in reader.shell("dumpsys", "input_method")
                visible = ime_visible(reader)
                c.note("reader-keyboard", frame=frame, control=label, requested=requested, visible=visible)
                if visible:
                    if kind != "EditText":
                        reader.check()
                        ui.capture(c.target / f"{frame}-unexpected-ime-{index:02d}.png", 500, m.HEIGHT)
                    require(kind == "EditText", "Tastatură neașteptată.")
                    reader.shell("input", "keyevent", "KEYCODE_BACK")
                    c.sleep(.8)
                    require(not ime_visible(reader)
                            and keyboard_focus(reader, order) == focused, "Tastatura a mutat focalizarea.")
                reader.check()
                path = c.target / f"{frame}-reader-tab-{index:02d}.png"
                ui.capture(path, 500, m.HEIGHT)
                reader.check()
                mask = ImageChops.subtract(green(path), baseline)
                ring = mask.getbbox()
                c.note("reader-focus", frame=frame, control=label, role=kind,
                       expected=boxes[label], outline=ring, png=path.name)
                if not ring or not all(abs(a - b) <= 5 for a, b in zip(ring, boxes[label])):
                    # Tab only. Keep the remaining observations to distinguish
                    # a single bad target from focus on the entire page.
                    mismatches.append(label)
                    continue
                x, y, right, bottom = ring
                if (mask.histogram()[255] < 2 * (right - x + bottom - y)
                        or mask.crop((x+9, y+9, right-9, bottom-9)).getbbox()):
                    mismatches.append(label)
            c.note("outline-check", frame=frame, mismatches=mismatches)
            require(not mismatches, "Conturul TalkBack lipsește, e incomplet sau nu corespunde comenzii.")
    finally:
        require(not _access.bound() and _access.save_settings() == original and ui.display() == r.BASE,
                "Serviciile sau profilul nu au revenit la starea inițială.")
    require(m.rotation.activity() == activity and labels(frame, order) == boxes,
            "Formularul sau selecția s-au schimbat după parcurgere.")
    c.note("reader-restored", frame=frame, controls=len(order), talkbackOff=True)


def exercise(owner, viewer, user, initial, *, race=False):
    base = "/workspaces/" + m.team.studio.create_workspace(owner)
    member = qa.api._request(owner, base + "/bootstrap")["membership"]
    require(member["roleTemplate"] == "couple_owner" and "team.invite" in member["capabilities"]
            and qa.api._request(viewer, "/me")["user"]["id"] == user, "Cont sau acces local incorect.")

    def unchanged():
        data = qa.api._request(owner, base + "/members")
        only, = data["members"]
        require(only["id"] == member["id"] and only["role"] == "couple_owner" and not data["invitations"]
                and not qa.api._request(viewer, "/workspaces") and qa.inbox(m.COLLEAGUE) == initial,
                "Invitație, acces sau mesaj neașteptat.")

    unchanged()
    c.sign_in(c.TITLE)
    m.open_team()
    c.step("M202 · TalkBack, email gol și rol implicit")
    m.press(r.INVITE)
    trace("M202", FORM)
    c.fill("Email", m.COLLEAGUE)
    selector, = [n for n in m.rotation.snapshot() if n.get("class") == "android.widget.Spinner"]
    m.rotation.tap(selector)
    option, _ = c.intents.wait_for(m.local, "CheckedTextView", r.ROLE)
    m.rotation.tap(option)
    r.form()
    m.press(VERIFY)
    c.step("M203 · TalkBack și cele șapte grupe închise, fără activarea trimiterii")
    trace("M203", RIGHTS)
    unchanged()
    c.back()
    r.form()
    c.back()
    c.screen("Membri")
    c.back()
    c.screen("Mai mult")
    c.click("Schimbă evenimentul")
    c.screen("Evenimentele mele")
    c.click("Deconectare")
    m.login.welcome()
    m.login.qa.no_saved_session()
    unchanged()
    c.note("verified", role=r.ROLE, invitations=0, messages=0, logout=True)


if __name__ == "__main__":
    if len(sys.argv) != 2:
        sys.exit("android-team-invite-reader.py OUTPUT")
    c.target = Path(sys.argv[1])
    c.target.mkdir(mode=0o700, parents=True, exist_ok=False)
    signal.signal(signal.SIGTERM, lambda *_: sys.exit(143))
    m.exercise = exercise
    try:
        saved = guard()
        m.run()
        require(guard() == saved, "Setări finale de accesibilitate diferite.")
        print("PASS M202–M203 · TalkBack, 4 și 9 comenzi, fără trimitere.")
    except (Exception, SystemExit, KeyboardInterrupt) as exc:
        frames = [(Path(f.filename).name, f.lineno) for f in traceback.extract_tb(exc.__traceback__)]
        c.note("failure", error=type(exc).__name__, frames=frames)
        print("FAIL M202–M203", c.stage, type(exc).__name__, frames, flush=True)
        sys.exit(1)
    finally:
        (c.target / "audit.json").write_text(json.dumps(c.diagnostics, ensure_ascii=False, indent=2), encoding="utf-8")
