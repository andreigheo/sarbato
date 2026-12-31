#!/usr/bin/env python3
"""M030 localQa — un singur POST real la NestJS privat, fără cont sau livrare."""
import argparse
from importlib.util import module_from_spec, spec_from_file_location
from io import BytesIO
import json
import os
from pathlib import Path
import re
import signal
import socket
import subprocess
import sys
from time import monotonic, sleep
from urllib.parse import urlencode

sys.dont_write_bytecode = True
from android_profiles import profile, talkback

spec = spec_from_file_location("pending", Path(__file__).with_name("android-magic-pending.py"))
pending = module_from_spec(spec)
spec.loader.exec_module(pending)
magic, storage = pending.magic, pending.storage
limit = magic.entry.errors.load("magic-limit")
ui, ime, roles, qa, require = magic.ui, magic.ime, magic.roles, magic.qa, magic.require
CONCEPT, FALLBACK = "ana@example.com", "ana@exemple.test"
BACK, OPEN, PASTE = "Înapoi", "Deschide emailul", "Lipește linkul"
RESEND, CHANGE = "Retrimite linkul", "Schimbă adresa"
TITLE, INFO = "Verifică emailul", "Mesaj de confirmare"
CONTROLS = {BACK: "ImageButton", OPEN: "Button", PASTE: "Button", RESEND: "Button", CHANGE: "Button"}
ORDER = tuple(CONTROLS)
EXPECTED = {*ORDER, TITLE, INFO}
stage = "precondiții"


def account_exists(address):
    # Aceeași configurație de dezvoltare ca android-login-membership.cjs.
    # Fără URL sau date de cont în argv, stdout, stderr sau fișiere temporare.
    require(address in (CONCEPT, FALLBACK), "Destinatar nepermis.")
    source = r"""
    const config = require('dotenv').parse(require('node:fs').readFileSync('../../.env'))
    const url = new URL(config.DATABASE_URL)
    if ((config.NODE_ENV ?? 'development') !== 'development' ||
        (config.DATABASE_PURPOSE ?? 'persistent-runtime') !== 'persistent-runtime' ||
        url.protocol !== 'postgresql:' || url.hostname !== '127.0.0.1' || url.hash ||
        !['', '?schema=public'].includes(url.search)) process.exit(2)
    const db = new (require('pg').Client)({
        host: '127.0.0.1', port: Number(url.port || 5432), database: decodeURIComponent(url.pathname.slice(1)),
        user: decodeURIComponent(url.username), password: decodeURIComponent(url.password),
        connectionTimeoutMillis: 2500, statement_timeout: 2500
    })
    async function check() {
        await db.connect()
        await db.query('BEGIN READ ONLY')
        const {rows} = await db.query(
            "SELECT EXISTS(SELECT 1 FROM public.users WHERE email = $1) AS present, " +
            "row_security_active('public.users'::regclass) AS filtered", [recipient])
        await db.query('ROLLBACK')
        await db.end()
        if (rows[0].present === true) process.stdout.write('1')
        else if (rows[0].present === false && rows[0].filtered === false) process.stdout.write('0')
    }
    check().catch(() => process.exit(2))
    """
    try:
        program = "const recipient = " + json.dumps(address) + "\n" + source
        result = subprocess.run(["node", "--input-type=commonjs", "-"], input=program.encode(),
                                cwd=Path(__file__).resolve().parents[2] / "apps/api",
                                env={"PATH": os.environ["PATH"]}, timeout=7,
                                stdout=subprocess.PIPE, stderr=subprocess.DEVNULL)
    except (OSError, subprocess.TimeoutExpired):
        return None
    return {b"1": True, b"0": False}.get(result.stdout) if result.returncode == 0 else None


def empty_inbox(address):
    query = urlencode({"query": "to:" + address, "limit": 1})
    return limit.local.mail("search?" + query)["messages"] == []


def recipient():
    if account_exists(CONCEPT) is False and empty_inbox(CONCEPT):
        return CONCEPT
    require(account_exists(FALLBACK) is not True and empty_inbox(FALLBACK),
            "Adresa de rezervă este ocupată sau are livrări Mailpit. Proba s-a oprit.")
    return FALLBACK


