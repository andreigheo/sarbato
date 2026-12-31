#!/usr/bin/env python3
"""M037 localQa — o adresă sintetică, codul public al planșei, refuz real NestJS."""
import argparse
from contextlib import contextmanager
from io import BytesIO
import os
from pathlib import Path
import re
import signal
import socket
import sys
from time import monotonic, sleep

sys.dont_write_bytecode = True
from android_profiles import _access, _layout as ui, _load, profile, talkback
from confirmed_ui import ADDRESS, intents, local, qa, require, roles, rotation

ime, privacy = _load("ime"), _load("privacy")
PUBLIC = "482615"
TITLE, CODE, CONFIRM = local.VERIFY_TITLE, local.VERIFY_CODE, local.VERIFY_CONFIRM
RESEND, CHANGE = local.VERIFY_RESEND, local.VERIFY_CHANGE
PROMPT = f"Introdu codul primit la\n{ADDRESS}."
BACK, MAIL = "Înapoi", "Deschide emailul"
ERROR, RETRY = "Codul nu este valid. Verifică cele 6 cifre.", "Încearcă din nou"
BASE = ("500x1055", "200", "1.0", "no", False)
SIZE = (500, 1055)
ORDER = (BACK, MAIL, CODE, RETRY, RESEND, CHANGE)
PAGE = {BACK: "ImageButton", "Sarbato": "ImageView", MAIL: "ImageButton",
        TITLE: "TextView", PROMPT: "TextView", CODE: "EditText", ERROR: "TextView",
        RETRY: "Button", RESEND: "Button", CHANGE: "Button"}


def register():
    require(not local.delivery_ids(), "Identitatea de test are deja mesaje.")
    with rotation.reverse(rotation.API[1]):
        launch = local.shell("am", "start", "-S", "-W", *roles.LAUNCH)
        require(b"Status: ok" in launch, "Lansarea localQa a eșuat.")
        sleep(2)
        local.fill_registration()
        dialog = intents.submit(local, intents.DEFAULT)
    field, _, seconds = local.verification(dialog)
    require(not field.get("text") and seconds > 0, "Editor inițial sau pauză incorectă.")
    deadline = monotonic() + seconds
    require(local.verify_mail() != PUBLIC, "Coliziune cu exemplul public. Test oprit.")
    ids = local.delivery_ids()
    require(len(ids) == 1, "Este necesar exact un mesaj nou.")
    qa.no_saved_session()
    return field, ids, deadline


@contextmanager
def monitor():
    with socket.create_server(("127.0.0.1", 0), backlog=2) as listener, \
            rotation.reverse(listener.getsockname()[1]):
        yield listener
        qa.quiet(listener)
    qa.no_saved_session()
    privacy.offline()


def reject(button, ids):
    require(local.delivery_ids() == ids, "Mesajul inițial s-a schimbat.")
    with monitor() as listener:
        if isinstance(button, dict):
            roles.click(button)
        else:
            local.tap(*intents.center(button))
        qa.rejected_exchange(listener, PUBLIC)
    print("PASS M037 — POST verificare, HTTP 400 TOKEN_INVALID, fără sesiune.", flush=True)


def submit_initial(field, ids, *, keyboard=False):
    if keyboard:
        # type_at închide singur IME. Pe APK-ul nou trimitem cu Gboard activ,
        # astfel încât închiderea de după refuz să fie exclusiv a aplicației.
        local.tap(*intents.center(field))
        ime.wait_for_ime(1025)
        ui.shell("input", "keyevent", *("KEYCODE_" + digit for digit in PUBLIC))
    else:
        local.type_at(*intents.center(field), PUBLIC)
    button, nodes = intents.wait_for(local, "Button", CONFIRM)
    require(local.verification(nodes)[0].get("text") == PUBLIC, "Valoare neașteptată înainte de POST.")
    if keyboard:
        keyboard_geometry(False, nodes=[n.attrib for n in nodes])
    else:
        ime.ime(False)
    reject(button, ids)
    if keyboard:
        ime.ime(False)


