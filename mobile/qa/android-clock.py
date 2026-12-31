#!/usr/bin/env python3
"""M031 — expirarea locală de 8 s pe localQa vizual, fără cont sau livrare."""
import argparse
from importlib.util import module_from_spec, spec_from_file_location
from io import BytesIO
import os
from pathlib import Path
import re
import select
import signal
import socket
import sys
from time import monotonic, sleep

sys.dont_write_bytecode = True
from android_profiles import profile, talkback

spec = spec_from_file_location("sent", Path(__file__).with_name("android-magic-sent.py"))
sent = module_from_spec(spec)
spec.loader.exec_module(sent)
magic, storage, limit = sent.magic, sent.storage, sent.limit
ui, roles, ime, qa, require = sent.ui, sent.roles, sent.ime, sent.qa, sent.require
ADDRESS, BACK = sent.CONCEPT, sent.BACK
TITLE, INFO = "Linkul a expirat", f"Cere un link nou pentru {ADDRESS}."
NEW, PASSWORD = "Trimite un link nou", "Conectează-te cu parola"
ORDER = (BACK, NEW, PASSWORD)
LABELS = (BACK, TITLE, INFO, NEW, PASSWORD)
KINDS = ("ImageButton", "TextView", "TextView", "Button", "Button")
stage = "precondiții"


def available():
    require(sent.account_exists(ADDRESS) is False and sent.empty_inbox(ADDRESS),
            "Adresa din planșă nu este confirmată liberă în DB și Mailpit. Trimitere oprită.")


def frame(size=magic.SIZE, tall=False):
    nodes = ui.snapshot()
    scroll = ui.find(nodes, "ScrollView")
    require(scroll and not qa.rotation.fields(nodes), "Lipsește ScrollView sau a reapărut editorul.")
    rect = left, top, right, bottom = ui.bounds(scroll)
    require(0 <= left < right <= size[0] and 0 <= top < bottom < size[1] and (not tall or top > 0),
            f"Zonă sigură incorectă — {rect}.")
    visible, observed, last, edge = {}, {}, -1, top
    for node in nodes:
        kind = node["class"].split(".")[-1]
        text, desc = " ".join(node["text"].split()), node["content-desc"].strip()
        require(text in ("", *LABELS[1:]) and desc in ("", "Sarbato", *ORDER)
                and node["password"] == "false", "Captură refuzată — conținut M031 neașteptat.")
        if kind not in KINDS:
            require(not text and node["clickable"] != "true", "Control suplimentar în M031.")
            continue
        label = desc if kind == "ImageButton" else text
        require(label in LABELS, "Etichetă M031 incorectă.")
        index = LABELS.index(label)
        x, y, r, b = ui.bounds(node)
        require(last < index and kind == KINDS[index] and left <= x < r <= right
                and edge <= y < b <= bottom, "Clasă, ordine sau suprapunere incorectă în M031.")
        last, edge = index, b
        observed[index] = node["bounds"]
        if not roles.inside(node, rect):
            continue
        if label in ORDER:
            target = ime.reachable(nodes, node) if size == magic.SIZE else ui.reachable(node, rect)
            require(target and node["enabled"] == node["focusable"] == "true",
                    f"Control inactiv, fără focus sau sub 48 dp — {label} {node['bounds']}.")
        visible[label] = node
    ime.ime(False)
    if size == magic.SIZE:
        require(tuple(visible) == LABELS and bottom == magic.entry.keyboard.FULL,
                f"M031 incomplet la 500×1055 — {observed}.")
    return scroll, visible, observed


def page(instance):
    _, items, _ = frame()
    require(magic.active_entry() == instance, "Instanța EntryActivity s-a schimbat.")
    return items


def buttons(instance):
    # M018 și M029 au același nume de componentă. Citim doar blocul reluat.
    dump = roles.shell("dumpsys", "activity", roles.ENTRY)
    blocks = re.split(rb"(?m)^[ \t]*ACTIVITY[ \t]+", dump)[1:]
    active = [b for b in blocks if b"mResumed=true" in b]
    require(len(active) == 1 and b"Local Activity " + instance + b" State:" in active[0]
            and b"View Hierarchy:" in active[0], "Activitatea curentă s-a schimbat la expirare.")
    return re.findall(rb"(?m)^\s*android\.widget\.(ImageButton|Button)\{[\da-fA-F]+\s+V\S+\s+(\S+)",
                      active[0].split(b"View Hierarchy:", 1)[1])


