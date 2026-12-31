#!/usr/bin/env python3
"""M033 localQa — resetare acceptată de NestJS privat, fără cont sau livrare."""
import argparse
from importlib.util import module_from_spec, spec_from_file_location
import os
from pathlib import Path
import re
import select
import signal
import socket
import struct
import sys
from time import monotonic, sleep

sys.dont_write_bytecode = True
from android_profiles import _load, profile

spec = spec_from_file_location("reset_clock", Path(__file__).with_name("android-clock.py"))
clock = module_from_spec(spec)
spec.loader.exec_module(clock)
sent, magic, storage, limit = clock.sent, clock.magic, clock.storage, clock.limit
ui, ime, roles, qa, require = clock.ui, clock.ime, clock.roles, clock.qa, clock.require
actions, links = limit.actions, _load("links")
ADDRESS, BACK, OPEN, RESEND = clock.ADDRESS, sent.BACK, sent.OPEN, sent.RESEND
TITLE, BRAND = sent.TITLE, "Sarbato"
INFO = f"Dacă există un cont pentru {ADDRESS}, vei primi un link de resetare."
LIFETIME = "Linkul este valabil 30 de minute."
SUCCESS = "Am primit cererea. Verifică emailul."
ORDER = (BACK, OPEN, RESEND)
KINDS = {BACK: "ImageButton", BRAND: "ImageView", TITLE: "TextView", INFO: "TextView",
         LIFETIME: "TextView", OPEN: "Button", RESEND: "Button"}
stage = "precondiții"


def frame(size=magic.SIZE, tall=False, *, notice=False):
    nodes = ui.snapshot()
    scrolls = [n for n in nodes if n["class"] == "android.widget.ScrollView"]
    require(len(scrolls) == 1 and not qa.rotation.fields(nodes), "M033 nu a înlocuit formularul M032.")
    scroll = scrolls[0]
    rect = left, top, right, bottom = ui.bounds(scroll)
    require(0 <= left < right <= size[0] and 0 <= top < bottom < size[1] and (not tall or top > 0),
            f"Zonă sigură incorectă — {rect}.")
    expected = KINDS | ({SUCCESS: "TextView"} if notice else {})
    items, observed = {}, {}
    for node in nodes:
        kind = node["class"].split(".")[-1]
        text, desc = " ".join(node["text"].split()), node["content-desc"].strip()
        require(node["password"] == "false" and desc in ("", BRAND, *ORDER)
                and text in ("", *expected), "Captură refuzată — conținut M033 neașteptat.")
        if not text and not desc:
            require(node["clickable"] != "true" and kind not in ("Button", "ImageButton"),
                    "Control fără etichetă în M033.")
            continue
        label = text or desc
        require(expected.get(label) == kind and label not in observed and (not desc or desc == label),
                "Etichetă, clasă sau unicitate incorectă în M033.")
        observed[label] = node["bounds"]
        if not roles.inside(node, rect):
            continue
        if label in ORDER:
            target = ime.reachable(nodes, node) if size == magic.SIZE else ui.reachable(node, rect)
            require(target and node["enabled"] == node["focusable"] == "true",
                    f"Control inactiv sau sub 48 dp — {label} {node['bounds']}.")
        else:
            require(node["clickable"] != "true", "Acțiune suplimentară în M033.")
        items[label] = node
    # Săgeata și marca sunt pe același rând. Celelalte elemente urmează în coloană.
    if BACK in items and BRAND in items:
        require(ui.bounds(items[BACK])[2] <= ui.bounds(items[BRAND])[0], "Săgeata acoperă marca.")
    edge = max((ui.bounds(items[k])[3] for k in (BACK, BRAND) if k in items), default=top)
    for label in (TITLE, INFO, LIFETIME, OPEN, RESEND, SUCCESS):
        if label in items:
            require(edge <= ui.bounds(items[label])[1], f"Suprapunere sau ordine incorectă — {label}.")
            edge = ui.bounds(items[label])[3]
    ime.ime(False)
    if size == magic.SIZE:
        required = {OPEN, RESEND, SUCCESS} if notice else set(KINDS)
        require(required <= items.keys() and bottom == magic.entry.keyboard.FULL,
                f"M033 incomplet — lipsesc {sorted(required - items.keys())}, limite {observed}.")
    return scroll, items, observed