def safe(nodes, allowed):
    require(nodes and all(n["text"] in allowed or not n["text"] for n in nodes),
            "Text neautorizat. Captură refuzată.")
    fields = [n for n in nodes if n["class"] == "android.widget.EditText"]
    require(len(fields) <= 1 and all(n["content-desc"] == CODE and n["text"] == PUBLIC for n in fields),
            "Editor neașteptat. Captură refuzată.")


def baseline(out):
    if "mInputShown=true" in ime.shell("dumpsys", "input_method"):
        roles.key("BACK")
    ime.ime(False)
    _, nodes = intents.wait_for(local, "TextView", qa.INVALID, timeout=15)
    field, resend, _ = local.verification(nodes)
    require(field.get("text") == PUBLIC and field.get("focused") == "true",
            "Editorul v2 nu păstrează valoarea publică și focusul.")
    app = [n.attrib for n in nodes]
    safe(app, {TITLE, PROMPT, PUBLIC, CONFIRM, resend.get("text"), qa.INVALID})
    require(ui.find(app, "TextView", PROMPT) and ui.find(app, "TextView", qa.INVALID),
            "Instrucțiune sau eroare v2 incorectă.")
    ime.ime(False)
    ui.capture(out / "android.png", *SIZE)
    print("PASS M037 baseline — eroare v2, identitate sintetică, IME închis.", flush=True)


def viewport(nodes):
    scrolls = [n for n in nodes if n["class"] == "android.widget.ScrollView"]
    require(len(scrolls) == 1, "M037 necesită o singură zonă de derulare.")
    return scrolls[0]


def frame(nodes, minimum=60):
    safe(nodes, {TITLE, PROMPT, PUBLIC, ERROR, RETRY, RESEND, CHANGE})
    scroll = viewport(nodes)
    rect = ui.bounds(scroll)
    visible = {}
    for label, kind in PAGE.items():
        if not ui.find(nodes, kind, label):
            continue
        node = _access.labelled(nodes, kind, label)
        if label in ORDER:
            require(all(node[k] == "true" for k in ("enabled", "clickable", "focusable")),
                    f"Control inactiv sau fără focus — {label}")
            l, t, r, b = ui.bounds(node)
            if min(r - l, b - t) < minimum:
                require(scroll["scrollable"] == "true", f"Țintă sub 48 dp — {label} {(l, t, r, b)}")
                continue
        if roles.inside(node, rect):
            visible[label] = node
    bounds = [ui.bounds(visible[k]) for k in (PROMPT, CODE, ERROR, RETRY, RESEND, CHANGE) if k in visible]
    require(all(a[3] <= b[1] for a, b in zip(bounds, bounds[1:])), "Elemente M037 suprapuse sau inversate.")
    return scroll, visible


def full():
    ime.ime(False)
    _, nodes = intents.wait_for(local, "Button", RESEND, timeout=8)
    qa.invalid_controls(nodes, PUBLIC)
    scroll, items = frame([n.attrib for n in nodes])
    require(items.keys() == PAGE.keys(), "M037 incomplet — " + ", ".join(
        "instrucțiune" if k == PROMPT else k for k in PAGE if k not in items))
    ime.ime(False)
    return scroll, items


def check_cells(image, field):
    # Verificăm și desenul editorului personalizat. Textul UI Automator singur
    # nu detectează cifrele acoperite sau fundalul selecției peste cele șase casete.
    l, t, r, b = ui.bounds(field)
    for i in range(6):
        x = l + round((r - l + 8) * (i + .5) / 6) - 4
        y = (t + b) // 2
        colors = [image.getpixel((u, v)) for u in range(x - 21, x + 21) for v in range(y - 11, y + 11)]
        require(any(max(c[:3]) < 145 for c in colors) and
                sum(1 for a, g, blue in colors if a > 240 and 217 < g < 242 and 215 < blue < 242) >
                len(colors) * .55 and
                any(a > 185 and max(g, blue) < 120 for a, g, blue in
                    (image.getpixel((u, v)) for u in range(x - 6, x + 6) for v in range(t, t + 5))),
                f"Caseta {i + 1} — cifră, contur sau fundal fără selecție incorect.")