def expire(listener, button, original, attempt):
    global stage
    process, task, instance = original
    stage = f"POST {attempt} și M030"
    available()
    require(limit.rotation.API[0] == "127.0.0.1" and limit.rotation.API[1] != 4000,
            "Instanța NestJS izolată nu este confirmată.")
    qa.quiet(listener)
    qa.rotation.tap(button)
    limit.exchange(listener, attempt, ADDRESS)
    accepted = monotonic()
    sent.pending.actions.magic_sent(ADDRESS, instance)
    require(sent.empty_inbox(ADDRESS), "Livrare Mailpit neașteptată după răspunsul 202.")
    stage = f"expirarea {attempt} pe buildul vizual de 8 s"
    # UI Automator poate dura câteva secunde. Măsurăm trecerea separat,
    # după structura nativă, apoi verificăm integral textul și acțiunile.
    wait = max(0, accepted + 7.2 - monotonic())
    require(not select.select([listener], [], [], wait)[0], "Cerere automată înainte de expirare.")
    sent_kinds = [b"ImageButton"] + [b"Button"] * 4
    require([kind for kind, _ in buttons(instance)] == sent_kinds,
            "M030 nu a rămas vizibil până aproape de 8 s.")
    while monotonic() - accepted < 12:
        sleep(.2)
        kinds = [kind for kind, _ in buttons(instance)]
        if kinds == [b"ImageButton", b"Button", b"Button"]:
            break
    else:
        raise RuntimeError("M031 nu a apărut automat. Este necesar localQa cu expirare la 8 s.")
    elapsed = monotonic() - accepted
    require(7.7 <= elapsed <= 12, f"Expirare în afara ferestrei — {elapsed:.2f} s.")
    items = page(instance)
    require(storage.pid() == process and storage.task() == task, "Proces sau task schimbat la expirare.")
    qa.quiet(listener)
    print(f"PASS M031 — POST {attempt} HTTP 202, M030 → M031 în {elapsed:.2f} s, aceeași instanță.",
          flush=True)
    return items


def reference(out, listener, original, items):
    global stage
    process, task, instance = original
    stage = "HOME și revenire"
    ui.capture(out / "android.png", *magic.SIZE)
    roles.key("HOME")
    dump = roles.shell("dumpsys", "activity", roles.ENTRY)
    require(b"mResumed=true" not in dump and b"Local Activity " + instance + b" State:" in dump,
            "HOME nu a trecut M031 în fundal.")
    require("Status: ok" in ime.shell("am", "start", "-W", *roles.LAUNCH), "Relansare eșuată.")
    sleep(.7)
    resumed = page(instance)
    require(storage.pid() == process and storage.task() == task and
            all(ui.bounds(items[k]) == ui.bounds(resumed[k]) for k in LABELS),
            "Proces, task sau geometrie schimbată la revenire.")
    ui.capture(out / "resumed.png", *magic.SIZE)
    expired = expire(listener, resumed[NEW], original, 2)
    stage = "Conectează-te cu parola → M018"
    roles.click(expired[PASSWORD])
    nodes = magic.entry.errors.inspect(ADDRESS, 0)
    magic.login.control(nodes, "Button", magic.login.MAGIC)
    require(magic.active_entry() != instance and storage.pid() == process and storage.task() == task,
            "Revenire incorectă la conectarea cu parola.")


def layout(out, original):
    global stage
    process, task, _ = original
    for stage in ("compact", "tall", "landscape"):
        with profile(stage):
            size, density, font, night, cutout = ui.PROFILES[stage]
            if font != "2.0":
                magic.access.put("system", "font_scale", "2.0")
                sleep(2)
            require(ui.display() == (size, density, "2.0", night, cutout), "Profil incorect.")
            dimensions = tuple(map(int, size.split("x")))
            seen, previous = set(), None
            for step in range(24):
                scroll, items, observed = frame(dimensions, cutout)
                end = scroll["scrollable"] != "true" or (PASSWORD in items and observed == previous)
                if not step or end or items.keys() - seen:
                    suffix = "bottom" if end else str(step)
                    ui.capture(out / f"{stage}-{suffix}.png", *dimensions)
                seen.update(items)
                if end:
                    require(seen == set(LABELS) and PASSWORD in items,
                            f"Text sau acțiune inaccesibilă la 200% — {observed}.")
                    print(f"PASS M031 {stage} 200% — ținte ≥48 dp, final {observed[4]}.", flush=True)
                    break
                previous = observed
                magic.login.draft.swipe(scroll)
            else:
                raise RuntimeError("Derulare fără final stabil.")
        require(storage.pid() == process and storage.task() == task, "Proces sau task schimbat după profil.")
        instance = magic.active_entry()
        restored = page(instance)
    return instance, restored[BACK]


