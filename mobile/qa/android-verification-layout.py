#!/usr/bin/env python3
"""M006 localQa offline, după pregătirea din android-registration.sh."""
import argparse
from pathlib import Path
import re
import signal
import struct
import sys
from time import sleep

sys.dont_write_bytecode = True
from android_profiles import _access, _layout as ui, _load, profile, talkback
from verification_ui import ADDRESS, open_page

roles, ime, links, privacy = map(_load, ("roles", "ime", "links", "privacy"))
require, shell = ui.require, ui.shell
BACK, MAIL, TITLE = "Înapoi", "Deschide emailul", "Verifică emailul"
CODE, CONFIRM = "Cod de verificare, 6 cifre", "Confirmă emailul"
RESEND, CHANGE = "Retrimite emailul", "Schimbă adresa"
NO_MAIL = "Nu am găsit o aplicație de email. Deschide mesajul pe alt dispozitiv."
OFFLINE = "Nu am putut confirma retrimiterea. Verifică mesajele înainte de a cere alt cod."
CONTROLS = {BACK: "ImageButton", MAIL: "ImageButton", CODE: "EditText",
            CONFIRM: "Button", RESEND: "Button", CHANGE: "Button"}
ORDER = [label for label in CONTROLS if label != CONFIRM]
ALL = {*CONTROLS, TITLE, ADDRESS}


def frame(expected="", minimum=60, sending=False):
    """UI Automator omite noduri în afara ferestrei. Reținem numai țintele întregi."""
    nodes = ui.snapshot()
    scrolls = [n for n in nodes if n["class"] == "android.widget.ScrollView"]
    require(len(scrolls) == 1, "M006 trebuie să aibă o singură zonă derulabilă.")
    scroll = scrolls[0]
    rect = ui.bounds(scroll)
    fields = [n for n in nodes if n["class"] == "android.widget.EditText"]
    require(len(fields) <= 1 and all(n["content-desc"] == CODE and n["text"] == expected
                                    for n in fields), "Editor sau stare cod incorectă.")
    if sending and ui.find(nodes, "Button", "Se retrimite…"):
        return scroll, {}
    visible = {}
    for label, kind in CONTROLS.items():
        if not ui.find(nodes, kind, label):
            continue
        node = _access.labelled(nodes, kind, label)
        if label == CONFIRM:
            require(node["enabled"] == "false", "Confirmare activă pentru cod incomplet.")
        else:
            require(all(node[k] == "true" for k in ("enabled", "clickable", "focusable")),
                    f"Control inactiv sau fără focus — {label}")
        l, t, r, b = ui.bounds(node)
        if roles.inside(node, rect) and min(r - l, b - t) >= minimum:
            visible[label] = node
    for node in nodes:
        if node["class"] == "android.widget.TextView" and roles.inside(node, rect):
            text = " ".join(node["text"].split())
            if text in (TITLE, OFFLINE, NO_MAIL):
                visible[text] = node
            if ADDRESS in text.split():
                visible[ADDRESS] = node
    return scroll, visible


def reference():
    _, controls = frame()
    require(ALL <= controls.keys(), "M006 la 500×1055 — lipsesc " + ", ".join(sorted(ALL - controls.keys())))
    return controls


def layout(out):
    ui.capture(out / "reference.png", 500, 1055)
    for name in ("compact", "tall", "landscape"):
        with profile(name):
            size = tuple(map(int, ui.PROFILES[name][0].split("x")))
            seen, previous = set(), None
            for step in range(24):
                scroll, controls = frame(minimum=ui.MIN_PX)
                if not seen and BACK not in controls:
                    roles.swipe(scroll, toward_top=True)
                    continue
                geometry = {label: ui.bounds(node) for label, node in controls.items()}
                end = (CHANGE in controls and (geometry == previous or scroll["scrollable"] != "true"))
                if controls.keys() - seen or end:
                    ui.capture(out / f"{name}-{'bottom' if end else step}.png", *size)
                seen.update(controls)
                if end:
                    require(ALL <= seen, f"{name} — lipsă sau tăiat: " + ", ".join(sorted(ALL - seen)))
                    print(f"PASS {name} — cod gol, ținte ≥48 dp, final stabil", geometry[CHANGE], flush=True)
                    break
                previous = geometry
                roles.swipe(scroll)
            else:
                raise RuntimeError(f"{name} — nu s-a ajuns la finalul M006.")
        reference()