def page(instance):
    _, items, _ = frame()
    require(actions.active_entry() == instance, "Instanța M032/M033 s-a schimbat.")
    return items


def capture(path, size, instance):
    def foreground():
        require(links.foreground() == roles.ENTRY and actions.active_entry() == instance,
                "Captură refuzată — M033 nu mai este în prim-plan.")
    foreground()
    png = ime.adb("exec-out", "screencap", "-p")
    foreground()
    require(png.startswith(b"\x89PNG\r\n\x1a\n") and struct.unpack(">II", png[16:24]) == size,
            "Captură M033 invalidă.")
    with path.open("xb") as file:
        file.write(png)


def layout(out, process, task):
    global stage
    for stage in ("compact", "tall", "landscape"):
        with profile(stage):
            size, density, font, night, cutout = ui.PROFILES[stage]
            if font != "2.0":
                magic.access.put("system", "font_scale", "2.0")
                sleep(2)
            require(ui.display() == (size, density, "2.0", night, cutout), "Profil incorect.")
            dimensions = tuple(map(int, size.split("x")))
            instance = actions.active_entry()
            seen, previous = set(), None
            for step in range(24):
                scroll, items, observed = frame(dimensions, cutout)
                end = scroll["scrollable"] != "true" or (RESEND in items and observed == previous)
                if not step or end or items.keys() - seen:
                    suffix = "bottom" if end else str(step)
                    capture(out / f"{stage}-{suffix}.png", dimensions, instance)
                seen.update(items)
                if end:
                    require(seen == set(KINDS) and RESEND in items,
                            f"Elemente inaccesibile la 200% — {sorted(set(KINDS) - seen)}, {observed}.")
                    print(f"PASS M033 {stage} 200% — ținte ≥48 dp, final {observed[RESEND]}.", flush=True)
                    break
                previous = observed
                magic.login.draft.swipe(scroll)
            else:
                raise RuntimeError("Derulare fără final stabil.")
        require(storage.pid() == process and storage.task() == task, "Proces sau task schimbat după profil.")
        instance = actions.active_entry()
        restored = page(instance)
    return instance, restored[BACK]


def accessibility(out, items, instance):
    # Instanța privată a probei M031 verifică focusul nativ și inelul verde
    # pentru aceeași structură ImageButton, Button, Button, fără UI Automator.
    clock.ORDER, clock.page = ORDER, page
    clock.print = lambda line, **options: print(line.replace("M031 Tab", "M033 Tab"), **options)
    clock.accessibility(out, items, instance)


def pause_dialog(listener, instance, button, accepted):
    tapped = monotonic()
    require(tapped - accepted < 58, "Fereastra de testare a pauzei locale a expirat.")
    roles.click(button)
    qa.quiet(listener)
    dismiss, nodes = qa.intents.wait_for(qa.local, "Button", "Am înțeles")
    matches = [m for n in nodes if n.get("class") == "android.widget.TextView"
               if (m := re.fullmatch(r"Poți retrimite linkul peste ([1-9]|[1-5]\d|60) s\.", n.get("text", "")))]
    require(len(matches) == 1 and not qa.rotation.fields(nodes) and actions.active_entry() == instance,
            "Dialogul pauzei locale este incorect.")
    seconds = int(matches[0][1])
    require(abs(seconds - (60 - (tapped - accepted))) <= 2, "Contorul nu corespunde pauzei de 60 s.")
    return dismiss, seconds


def pause(listener, instance, button, accepted):
    dismiss, seconds = pause_dialog(listener, instance, button, accepted)
    qa.rotation.tap(dismiss)
    qa.quiet(listener)
    print(f"PASS M033 — pauză locală {seconds} s, fără POST.", flush=True)
    return page(instance)