def accessibility(out, items, instance):
    from PIL import Image

    targets = {label: ui.bounds(items[label]) for label in ORDER}
    pictures = []
    with talkback() as reader:
        for _ in range(7):
            reader.tab()
            rows = buttons(instance)
            require([kind for kind, _ in rows] == [b"ImageButton", b"Button", b"Button"],
                    "Structură nativă M031 incorectă.")
            focus = [key for key, (_, flags) in zip(ORDER, rows) if flags[1:2] == b"F"]
            if not pictures and focus != [BACK]:
                continue
            label = ORDER[len(pictures)]
            require(focus == [label], f"Focus Tab incorect — se aștepta {label}.")
            reader.check()
            png = reader.adb("exec-out", "screencap", "-p")
            reader.check()
            require(magic.active_entry() == instance, "Activitatea s-a schimbat la captură.")
            with Image.open(BytesIO(png)) as image:
                require(image.format == "PNG" and image.size == magic.SIZE, "Cadru TalkBack incorect.")

                def green(x, y):
                    r, g, b = image.getpixel((x, y))[:3]
                    return g > max(r, b) + 45

                rings = [key for key, (l, t, r, b) in targets.items()
                         if all(any(green(x + d, (t + b) // 2) for d in range(5)) for x in (l, r - 5))]
                require(rings == focus, "Inel TalkBack absent sau diferit de focusul nativ.")
            pictures.append(png)
            if len(pictures) == len(ORDER):
                break
    require(len(pictures) == len(ORDER) and not magic.access.bound(), "Traseu Tab incomplet.")
    page(instance)
    for step, (label, png) in enumerate(zip(ORDER, pictures), 1):
        with (out / f"tab-{step:02d}.png").open("xb") as file:
            file.write(png)
        print(f"PASS M031 Tab {step} — {label} {targets[label]}.", flush=True)


def exercise(listener, out, check):
    global stage
    stage = "M018 → M029"
    send, *original = sent.pending.prepare(listener, ADDRESS)
    items = expire(listener, send, original, 1)
    stage = check
    if check == "reference":
        reference(out, listener, original, items)
    else:
        if check == "layout":
            instance, arrow = layout(out, original)
            stage = "săgeată Înapoi → M029"
            roles.click(arrow)
        else:
            instance = original[2]
            accessibility(out, items, instance)
            stage = "Înapoi din sistem → M029"
            roles.key("BACK")
        sent.pending.actions.magic_form(ADDRESS)
        require(magic.active_entry() == instance, "Înapoi a înlocuit instanța M029.")
    qa.quiet(listener)
    qa.no_saved_session()


def run(out, check):
    require(not os.getenv("ADB_TRACE") and ui.PKG == limit.local.PKG == "ro.sarbato.mobile.localqa"
            and ui.SERIAL == limit.local.SERIAL == "emulator-5580" and ADDRESS == "ana@example.com",
            "Țintă localQa sau adresă incorectă.")
    magic.privacy.preflight()
    require(ui.display() == magic.login.draft.BASE and not magic.access.bound(), "Profil inițial incorect.")
    qa.no_saved_session()
    out.mkdir(parents=True, exist_ok=True)
    with limit.membership.private_api():
        available()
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
    print(f"PASS M031 — {check}, NestJS privat, zero livrări Mailpit, fără sesiune.")


if __name__ == "__main__":
    signal.signal(signal.SIGTERM, signal.default_int_handler)
    parser = argparse.ArgumentParser(description=__doc__, allow_abbrev=False)
    parser.add_argument("out", type=Path)
    parser.add_argument("--check", choices=("reference", "layout", "accessibility"), required=True)
    args = parser.parse_args()
    try:
        run(args.out, args.check)
    except (RuntimeError, magic.privacy.Failure, qa.rotation.Failure, qa.intents.Failure,
            qa.local.VerificationError) as error:
        sys.exit(f"FAIL M031 — {stage} — {error}")
    except (Exception, KeyboardInterrupt) as error:
        sys.exit(f"FAIL M031 — {stage} — {type(error).__name__}")