def gboard(out):
    require(_access.get("secure", "default_input_method").startswith("com.google.android.inputmethod.latin/"),
            "Gboard nu este implicit.")
    saved = _access.get("secure", ime.SETTING)
    try:
        full = ui.bounds(frame()[0])[3]
        _access.put("secure", ime.SETTING, "1")
        roles.click(reference()[CODE])
        ime.wait_for_ime(full)
        scroll, controls = frame()
        state = ime.ime(True)
        top = ime.ime_top()
        print("Gboard (px) — formular", ui.bounds(scroll), "tastatură", top,
              "câmp", ui.bounds(controls[CODE]) if CODE in controls else "incomplet",
              "focus", controls.get(CODE, {}).get("focused"), flush=True)
        ui.capture(out / "gboard.png", 500, 1055)
        require(CODE in controls and controls[CODE]["focused"] == "true"
                and "com.google.android.inputmethod.latin/" in state
                and ui.bounds(scroll)[3] == top < full - 60
                and ui.bounds(controls[CODE])[3] <= top - 12, "Gboard, poziție sau focus incorect.")
        # EditorInfo curent, inclusiv variantele zecimale și hexazecimale ale id-ului.
        editors = re.split(r"\binputType=", state)[1:]

        def numeric_done(block):
            values = [re.match(r"(0x[\da-fA-F]+|\d+)", block)]
            values += [re.search(r"\b" + key + r"=(0x[\da-fA-F]+|\d+)", block)
                       for key in ("imeOptions", "fieldId")]
            return (all(values) and f"packageName={ui.PKG}" in block and int(values[0][1], 0) & 15 == 2
                    and int(values[1][1], 0) & 255 == 6 and int(values[2][1], 0) == 106)

        require(any(map(numeric_done, editors)), "EditorInfo incorect — număr, Done, id 106.")
        roles.key("BACK")
        ime.ime(False)
        reference()
    finally:
        _access.put("secure", ime.SETTING, saved)
        require(_access.get("secure", ime.SETTING) == saved, "Setarea IME nu a fost restaurată.")
    print("PASS Gboard — editor numeric gol, Done neapăsat, Înapoi închide IME.")