def frame(address, size=magic.SIZE, *, tall=False):
    nodes = ui.snapshot()
    scroll = ui.find(nodes, "ScrollView")
    require(scroll and not qa.rotation.fields(nodes), "M030 nu a înlocuit formularul M029.")
    rect = left, top, right, bottom = ui.bounds(scroll)
    require(0 <= left < right <= size[0] and 0 <= top < bottom < size[1] and (not tall or top > 0),
            f"Zonă sigură incorectă — {rect}.")
    info = f"Dacă există un cont pentru {address}, vei primi un link valabil 15 minute."
    items, observed = {}, {}
    last, edge = -1, top
    for node in nodes:
        kind = node["class"].split(".")[-1]
        text = " ".join(node["text"].split())
        desc = node["content-desc"].strip()
        require(text in {"", TITLE, info, OPEN, PASTE, RESEND, CHANGE}
                and desc in {"", "Sarbato", *ORDER} and node["password"] == "false",
                "Captură refuzată — conținut M030 neașteptat.")
        if kind == "TextView":
            require(text in (TITLE, info) and not desc and node["clickable"] != "true", "Text M030 incorect.")
            label = INFO if text == info else TITLE
        elif kind in CONTROLS.values():
            label = text if kind == "Button" else desc
            require(CONTROLS.get(label) == kind and desc in ("", label) and all(node[k] == "true" for k in
                    ("enabled", "clickable", "focusable")), "Control M030 necunoscut sau inactiv.")
            index = ORDER.index(label)
            _, y, _, b = ui.bounds(node)
            require(last < index and edge <= y < b <= bottom, "Ordine sau poziție greșită a comenzilor M030.")
            last, edge = index, b
        else:
            require(not text and desc in ("", "Sarbato") and node["clickable"] != "true",
                    "Acțiune M030 suplimentară.")
            continue
        require(label not in observed, f"Element duplicat — {label}.")
        observed[label] = node["bounds"]
        if not roles.inside(node, rect):
            continue
        if label in CONTROLS:
            require(ime.reachable(nodes, node) if size == magic.SIZE else ui.reachable(node, rect),
                    f"Țintă sub 48 dp — {label} {node['bounds']}.")
        x, y, r, b = ui.bounds(node)
        for key, other in items.items():
            l2, t2, r2, b2 = ui.bounds(other)
            require(r <= l2 or r2 <= x or b <= t2 or b2 <= y, f"Suprapunere — {label} și {key}.")
        items[label] = node
    ime.ime(False)
    return scroll, items, observed


def page(address, instance=None):
    scroll, items, observed = frame(address)
    require(items.keys() == EXPECTED and ui.bounds(scroll)[3] == magic.entry.keyboard.FULL,
            f"M030 incomplet — lipsesc {sorted(EXPECTED - items.keys())}, limite {observed}.")
    active = magic.active_entry()
    require(instance is None or instance == active, "Instanța M029/M030 s-a schimbat.")
    return items


def reference(out, address, listener, original, started):
    process, task, instance = original
    items = page(address, instance)
    ui.capture(out / "android.png", *magic.SIZE)
    roles.key("HOME")
    dump = roles.shell("dumpsys", "activity", roles.ENTRY)
    require(b"mResumed=true" not in dump and b"Local Activity " + instance + b" State:" in dump,
            "HOME nu a trecut M030 în fundal.")
    require("Status: ok" in ime.shell("am", "start", "-W", *roles.LAUNCH), "Relansare eșuată.")
    sleep(.7)
    resumed = page(address, instance)
    require(storage.pid() == process and storage.task() == task and all(
            ui.bounds(items[k]) == ui.bounds(resumed[k]) for k in EXPECTED),
            "Proces, task sau geometrie schimbată la revenire.")
    ui.capture(out / "resumed.png", *magic.SIZE)
    qa.quiet(listener)
    require(monotonic() - started < 55, "Fereastra de retrimitere locală a expirat.")
    roles.click(resumed[RESEND])
    qa.quiet(listener)
    nodes = ui.snapshot()
    notice = [n for n in nodes if n["class"] == "android.widget.TextView"
              and re.fullmatch(r"Poți retrimite linkul peste (?:[1-9]|[1-5]\d|60) s\.", n["text"])]
    require(len(notice) == 1 and not qa.rotation.fields(nodes) and magic.active_entry() == instance,
            "Lipsește explicația locală a pauzei de retrimitere.")
    dismiss = [n for n in nodes if n["class"] == "android.widget.Button"
               and " ".join(n["text"].split()).casefold() == "Am înțeles".casefold()
               and n["enabled"] == n["clickable"] == "true"]
    require(len(dismiss) == 1, "Dialogul de retrimitere nu are un singur buton activ «Am înțeles».")
    roles.click(dismiss[0])
    qa.quiet(listener)
    require(magic.active_entry() == instance and ui.find(ui.snapshot(), "TextView", TITLE),
            "Dialogul de retrimitere nu s-a închis pe M030.")
    pending.actions.change_magic_address(listener, address, instance)
    print("PASS M030 — HOME, revenire, pauză locală fără alt POST, Schimbă adresa → M029.")


def layout(out, address):
    for name in ("compact", "tall", "landscape"):
        with profile(name):
            size, density, font, night, cutout = ui.PROFILES[name]
            if font != "2.0":
                magic.access.put("system", "font_scale", "2.0")
                sleep(2)
            require(ui.display() == (size, density, "2.0", night, cutout), f"Profil {name} incorect.")
            dimensions = tuple(map(int, size.split("x")))
            seen, previous, captured = set(), None, None
            for step in range(24):
                scroll, items, observed = frame(address, dimensions, tall=cutout)
                end = scroll["scrollable"] != "true" or (CHANGE in items and observed == previous)
                if items.keys() - seen or (end and observed != captured):
                    ui.capture(out / f"{name}-{'bottom' if end else step}.png", *dimensions)
                    captured = observed
                seen.update(items)
                if end:
                    require(EXPECTED <= seen and CHANGE in items,
                            f"{name} — lipsesc {sorted(EXPECTED - seen)}, limite {observed}.")
                    print(f"PASS M030 {name} 200% — ținte ≥48 dp, final {observed[CHANGE]}.", flush=True)
                    break
                previous = observed
                magic.login.draft.swipe(scroll)
            else:
                raise RuntimeError(f"{name} — nu s-a ajuns la final.")
        page(address)