def reference(out, listener, original, items, accepted):
    global stage
    process, task, instance = original
    capture(out / "android.png", magic.SIZE, instance)
    stage = "HOME și revenire"
    roles.key("HOME")
    dump = roles.shell("dumpsys", "activity", roles.ENTRY)
    require(b"mResumed=true" not in dump and b"Local Activity " + instance + b" State:" in dump,
            "HOME nu a trecut M033 în fundal.")
    require("Status: ok" in ime.shell("am", "start", "-W", *roles.LAUNCH), "Relansare eșuată.")
    sleep(.7)
    resumed = page(instance)
    require(storage.pid() == process and storage.task() == task and all(
            ui.bounds(items[k]) == ui.bounds(resumed[k]) for k in KINDS),
            "Proces, task sau geometrie schimbată la revenire.")
    capture(out / "resumed.png", magic.SIZE, instance)
    qa.quiet(listener)
    stage = "pauză locală înainte de 60 s"
    return pause(listener, instance, resumed[RESEND], accepted)[BACK]


def post(listener):
    host, port = actions.rotation.API
    require(host == "127.0.0.1" and port != 4000 and
            limit.membership.api._BASE == f"http://{host}:{port}/api/v1", "API privat neconfirmat.")
    actions.exchange(listener, "POST", "auth/" + actions.RESET_ROUTE, 202, {"email": ADDRESS})
    accepted = monotonic()
    qa.quiet(listener)
    require(sent.empty_inbox(ADDRESS), "Livrare Mailpit neașteptată după POST.")
    return accepted


def require_no_mail():
    result = links.shell("cmd", "package", "query-activities", "--components", "--user", "current",
                         "-a", "android.intent.action.MAIN", "-c", "android.intent.category.APP_EMAIL")
    require(result in ("", "No activities found"),
            "Proba no-mail necesită absența confirmată a aplicațiilor APP_EMAIL.")


def no_mail(listener, instance, items):
    message = "Nu am găsit o aplicație de email. Deschide mesajul pe alt dispozitiv."
    require_no_mail()
    require(links.foreground() == roles.ENTRY and actions.active_entry() == instance,
            "M033 nu este în prim-plan înainte de deschiderea emailului.")
    roles.click(items[OPEN])
    qa.quiet(listener)
    dismiss, dialog = qa.intents.wait_for(qa.local, "Button", "Am înțeles")
    texts = [n.get("text") for n in dialog if n.get("class") == "android.widget.TextView" and n.get("text")]
    require(texts == [message] and not qa.rotation.fields(dialog) and dismiss.get("clickable") == "true"
            and actions.active_entry() == instance, "Dialog incorect la lipsa aplicației de email.")
    qa.rotation.tap(dismiss)
    qa.quiet(listener)
    page(instance)
    require(links.foreground() == roles.ENTRY, "M033 nu a revenit în prim-plan după închiderea dialogului.")
    print("PASS M033 — fără APP_EMAIL, dialog exact închis, aceleași controale active în aceeași instanță.",
          flush=True)