def reference(out):
    from PIL import Image

    activity = rotation.activity()
    for filename in ("android.png", "resumed.png"):
        if filename == "resumed.png":
            roles.key("HOME")
            require(b"mResumed=false" in roles.shell("dumpsys", "activity", roles.ENTRY),
                    "Trecerea în fundal nu s-a confirmat.")
            require("Status: ok" in ui.shell("am", "start", "-W", *roles.LAUNCH), "Relansare eșuată.")
        _, items = full()
        require(rotation.activity() == activity, "HOME a recreat activitatea.")
        path = out / filename
        ui.capture(path, *SIZE)
        with Image.open(path) as image:
            check_cells(image.convert("RGB"), items[CODE])
    print("PASS M037 — referință, revenire HOME, șase casete fără selecție vizibilă, IME închis.", flush=True)


def seek(label, expected):
    for _ in range(18):
        nodes = ui.snapshot()
        scroll = viewport(nodes)
        field = ui.find(nodes, "EditText", CODE)
        require(not field or field["text"] == expected, "Valoare neașteptată după recreare sau tastare.")
        require(not ui.find(nodes, "TextView", ERROR) and not ui.find(nodes, "Button", RETRY),
                "Eroarea a supraviețuit recreării.")
        node = field if label == CODE else ui.find(nodes, "Button", label)
        rect = ui.bounds(scroll)
        if ui.reachable(node, rect) and roles.inside(node, rect):
            return node
        up = ui.bounds(node)[1] <= rect[1] if node else bool(ui.find(nodes, "Button", RESEND)
                                                            or label == CODE and ui.find(nodes, "Button", CONFIRM))
        roles.swipe(scroll, toward_top=up)
    raise RuntimeError(f"Control inaccesibil — {label}")


def layout(out, ids):
    for name in ("compact", "tall", "landscape"):
        before = rotation.activity()
        with profile(name):
            require(rotation.activity() != before, "Profilul nu a recreat activitatea.")
            size = tuple(map(int, ui.PROFILES[name][0].split("x")))
            roles.click(seek(CODE, ""), PUBLIC)
            require(_access.labelled(ui.snapshot(), "EditText", CODE)["text"] == PUBLIC,
                    "Valoarea publică nu a fost introdusă.")
            reject(seek(CONFIRM, PUBLIC), ids)
            ime.ime(False)
            first = ui.snapshot()
            field = _access.labelled(first, "EditText", CODE)
            require(field["focused"] == "false" and field["text"] == PUBLIC
                    and ui.find(first, "TextView", ERROR), f"{name} — stare inițială M037 incorectă.")
            seen, previous = set(), None
            for step in range(28):
                scroll, items = frame(first if step == 0 else ui.snapshot(), ui.MIN_PX)
                if not seen and BACK not in items:
                    roles.swipe(scroll, toward_top=True)
                    continue
                geometry = {k: ui.bounds(n) for k, n in items.items()}
                end = CHANGE in items and (geometry == previous or scroll["scrollable"] != "true")
                if items.keys() - seen or end:
                    ime.ime(False)
                    ui.capture(out / f"{name}-{'bottom' if end else step}.png", *size)
                seen.update(items)
                if end:
                    require(seen == PAGE.keys(), f"{name} — lipsă sau tăiat: " + ", ".join(
                        "instrucțiune" if k == PROMPT else k for k in PAGE if k not in seen))
                    print(f"PASS {name} — refuz real, ținte ≥48 dp, final stabil", geometry[CHANGE], flush=True)
                    break
                previous = geometry
                roles.swipe(scroll)
            else:
                raise RuntimeError(f"{name} — final M037 inaccesibil.")
        restored = rotation.snapshot()
        field, _, seconds = local.verification(restored)
        require(not field.get("text") and not seconds and all(n.get("text") != ERROR for n in restored),
                "După restaurare se aștepta M006 cu adresa păstrată și editor gol.")
    return field


