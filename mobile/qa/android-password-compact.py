#!/usr/bin/env python3
"""M005 compact — redeschide Gboard după apariția regulilor, fără trimitere."""
from importlib.util import module_from_spec, spec_from_file_location
from pathlib import Path
import re
import signal
import sys
from time import sleep

sys.dont_write_bytecode = True
from android_profiles import profile

spec = spec_from_file_location("password_layout", Path(__file__).with_name("android-password-layout.py"))
qa = module_from_spec(spec)
spec.loader.exec_module(qa)
ui, roles, ime, require = qa.ui, qa.roles, qa.ime, qa.require


def keyboard_top():
    # ime.ime_top() este specific rezoluției 500×1055.
    frame = re.search(r"type=ime frame=\[0,(\d+)\]\[640,1136\].*?visible=true",
                      ime.shell("dumpsys", "window"))
    return int(frame[1]) if frame else 0


def compact(path, nodes, visible):
    require(visible == qa.RULES.keys(), "Reguli incomplete înainte de deschiderea Gboard.")
    field = ui.find(nodes, "EditText", qa.form.PASSWORD)
    full = qa.viewport(nodes)[3]
    start = ui.bounds(field)[1]
    rules = {label: ui.bounds(ui.find(nodes, "TextView", label)) for label in qa.RULES}
    offsets = {label: box[3] - start for label, box in rules.items()}
    needed = max(offsets.values())
    if "mInputShown=true" not in ime.shell("dumpsys", "input_method"):
        roles.click(field)
    previous = None
    for _ in range(24):
        sleep(.4)
        top = keyboard_top()
        if not 0 < top < full:
            previous = None
            continue
        nodes, _ = qa.inspect()
        rect = qa.viewport(nodes)
        field = ui.find(nodes, "EditText", qa.form.PASSWORD)
        geometry = rect, field and ui.bounds(field), top
        if previous == geometry and rect[3] == top:
            break
        previous = geometry
    else:
        raise RuntimeError("Gboard și formularul nu s-au stabilizat la aceeași limită.")
    state = ime.ime(True)
    ime.check_action(qa.form.PASSWORD, state)
    require("com.google.android.inputmethod.latin/" in state and field
            and field["focused"] == field["password"] == "true" and field["text"] in qa.MASKS,
            "Gboard, focus sau mască neconfirmată. Captură refuzată.")
    ui.capture(path, 640, 1136)
    _, y, _, bottom = ui.bounds(field)
    available = top - rect[1]
    gaps = {label: top - (y + offset) for label, offset in offsets.items()}

    def complete(nodes):
        # La limita exactă a ferestrei, comparăm înălțimea cu cea fără IME.
        seen = set()
        for label, box in rules.items():
            rule = ui.find(nodes, "TextView", label)
            if rule:
                l, t, r, b = ui.bounds(rule)
                if rect[0] <= l < r <= rect[2] and rect[1] <= t < b <= top and b - t == box[3] - box[1]:
                    seen.add(label)
        return seen

    seen = complete(nodes)
    simultaneous = seen == qa.RULES.keys()
    print(f"Compact (px) — IME y={top}, disponibil={available}, necesar={needed}, "
          f"Parolă–IME={top-bottom}, distanțe reguli–IME calculate={gaps}, "
          f"reguli vizibile={len(seen)}/3", flush=True)
    eye = ui.find(nodes, "ImageButton", "Arată parola")
    require(ui.reachable(field, rect) and ui.reachable(eye, rect), "Parolă sau ochi acoperit.")
    for step in range(1, 9):
        if seen == qa.RULES.keys():
            break
        roles.swipe(ui.find(nodes, "ScrollView"))
        nodes, _ = qa.inspect()
        ime.ime(True)
        require(keyboard_top() == qa.viewport(nodes)[3] == top, "IME deplasat la derulare.")
        seen.update(complete(nodes))
        print(f"Derulare {step} — reguli verificate {len(seen)}/3", flush=True)
    require(seen == qa.RULES.keys(), "Reguli inaccesibile chiar și prin derulare.")
    require(simultaneous or needed > available, "Regulile încap, dar Gboard le acoperă la redeschidere.")
    print("PASS M005 — " + ("toate regulile vizibile simultan." if simultaneous else
                            "spațiu insuficient, toate regulile accesibile prin derulare."))


def main(out):
    qa.form.preflight()
    require(ui.display() == ("500x1055", "200", "1.0", "no", False) and not qa._access.bound(),
            "Este necesar profilul inițial din android-registration.sh, fără TalkBack.")
    require(qa._access.get("secure", "default_input_method").startswith("com.google.android.inputmethod.latin/"),
            "Gboard nu este implicit.")
    out.mkdir(parents=True, exist_ok=True)
    with qa.setting("system", "show_password", "0"):
        try:
            roles.start()
            roles.click(ui.find(ui.snapshot(), "EditText", qa.form.EMAIL), qa.IDENTITY[qa.form.EMAIL])
            with profile("compact"):
                nodes, visible = qa.enter_password()
                with qa.setting("secure", ime.SETTING, "1"):
                    compact(out / "compact-ime.png", nodes, visible)
        finally:
            qa.local.shell("am", "force-stop", qa.local.PKG)


if __name__ == "__main__":
    signal.signal(signal.SIGTERM, signal.default_int_handler)
    try:
        main(Path(sys.argv[1]))
    except RuntimeError as error:
        sys.exit(f"FAIL M005 compact — {error}")
    except (Exception, KeyboardInterrupt):
        sys.exit("FAIL M005 compact — test întrerupt sau infrastructură indisponibilă.")
