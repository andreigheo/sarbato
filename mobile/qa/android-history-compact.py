#!/usr/bin/env python3
"""M096 · android-history-compact.py OUTPUT · 640 × 1136, text 200%, fără capturi."""
from importlib.util import module_from_spec, spec_from_file_location
import json
from pathlib import Path
import re
import signal
import sys
import traceback
from types import SimpleNamespace

sys.dont_write_bytecode = True
from android_profiles import _access, _layout as ui

spec = spec_from_file_location("history", Path(__file__).with_name("android-history-access.py"))
h = module_from_spec(spec)
spec.loader.exec_module(h)
c, w, qa, require = h.c, h.w, h.qa, h.require
local, login, rotation = h.local, h.login, h.rotation
BASE = ("500x1055", "200", "1.0", "no", False)
COMPACT = ("640x1136", "320", "2.0", "yes", False)
TITLE, CHECK = "Activitate", "Se verifică…"
inside = c.login.roles.inside


def viewport(nodes):
    scroll, = [n for n in nodes if n.get("class") == "android.widget.ScrollView"]
    rect = left, top, right, bottom = ui.bounds(scroll.attrib)
    require(0 <= left < right <= 640 and 0 <= top < bottom <= 1088, "M096 — zonă vizibilă incorectă.")
    return scroll.attrib, rect


def target(node, rect):
    require(inside(node.attrib, rect) and ui.reachable(node.attrib, rect) and node.get("focusable") == "true",
            "M096 — comandă decupată, inactivă sau sub 48 dp.")
    return ui.bounds(node.attrib)