def accessibility(out):
    from PIL import Image

    _, items = full()
    targets = {k: ui.bounds(items[k]) for k in ORDER}
    seen, captures = [], []
    # UI Automator suspendă TalkBack. Între cele două validări folosim doar Tab
    # și păstrăm cadrele în RAM până la reconfirmarea identității și a erorii.
    with talkback() as reader:
        for _ in range(len(ORDER) + 4):
            reader.tab()
            if "mInputShown=true" in reader.shell("dumpsys", "input_method"):
                roles.key("BACK")
            reader.check()
            ime.ime(False)
            data = reader.adb("exec-out", "screencap", "-p")
            with Image.open(BytesIO(data)) as image:
                require(image.size == SIZE, "Rezoluție TalkBack incorectă.")

                def green(x, y):
                    r, g, b = image.getpixel((x, y))[:3]
                    return g > max(r, b) + 45

                active = [k for k, (l, t, r, b) in targets.items()
                          if all(any(green(x + d, (t + b) // 2) for d in range(5))
                                 for x in (l, r - 5))]
            if not active and not seen:
                continue
            require(len(active) == 1, "Inel TalkBack absent sau ambiguu.")
            if seen:
                require(active[0] == ORDER[(ORDER.index(seen[-1]) + 1) % len(ORDER)],
                        f"Ordine Tab incorectă după {seen[-1]}.")
            seen.extend(active)
            captures.append(data)
            print(f"TalkBack {len(seen)} — {active[0]}", flush=True)
            if len(seen) == len(ORDER):
                break
        require(set(seen) == set(ORDER), "Traseu Tab incomplet.")
    full()
    for step, data in enumerate(captures, 1):
        with (out / f"tab-{step:02d}.png").open("xb") as file:
            file.write(data)


@contextmanager
def gboard():
    saved = _access.get("secure", ime.SETTING)
    require(_access.get("secure", "default_input_method").startswith("com.google.android.inputmethod.latin/"),
            "Este necesar Gboard implicit.")
    try:
        _access.put("secure", ime.SETTING, "1")
        require(_access.get("secure", ime.SETTING) == "1", "Gboard nu a fost activat.")
        yield
    finally:
        _access.put("secure", ime.SETTING, saved)
        require(_access.get("secure", ime.SETTING) == saved, "Setarea Gboard nu s-a restaurat.")


def keyboard_geometry(invalid, *, retry=False, nodes=None):
    if nodes is None:
        nodes = ui.snapshot()
    top = ime.ime_top()
    field = _access.labelled(nodes, "EditText", CODE)
    last = _access.labelled(nodes, "TextView" if invalid else "Button", ERROR if invalid else CONFIRM)
    if invalid:
        require(not ui.find(nodes, "Button", CONFIRM), "Tapul direct a ieșit prematur din M037.")
    else:
        require(last["enabled"] == ("false" if retry else "true")
                and not ui.find(nodes, "TextView", ERROR) and not ui.find(nodes, "Button", RETRY)
                and not ui.find(nodes, "ImageButton", MAIL) and not ui.find(nodes, "Button", CHANGE),
                "M007 — confirmarea trebuie să rămână inactivă înainte de prima editare." if retry
                else "M007 incomplet după introducerea celor șase cifre.")
    rect = ui.bounds(viewport(nodes))
    require("com.google.android.inputmethod.latin/" in ime.ime(True) and rect[3] == top
            and field["focused"] == "true" and field["text"] == PUBLIC
            and roles.inside(field, rect) and roles.inside(last, rect) and ui.bounds(last)[3] <= top - 12,
            "Gboard acoperă editorul, mesajul sau confirmarea ori s-a pierdut focusul.")
    print(f"PASS Gboard — editor {ui.bounds(field)}, spațiu sub ultimul element {top - ui.bounds(last)[3]} px.",
          flush=True)


def keyboard(out, ids):
    # Nu fotografiem nicio selecție, valoare intermediară sau tastatură.
    _, items = full()
    require(items[CODE]["focused"] == "false", "Editor focalizat automat după refuz.")
    ui.capture(out / "ime-closed.png", *SIZE)
    with monitor() as listener:
        for retry in (False, True):
            nodes = rotation.snapshot()
            field, button, _, _ = qa.invalid_controls(nodes, PUBLIC)
            ime.ime(False)
            qa.select_rejected(listener, button if retry else field, PUBLIC, retry=retry, keyboard=True)
            keyboard_geometry(not retry, retry=retry)
            # Prima cifră singură trebuie să înlocuiască tot, fără DEL sau selectare manuală.
            qa.replace_selection(listener, PUBLIC)
            keyboard_geometry(False)
            roles.key("BACK")
            ime.ime(False)
            confirm = qa.editing(rotation.snapshot(), PUBLIC)
            require(local.delivery_ids() == ids, "Mesaj suplimentar la corectare.")
            qa.reject(listener, confirm, PUBLIC)
            print(f"PASS {RETRY if retry else 'Tap direct'} — fără POST implicit, selecție integrală, M007.",
                  flush=True)

        # Ultima operație schimbă codul valid. Nu mai introducem nimic după ea.
        _, items = full()
        qa.quiet(listener)
        started = monotonic()
        roles.click(items[RESEND])
        response = qa.exchange(listener, "email-verification-requests", {"email": ADDRESS}, 202)
        require(response["data"]["accepted"] is True, "Retrimiterea nu a fost acceptată.")
        nodes = qa.inline(local, qa.SUCCESS)
        qa.countdown(nodes, started=started)
        field, _, _ = local.verification(nodes)
        require(not field.get("text") and rotation.label(nodes, CONFIRM).get("enabled") == "false"
                and any(n.get("content-desc") == MAIL for n in nodes)
                and all(n.get("text") not in (ERROR, RETRY) for n in nodes),
                "Retrimiterea nu a restabilit M006 gol cu mesajul de succes.")
        ime.ime(False)
        local.verify_mail(exclude=ids)
        updated = local.delivery_ids()
        require(ids < updated and len(updated) == 2, "Era așteptat un singur email nou.")
        print("PASS M037 → M006 — HTTP 202, mesaj, editor gol și un singur email nou.", flush=True)
        return updated


def run(check, out):
    field, ids, deadline = register()
    if check == "baseline":
        submit_initial(field, ids)
        baseline(out)
    else:
        with gboard():
            submit_initial(field, ids, keyboard=True)
            entry, _, _, _ = qa.invalid_controls(qa.inline(local, ERROR), PUBLIC)
            require(entry.get("focused") == "false", "Editor focalizat automat după refuz.")
            ime.ime(False)
            sleep(max(0, deadline - monotonic()))
            require(local.delivery_ids() == ids, "Email suplimentar la expirarea pauzei.")
            if check in ("reference", "all"):
                reference(out)
            if check == "ime":
                ids = keyboard(out, ids)
        if check in ("accessibility", "all"):
            accessibility(out)
        if check in ("layout", "all"):
            field = layout(out, ids)
        if check == "all":
            with gboard():
                submit_initial(field, ids, keyboard=True)
                ids = keyboard(out, ids)
    require(local.delivery_ids() == ids, "Mesaj suplimentar în Mailpit.")
    qa.no_saved_session()


def main():
    parser = argparse.ArgumentParser(description=__doc__, allow_abbrev=False)
    parser.add_argument("output", type=Path)
    parser.add_argument("--check", choices=("baseline", "reference", "layout", "ime", "accessibility", "all"),
                        required=True)
    args = parser.parse_args()
    require(local.PKG == ui.PKG == "ro.sarbato.mobile.localqa"
            and local.SERIAL == ui.SERIAL == "emulator-5580" and not os.getenv("ADB_TRACE")
            and rotation.API == ("127.0.0.1", 4000) and local.EMAIL == ADDRESS
            and len(ADDRESS) == 15 and re.fullmatch(r"a[0-9a-f]{6}@qa\.test", ADDRESS),
            "Configurație sau identitate localQa incorectă.")
    rotation.preflight()
    require(ui.display() == BASE and not _access.bound(), "Este necesar profilul inițial fără TalkBack.")
    qa.no_saved_session()
    args.output.mkdir(parents=True, exist_ok=True)
    try:
        run(args.check, args.output)
    finally:
        local.shell("am", "force-stop", local.PKG)


if __name__ == "__main__":
    signal.signal(signal.SIGTERM, signal.default_int_handler)
    try:
        main()
    except (rotation.Failure, intents.Failure, local.VerificationError, privacy.Failure, RuntimeError) as error:
        sys.exit(f"FAIL M037 — {error}")
    except (Exception, KeyboardInterrupt) as error:
        sys.exit(f"FAIL M037 — {type(error).__name__}")