def accessibility(out, address, instance):
    from PIL import Image

    items = page(address, instance)
    targets = {key: ui.bounds(items[key]) for key in ORDER}
    seen, pictures = [], []
    with talkback() as reader:
        for _ in range(len(ORDER) + 4):
            reader.tab()
            reader.check()
            require(magic.active_entry() == instance, "M030 a fost înlocuit în explorarea TalkBack.")
            png = reader.adb("exec-out", "screencap", "-p")
            reader.check()
            with Image.open(BytesIO(png)) as image:
                require(image.format == "PNG" and image.size == magic.SIZE, "Cadru TalkBack incorect.")

                def green(x, y):
                    r, g, b = image.getpixel((x, y))[:3]
                    return g > max(r, b) + 45

                active = [key for key, (l, t, r, b) in targets.items()
                          if all(any(green(x + d, (t + b) // 2) for d in range(5)) for x in (l, r - 5))]
            if not active and not seen:
                continue
            require(len(active) == 1, "Inel TalkBack absent sau ambiguu.")
            if seen:
                require(active[0] == ORDER[(ORDER.index(seen[-1]) + 1) % len(ORDER)],
                        f"Ordine Tab incorectă după {seen[-1]}.")
            seen.extend(active)
            pictures.append(png)
            print(f"M030 Tab {len(seen)} — {active[0]} {targets[active[0]]}", flush=True)
            if len(seen) == len(ORDER):
                break
    require(not magic.access.bound() and set(seen) == set(ORDER), "Traseu Tab incomplet sau TalkBack activ.")
    page(address, instance)
    for step, png in enumerate(pictures, 1):
        with (out / f"tab-{step:02d}.png").open("xb") as file:
            file.write(png)


def exercise(listener, address, out, check):
    global stage
    stage = "M018 → M029"
    send, process, task, instance = pending.prepare(listener, address)
    stage = "verificare destinatar și POST unic"
    exists = account_exists(address)
    require((exists is False or (address == FALLBACK and exists is None)) and empty_inbox(address),
            "Destinatarul nu mai este disponibil pentru QA.")
    require(limit.rotation.API[0] == "127.0.0.1" and limit.rotation.API[1] != 4000,
            "Instanța NestJS izolată nu este confirmată.")
    qa.quiet(listener)
    started = monotonic()
    qa.rotation.tap(send)
    limit.exchange(listener, 1, address)
    qa.quiet(listener)
    stage = "M030 după 202"
    pending.actions.magic_sent(address, instance)
    require(magic.active_entry() == instance and storage.pid() == process and storage.task() == task,
            "M030 nu a păstrat instanța M029.")
    require(empty_inbox(address), "Livrare Mailpit neașteptată după POST.")
    stage = check
    if check == "reference":
        reference(out, address, listener, (process, task, instance), started)
    elif check == "layout":
        page(address, instance)
        layout(out, address)
    else:
        accessibility(out, address, instance)
    qa.quiet(listener)
    qa.no_saved_session()


def run(out, check):
    global stage
    require(not os.getenv("ADB_TRACE") and ui.PKG == limit.local.PKG == "ro.sarbato.mobile.localqa"
            and ui.SERIAL == limit.local.SERIAL == "emulator-5580", "Țintă localQa incorectă.")
    magic.privacy.preflight()
    require(ui.display() == magic.login.draft.BASE and not magic.access.bound(), "Profil inițial incorect.")
    qa.no_saved_session()
    out.mkdir(parents=True, exist_ok=True)
    with limit.membership.private_api():
        stage = "alegerea adresei QA"
        address = recipient()
        print("M030 — adresă din planșă." if address == CONCEPT else "M030 — adresă sintetică de rezervă.",
              flush=True)
        with socket.create_server(("127.0.0.1", 0), backlog=4) as listener, \
                qa.rotation.reverse(listener.getsockname()[1]):
            listener.settimeout(12)
            try:
                exercise(listener, address, out, check)
            finally:
                limit.login.stop_localqa()
                require(empty_inbox(address), "Livrare Mailpit neașteptată la final.")
            qa.quiet(listener)
    magic.privacy.offline()
    qa.no_saved_session()
    require(ui.display() == magic.login.draft.BASE, "Profilul inițial nu a fost restaurat.")
    print(f"PASS M030 — {check}, un POST 202 la NestJS privat, zero livrări Mailpit, fără sesiune.")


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
        sys.exit(f"FAIL M030 — {stage} — {error}")
    except (Exception, KeyboardInterrupt) as error:
        sys.exit(f"FAIL M030 — {stage} — {type(error).__name__}")