def inbox(listener, original, items, accepted):
    global stage
    process, task, instance = original
    handlers = links.shell("cmd", "package", "query-activities", "--components",
                           "-a", "android.intent.action.MAIN", "-c", "android.intent.category.APP_EMAIL")
    packages = set(re.findall(r"(?m)^\s*([\w.]+)/[\w.$]+", handlers)) - {ui.PKG}
    require(packages and links.foreground() == roles.ENTRY, "Lipsește aplicația de email.")
    roles.click(items[OPEN])
    external = links.wait_window(True)
    try:
        # Fără UI Automator, capturi sau selectarea unui cont în aplicația externă.
        package, component = external.split("/", 1)
        chooser = package in ("android", "com.android.intentresolver", "com.google.android.intentresolver") and component.endswith(
            (".ResolverActivity", ".ChooserActivity"))
        require(chooser or package in packages, "Destinația nu este o aplicație de email sau selectorul Android.")
    finally:
        roles.key("BACK")
        direct = links.foreground() == roles.ENTRY
        if not direct:
            require("Status: ok" in links.shell("am", "start", "-W", *roles.LAUNCH), "Relansare eșuată.")
        links.wait_window(False)
    resumed = page(instance)
    require(storage.pid() == process and storage.task() == task, "Proces sau task schimbat după inbox.")
    print("PASS M033 —", "selector" if chooser else package, "→", "Back" if direct else "relansare", flush=True)

    stage = "dialog de pauză deschis la HOME"
    qa.quiet(listener)
    _, seconds = pause_dialog(listener, instance, resumed[RESEND], accepted)
    # Lăsăm dialogul deschis. M018 și M033 au aceeași componentă, dar instanțe diferite.
    def stopped():
        dump = roles.shell("dumpsys", "activity", roles.ENTRY)
        blocks = re.split(rb"(?m)^[ \t]*ACTIVITY[ \t]+", dump)[1:]
        marker = b"Local Activity " + instance + b" State:"
        return b"mResumed=true" not in dump and any(
            marker in block and b"mStopped=true" in block and b"mResumed=false" in block for block in blocks)

    roles.key("HOME")
    deadline = min(monotonic() + 6, accepted + 60)
    while not stopped():
        require(monotonic() < deadline, "M033 nu s-a oprit în fundal în timpul pauzei.")
        sleep(.15)
    require(storage.pid() == process and storage.task() == task and monotonic() < accepted + 60,
            "Proces sau task schimbat ori pauză deja expirată la HOME.")
    stage = "expirarea pauzei în fundal"
    require(not select.select([listener], [], [], max(0, accepted + 61.5 - monotonic()))[0],
            "Cerere automată înainte de retrimitere.")
    require(monotonic() - accepted > 60 and stopped() and storage.pid() == process and storage.task() == task,
            "Expirarea în fundal în același proces și task nu este confirmată.")
    stage = "revenire la M033 fără dialog de pauză învechit"
    require("Status: ok" in ime.shell("am", "start", "-W", *roles.LAUNCH), "Relansare eșuată.")
    links.wait_window(False)
    # page verifică strict conținutul ferestrei active, fără Back sau „Am înțeles”.
    button = page(instance)[RESEND]
    require(storage.pid() == process and storage.task() == task, "Proces sau task schimbat la revenire.")
    qa.quiet(listener)
    print(f"PASS M033 — dialog cu {seconds} s rămase, HOME, revenire după expirare în același task, "
          "fără dialog sau cerere automată.", flush=True)

    stage = "retrimitere după 60 s"
    clock.available()
    qa.quiet(listener)
    roles.click(button)
    require(select.select([listener], [], [], 4)[0], "Retrimiterea nu a produs o cerere.")
    # POST așteaptă în coada socketului până verificăm starea tranzitorie reală.
    nodes = ui.snapshot()
    buttons = [n for n in nodes if n["class"] == "android.widget.Button"]
    require([n["text"] for n in buttons] == [OPEN, "Se retrimite…"] and
            all(n["enabled"] == "false" for n in buttons) and actions.active_entry() == instance,
            "Starea de retrimitere sau blocarea acțiunilor lipsește.")
    post(listener)
    stage = "anunț de retrimitere"
    _, visible, _ = frame(notice=True)
    require(SUCCESS in visible and actions.active_entry() == instance, "Anunț M033 absent după retrimitere.")
    print("PASS M033 — al doilea POST 202, anunț vizibil fără derulare manuală.", flush=True)