def tap(box):
    x, y, right, bottom = box
    ui.shell("input", "tap", str((x + right) // 2), str((y + bottom) // 2))


def reach(nodes, label):
    for _ in range(16):
        h.hidden(nodes, h.CURRENT, h.OPEN)
        scroll, rect = viewport(nodes)
        button = ui.find([n.attrib for n in nodes], "Button", label)
        if inside(button, rect):
            return target(qa.actions.button(nodes, label), rect)
        c.login.roles.swipe(scroll)
        nodes = rotation.snapshot()
    raise AssertionError("M096 — destinație inaccesibilă în meniul compact.")


def creation_rows(nodes):
    return [n for n in nodes if n.get("clickable") == "true"
            and any(child.get("text") == h.CREATED for child in n.iter("node"))]


def listing(listener, base, rows, *, scrolled=False):
    qa.actions.exchange(listener, "GET", base[1:] + h.ALL, 200)
    nodes = w.wait_page(TITLE, c.TITLE)
    initial_y = None
    for step in range(6):
        h.hidden(nodes, h.CURRENT, h.OPEN)
        scroll, rect = viewport(nodes)
        links = creation_rows(nodes)
        # The two creation rows share a label. Keep the older and newer ones
        # together so scrolling cannot silently exchange their task ids.
        require(len(links) <= len(rows), "M096 — altă sarcină în istoric.")
        if links and initial_y is None:
            initial_y = ui.bounds(links[0].attrib)[1]
        if (len(links) == len(rows) and all(inside(link.attrib, rect) for link in links)
                and (not scrolled or step)):
            break
        require(scroll.get("scrollable") == "true", "M096 — nu se poate derula istoricul.")
        x = str((rect[0] + rect[2]) // 2)
        start = rect[3] - 120
        distance = min(220, ui.bounds(links[0].attrib)[1] - rect[1] - 24) if links else 220
        require(distance >= 60, "M096 — cele două rânduri nu încap împreună.")
        ui.shell("input", "swipe", x, str(start), x, str(start - distance), "620")
        c.sleep(.45)
        nodes = rotation.snapshot()
    else:
        raise AssertionError("M096 — rânduri generice inaccesibile.")
    boxes = {}
    edge = rect[1]
    for row, link in zip(rows, links):
        box = left, top, right, bottom = target(link, rect)
        title, actor = [n for n in link.iter("node") if n.get("text")]
        a, b = ui.bounds(title.attrib), ui.bounds(actor.attrib)
        require(title.get("text") == h.CREATED and re.fullmatch(re.escape(row["actorName"]) + r" · \d\d:\d\d",
                                                               actor.get("text"))
                and edge <= top <= a[1] < a[3] <= b[1] < b[3] <= bottom
                and all(left <= v[0] < v[2] <= right for v in (a, b)), "M096 — etichetă, autor sau oră incorectă.")
        boxes[base + "/tasks/" + row["entityId"]] = box
        edge = bottom
    if scrolled:
        require(initial_y is not None and ui.bounds(links[0].attrib)[1] < initial_y,
                "M096 — poziția rândului nu s-a schimbat după derulare.")
    qa.actions.quiet(listener)
    c.note("history-list", scrolls=step, viewport=rect, rows=list(boxes.values()))
    return boxes


def pending(index):
    nodes = rotation.snapshot()
    h.hidden(nodes, h.CURRENT, h.OPEN, h.DENIED, "Detalii activitate")
    _, rect = viewport(nodes)
    progress, = [n for n in nodes if n.get("text") == CHECK]
    heading, = [n for n in nodes if n.get("text") == TITLE]
    controls = [n for n in nodes if n.get("clickable") == "true"]
    links = creation_rows(nodes)
    require(inside(progress.attrib, rect) and inside(heading.attrib, rect)
            and ui.bounds(heading.attrib)[3] <= ui.bounds(progress.attrib)[1]
            and {"Înapoi", "Filtrează activitatea"} <= {n.get("content-desc") for n in controls}
            and len(links) > index and inside(links[index].attrib, rect)
            and all(n.get("enabled") == "false" for n in controls),
            "M096 — verificare ascunsă, listă absentă sau acțiuni disponibile în așteptare.")
    return ui.bounds(progress.attrib), ui.bounds(links[index].attrib)


def inspect(listener, identity, visible, path, status):
    index = list(visible).index(path)
    tap(visible[path])
    # Accept only the first connection. Any further request during either
    # inspection fails the check without reaching the local service.
    client, peer = listener.accept()
    with client:
        # The indicator shifts the list and scrolls it to the top. Locate the
        # same disabled row again rather than tapping its old coordinates.
        progress, disabled = pending(index)
        tap(disabled)
        require(pending(index) == (progress, disabled) and rotation.activity() == identity,
                "M096 — ecran schimbat la a doua apăsare.")
        qa.actions.quiet(listener)
        qa.actions.exchange(SimpleNamespace(accept=lambda: (client, peer)), "GET", path[1:], status)
    nodes = w.wait_page("Detalii activitate", h.CREATED)
    seen = set()
    for _ in range(6):
        scroll, rect = viewport(nodes)
        h.hidden(nodes, CHECK, *((h.DENIED,) if status == 200 else (h.CURRENT, h.OPEN)))
        for node in nodes:
            label = node.get("text")
            if label in (h.OPEN, h.SAME, h.CURRENT, h.DENIED) and inside(node.attrib, rect):
                if label in (h.OPEN, h.SAME):
                    target(node, rect)
                seen.add(label)
        if h.SAME in seen:
            break
        c.login.roles.swipe(scroll)
        nodes = rotation.snapshot()
    require(seen == ({h.SAME, h.CURRENT, h.OPEN} if status == 200 else {h.SAME, h.DENIED})
            and rotation.activity() == identity, "M096 — detaliu sau acțiuni diferite de accesul confirmat.")
    qa.actions.quiet(listener)
    c.note("history-detail", status=status, progress=progress, taps=2, reads=1, actionsDisabled=True,
           privateTitle=False, canOpen=status == 200)


def android(base, rows, public, private, update, withdraw):
    identity = rotation.activity()
    with h._relay(c, qa) as listener:
        try:
            c.step("M096 · rând derulat, două apăsări și refuzul fișei private")
            tap(reach(w.wait_page("Mai mult"), TITLE))
            visible = listing(listener, base, rows, scrolled=True)
            inspect(listener, identity, visible, private, 404)
            c.back()
            visible = listing(listener, base, rows)
            c.step("M096 · titlu public actualizat după afișarea listei")
            update()
            inspect(listener, identity, visible, public, 200)
            c.back()
            visible = listing(listener, base, rows)
            c.step("M096 · drept de citire retras cu lista deschisă")
            withdraw()
            inspect(listener, identity, visible, public, 403)
            c.back()
            listing(listener, base, rows)
            c.back()
            w.wait_page("Mai mult")
            qa.actions.quiet(listener)
        except (Exception, SystemExit, KeyboardInterrupt):
            login.stop_localqa()
            raise
    require(ui.display() == COMPACT, "M096 — profil compact schimbat.")
    ui.configure(BASE)
    w.wait_page(c.TITLE)
    c.click("Schimbă evenimentul")
    w.wait_page("Evenimentele mele", c.TITLE, "Co-organizator")
    c.click("Deconectare")
    login.welcome()
    login.qa.no_saved_session()


def exercise(*accounts):
    # Reuse the two accounts, service-side projection, permission changes and
    # ExitStack from history-access. Change profile before either task exists.
    original_tasks, original_android = h.tasks, h.android

    def compact_tasks(owner, base, cleanup):
        ui.configure(COMPACT)
        tap(reach(w.wait_page(c.TITLE), "Mai mult"))
        w.wait_page("Mai mult")
        return original_tasks(owner, base, cleanup)

    require(ui.display() == BASE and not _access.bound(), "M096 — profil inițial diferit.")
    try:
        h.tasks, h.android = compact_tasks, android
        h.exercise(*accounts)
    finally:
        h.tasks, h.android = original_tasks, original_android
        if ui.display() != BASE:
            ui.configure(BASE)
        require(ui.display() == BASE, "M096 — profil inițial nerestaurat.")
        c.note("profile-restored", profile=BASE)


if __name__ == "__main__":
    if len(sys.argv) != 2:
        sys.exit(__doc__)
    c.target = Path(sys.argv[1])
    c.target.mkdir(mode=0o700, parents=True, exist_ok=False)
    signal.signal(signal.SIGTERM, lambda *_: sys.exit(143))
    try:
        require(not qa.private_env() and qa.actions.rotation is rotation and h.fixture.HEIGHT == 1055
                and ui.SERIAL == local.SERIAL == "emulator-5580" and ui.PKG == local.PKG == "ro.sarbato.mobile.localqa",
                "M096 — profil local incorect.")
        info = local.mail("info")
        require(info and not any(info.get(k) for k in ("RelayEnabled", "SMTPRelayEnabled", "SMTPForwardEnabled",
                                                       "ForwardEnabled")), "M096 — Mailpit local neconfirmat.")
        h.fixture.exercise = exercise
        h.fixture.run()
        print("PASS M096 Android · text 200%, trei deschideri verificate, nicio cerere dublată.")
    except (Exception, SystemExit, KeyboardInterrupt) as exc:
        frames = [(Path(f.filename).name, f.lineno) for f in traceback.extract_tb(exc.__traceback__)]
        c.note("failure", error=type(exc).__name__, frames=frames)
        print("FAIL M096", c.stage, type(exc).__name__, frames, flush=True)
        sys.exit(1)
    finally:
        (c.target / "audit.json").write_text(json.dumps(c.diagnostics, ensure_ascii=False, indent=2), encoding="utf-8")