def accessibility(out):
    from PIL import Image

    targets = {label: ui.bounds(node) for label, node in reference().items() if label in CONTROLS}
    # Dialogul are fereastră proprie. Nu suspendăm TalkBack cu UI Automator.
    with talkback() as reader:
        seen = []
        for step in range(1, 10):
            reader.tab()
            if "mInputShown=true" in reader.shell("dumpsys", "input_method"):
                roles.key("BACK")
                ime.ime(False)
            reader.check()
            path = out / f"tab-{step:02d}.png"
            ui.capture(path, 500, 1055)
            with Image.open(path) as image:
                def green(x, y):
                    r, g, b = image.getpixel((x, y))[:3]
                    return g > max(r, b) + 45

                active = [label for label, (l, t, r, b) in targets.items()
                          if all(any(green(x + d, (t + b) // 2) for d in range(5))
                                 for x in (l, r - 5))]
            if not active and not seen:
                continue
            require(len(active) == 1 and active[0] in ORDER, "Focus TalkBack absent, ambiguu sau inactiv.")
            if seen:
                require(active[0] == ORDER[(ORDER.index(seen[-1]) + 1) % len(ORDER)],
                        f"Ordine Tab incorectă după {seen[-1]}.")
            seen.extend(active)
            print(f"TalkBack {step} — {seen[-1]}", flush=True)
            if len(seen) == len(ORDER):
                break
        require(set(seen) == set(ORDER), "Traseu Tab incomplet.")
    gboard(out)


def seek(label):
    for _ in range(10):
        scroll, controls = frame(sending=label == OFFLINE)
        if label in controls:
            return controls[label]
        if controls and scroll["scrollable"] == "true":
            roles.swipe(scroll)
        else:
            sleep(.4)
    raise RuntimeError(f"Element absent sau tăiat — {label}")


def reopen(back=None):
    if back:
        roles.click(back)
    else:
        roles.key("BACK")
    nodes = ui.snapshot()
    email = ui.find(nodes, "EditText", "Email")
    resume = ui.find(nodes, "Button", "Confirmă adresa de email")
    require(email and email["text"] == ADDRESS and resume and resume["enabled"] == "true"
            and not ui.find(nodes, "EditText", CODE), "Revenire incorectă la M003.")
    roles.click(resume)  # Redeschide dialogul existent, fără o nouă înregistrare.
    return reference()


def mail_capture(path, controls, original=None):
    # reference() a verificat formularul complet, cu adresa sintetică și editor gol.
    # Păstrăm PNG-ul în RAM până la reconfirmarea ferestrei Sarbato.
    def activity():
        return shell("pidof", ui.PKG), roles.instance()

    instance = activity()
    current = instance, controls[ADDRESS]["text"]
    require(instance[0] and (original is None or current == original),
            "Procesul, instanța EntryActivity sau adresa s-au schimbat după revenire.")
    ime.ime(False)
    require(links.foreground() == roles.ENTRY, "Captură refuzată în afara formularului Sarbato.")
    png = ui.adb("exec-out", "screencap", "-p")
    require(links.foreground() == roles.ENTRY and activity() == instance,
            "Fereastra Sarbato s-a schimbat în timpul capturii.")
    require(png.startswith(b"\x89PNG\r\n\x1a\n") and len(png) >= 24
            and struct.unpack(">II", png[16:24]) == (500, 1055), "Captură M047 invalidă.")
    with path.open("xb") as file:
        file.write(png)
    return current


def mail(out, *, evidence=False):
    action, category = "android.intent.action.MAIN", "android.intent.category.APP_EMAIL"
    handlers = shell("cmd", "package", "query-activities", "--components", "-a", action, "-c", category)
    packages = set(re.findall(r"(?m)^\s*([\w.]+)/[\w.$]+", handlers))

    def inbox_records():
        # Gmail can replace its launcher with a welcome activity immediately.
        # Read only start events for the mail category, without recording inbox contents.
        own_uid = shell("cmd", "package", "list", "packages", "-U", ui.PKG)
        uid = re.search(r"uid:(\d+)", own_uid)
        require(uid, "Pachet localQa absent.")
        lines = shell("logcat -b system -d -t 500 ActivityTaskManager:I '*:S' | grep -F 'APP_EMAIL' || true")
        return {line for line in lines.splitlines() if f"from uid {uid[1]} " in line
                and f"act={action}" in line and category in line}

    if evidence:
        require("com.google.android.gm" in packages, "Gmail nu este disponibil pentru proba M047.")
        require(not any((out / name).exists() for name in ("before-mail.png", "after-mail.png")),
                "Capturile M047 există deja. Folosește un director nou.")
    previous = inbox_records()
    controls = reference()
    if evidence:
        original = mail_capture(out / "before-mail.png", controls)
    roles.click(controls[MAIL])
    if not packages:
        seek(NO_MAIL)
        ui.capture(out / "no-mail.png", 500, 1055)
        print("PASS plic — mesaj pentru dispozitiv fără aplicație de email.")
        return
    external = links.wait_window(True)
    try:
        targets = packages | {external.split("/")[0]}
        if evidence:
            require(external.startswith("com.google.android.gm/"), "Gmail nu a ajuns în prim-plan.")
            targets = {"com.google.android.gm"}
        require(any(pkg + "/" in record for record in inbox_records() - previous for pkg in targets),
                "Nu s-a confirmat intentul MAIN / APP_EMAIL din Sarbato.")
        print("PASS plic — aplicație de email Android", external, flush=True)
    finally:
        roles.key("BACK")
        direct = links.foreground() == roles.ENTRY
        if evidence and not direct:
            # Lăsăm tranziția să se încheie înainte să decidem că este necesar launcherul.
            for _ in range(10):
                sleep(.25)
                if links.foreground() == roles.ENTRY:
                    direct = True
                    break
        if evidence:
            route = "revenire directă prin Înapoi" if direct else "relansare MAIN/LAUNCHER după Înapoi"
            print(f"M047 — Gmail, {route}.", flush=True)
        if not direct:
            shell("am", "start", "-W", *roles.LAUNCH)
        links.wait_window(False)
    controls = reference()
    if evidence:
        mail_capture(out / "after-mail.png", controls, original)
        print("PASS M047 — aceeași instanță și adresă după Gmail, editor gol.", flush=True)


def actions(out):
    roles.key("HOME")
    require(b"mResumed=false" in roles.shell("dumpsys", "activity", roles.ENTRY), "Fundal neconfirmat.")
    shell("am", "start", "-W", *roles.LAUNCH)
    links.wait_window(False)
    reference()
    ui.capture(out / "resumed.png", 500, 1055)
    controls = reopen()
    roles.click(controls[CODE])
    if "mInputShown=true" in ime.shell("dumpsys", "input_method"):
        roles.key("BACK")
    _, controls = frame()
    for count in range(1, 6):
        require(CODE in controls and controls[CODE]["focused"] == "true" and CONFIRM in controls,
                "Editor sau confirmare indisponibilă.")
        roles.key("1")
        _, controls = frame("1" * count)
        require(CODE in controls and CONFIRM in controls, "Cod sau confirmare absentă.")
    print("PASS 1–5 cifre — confirmare dezactivată, fără trimitere.")
    require(BACK in controls, "Înapoi inaccesibil după introducerea cifrelor.")
    reopen(controls[BACK])
    mail(out)
    # Un mesaj inline poate mări pagina. Recitim coordonatele după fiecare acțiune.
    resend = seek(RESEND)
    privacy.offline()
    roles.click(resend)
    seek(OFFLINE)
    ui.capture(out / "resend-offline.png", 500, 1055)
    roles.click(seek(CHANGE))
    email = ui.find(ui.snapshot(), "EditText", "Email")
    require(email and email["focused"] == "true" and email["text"] == ADDRESS,
            "Adresa M003 nu este focalizată pentru editare.")
    roles.key("X")
    email = ui.find(ui.snapshot(), "EditText", "Email")
    require(email and email["text"] == "x", "Adresa nu a fost selectată integral.")
    print("PASS relansare, Înapoi nativ și din dialog, retrimitere offline, schimbarea adresei.")


def main():
    checks = {"layout": layout, "accessibility": accessibility, "actions": actions,
              "mail": lambda out: mail(out, evidence=True)}
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("output", type=Path)
    parser.add_argument("--check", choices=checks, default="layout")
    args = parser.parse_args()
    privacy.preflight()
    links.offline()
    require(ui.display() == ("500x1055", "200", "1.0", "no", False) and not _access.bound(),
            "Este necesar profilul inițial M003 fără TalkBack.")
    args.output.mkdir(parents=True, exist_ok=True)
    try:
        open_page()
        reference()
        checks[args.check](args.output)
    finally:
        roles.shell("am", "force-stop", ui.PKG)


if __name__ == "__main__":
    signal.signal(signal.SIGTERM, signal.default_int_handler)
    try:
        main()
    except (RuntimeError, privacy.Failure, OSError, KeyboardInterrupt) as error:
        sys.exit(f"FAIL M006 — {error or 'test întrerupt'}")