def exercise(listener, out, check):
    global stage
    stage = "M018 → M032"
    nodes, _ = magic.entry.open_login()
    origin, instance, form = actions.open_reset(listener, actions.button(nodes, actions.RESET_OPEN), "")
    field, = qa.rotation.fields(form)
    qa.local.type_at(*qa.intents.center(field), ADDRESS)
    send = actions.button(actions.reset_form(ADDRESS), actions.RESET_SEND)
    require(actions.active_entry(editor_id=321) == instance, "Editorul M032 a fost înlocuit.")
    process, task = storage.pid(), storage.task()
    require(process.isdigit(), "Proces localQa ambiguu.")
    original = process, task, instance
    stage = "adresă liberă și POST 202"
    clock.available()
    qa.quiet(listener)
    qa.rotation.tap(send)
    accepted = post(listener)
    stage = "M033 după 202"
    items = page(instance)
    require(storage.pid() == process and storage.task() == task, "Proces sau task schimbat după 202.")
    stage = check
    arrow = None
    if check == "reference":
        arrow = reference(out, listener, original, items, accepted)
    elif check == "layout":
        instance, arrow = layout(out, process, task)
    elif check == "accessibility":
        accessibility(out, items, instance)
    elif check == "no-mail":
        no_mail(listener, instance, items)
    else:
        inbox(listener, original, items, accepted)
    stage = "săgeată → M032" if arrow else "Back Android → M032"
    qa.quiet(listener)
    if arrow:
        roles.click(arrow)
    else:
        roles.key("BACK")
    nodes = actions.reset_form(ADDRESS)
    require(actions.active_entry(editor_id=321) == instance, "Înapoi a înlocuit instanța M032.")
    stage = "M032 → M018"
    if check == "layout":
        # Schimbările de profil pot recrea și activitatea părinte.
        qa.rotation.tap(actions.button(nodes, actions.RESET_BACK))
        qa.intents.wait_for(qa.local, "TextView", limit.login.TITLE)
        magic.entry.errors.inspect(ADDRESS, 0)
        require(actions.active_entry() != instance and storage.task() == task, "Revenire incorectă la M018.")
    else:
        actions.return_from_reset(listener, origin, instance, nodes, ADDRESS, remember=True, confirmed=False)
    qa.quiet(listener)
    qa.no_saved_session()


def run(out, check):
    global stage
    require(not os.getenv("ADB_TRACE") and ui.PKG == links.PKG == limit.local.PKG == "ro.sarbato.mobile.localqa"
            and ui.SERIAL == links.SERIAL == limit.local.SERIAL == "emulator-5580"
            and ADDRESS == "ana@example.com" and actions.rotation is limit.rotation is qa.rotation,
            "Țintă, transport sau adresă incorectă.")
    magic.privacy.preflight()
    require(ui.display() == magic.login.draft.BASE and not magic.access.bound(), "Profil inițial incorect.")
    if check == "no-mail":
        require_no_mail()
    qa.no_saved_session()
    out.mkdir(parents=True, exist_ok=True)
    stage = "adresă liberă în DB și Mailpit"
    clock.available()
    with limit.membership.private_api():
        with socket.create_server(("127.0.0.1", 0), backlog=4) as listener, \
                qa.rotation.reverse(listener.getsockname()[1]):
            listener.settimeout(12)
            try:
                exercise(listener, out, check)
            finally:
                limit.login.stop_localqa()
                require(sent.empty_inbox(ADDRESS), "Livrare Mailpit neașteptată la final.")
            qa.quiet(listener)
    magic.privacy.offline()
    qa.no_saved_session()
    require(ui.display() == magic.login.draft.BASE, "Profilul inițial nu a fost restaurat.")
    print(f"PASS M033 — {check}, NestJS privat, zero livrări Mailpit, fără sesiune.")


if __name__ == "__main__":
    signal.signal(signal.SIGTERM, signal.default_int_handler)
    parser = argparse.ArgumentParser(description=__doc__, allow_abbrev=False)
    parser.add_argument("out", type=Path)
    parser.add_argument("--check", choices=("reference", "layout", "accessibility", "inbox", "no-mail"), required=True)
    args = parser.parse_args()
    try:
        run(args.out, args.check)
    except (RuntimeError, magic.privacy.Failure, qa.rotation.Failure, qa.intents.Failure,
            qa.local.VerificationError) as error:
        sys.exit(f"FAIL M033 — {stage} — {error}")
    except (Exception, KeyboardInterrupt) as error:
        sys.exit(f"FAIL M033 — {stage} — {type(error).__name__}")
