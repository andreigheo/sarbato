#!/usr/bin/env python3
"""M055 · rezultate în conferință pe telefon compact la 200% și înalt cu decupaj."""
from importlib.util import module_from_spec, spec_from_file_location
import json
from pathlib import Path
import signal
import sys
import traceback

sys.dont_write_bytecode = True
spec = spec_from_file_location("search_multi", Path(__file__).with_name("android-search-multi.py"))
s = module_from_spec(spec)
spec.loader.exec_module(s)
c, w, ui, runner, require = s.c, s.w, s.ui, s.runner, s.require
BASE = ("500x1055", "200", "1.0", "no", False)
COMPACT = ("640x1136", "320", "2.0", "yes", False)
TALL = ui.PROFILES["tall"]
DETAILS = {s.TASK: "De făcut", s.EVENT: "Întâlnire", s.GUEST: "Participant"}
ALLOWED = {"", "Înapoi", "Căutare", s.FIELD, s.CLEAR, "×", s.TERM,
           *s.GROUPS, *DETAILS, *DETAILS.values()}


def inside(node, viewport):
    # A rectangle touching the scrolling edge may already be clipped by Android.
    return c.login.roles.inside(node.attrib, viewport)


def target(node, viewport):
    require(inside(node, viewport) and ui.reachable(node.attrib, viewport)
            and node.get("focusable") == "true", "Comandă incompletă, fără focus sau sub 48 dp.")
    return ui.bounds(node.attrib)


def header(nodes, viewport):
    field, = c.rotation.fields(nodes)
    clear, = [n for n in nodes if n.get("content-desc") == s.CLEAR]
    back, = [n for n in nodes if n.get("content-desc") == "Înapoi"]
    title, = [n for n in nodes if n.get("text") == "Căutare"]
    require(inside(title, viewport) and field.get("text") == s.TERM, "Titlu sau termen pierdut.")
    heading = ui.bounds(title.attrib)
    arrow, query, reset = (target(n, viewport) for n in (back, field, clear))
    require(arrow[2] <= heading[0] and max(arrow[3], heading[3]) <= min(query[1], reset[1])
            and query[2] <= reset[0] and abs(query[1] + query[3] - reset[1] - reset[3]) <= 2,
            "Antet suprapus sau buton de golire nealiniat.")
    c.note("header", title=heading, back=arrow, field=query, clear=reset, viewport=viewport)
    return max(query[3], reset[3])


def measure(nodes, viewport, order, edge):
    visible = {}
    texts = [n.get("text", "") for n in nodes]
    for group in order:
        name = s.GROUPS[group]
        detail = DETAILS[name]
        require(all(texts.count(label) <= 1 for label in (group, name, detail)),
                "Grup sau rezultat duplicat.")
        if group not in texts or name not in texts:
            continue
        heading = nodes[texts.index(group)]
        row, = [n for n in nodes if n.get("clickable") == "true"
                and any(child.get("text") == name for child in n.iter("node"))]
        if not inside(heading, viewport) or not inside(row, viewport):
            continue
        label = ui.bounds(heading.attrib)
        box = target(row, viewport)
        children = [n for n in row.iter("node") if n.get("text")]
        require([n.get("text") for n in children] == [name, detail]
                and all(inside(n, viewport) for n in children), "Titlu sau subtitlu incomplet.")
        a, b = [ui.bounds(n.attrib) for n in children]
        require(edge <= label[1] < label[3] <= box[1] <= a[1] < a[3] <= b[1] < b[3] <= box[3]
                and all(box[0] <= rect[0] < rect[2] <= box[2] for rect in (a, b)),
                "Grupări suprapuse, inversate sau text în afara rezultatului.")
        visible[group] = dict(heading=label, row=box, title=a, subtitle=b)
        edge = box[3]
    return visible


def inspect(name, profile, order, previous):
    c.step("M055 · " + name + " · căutarea refăcută și cele trei grupe")
    ui.configure(profile)
    width, height = map(int, profile[0].split("x"))
    nodes = w.wait_page("Căutare", order[0], s.GROUPS[order[0]])
    activity = c.rotation.activity()
    require(activity[0] == previous[0] and activity[1] != previous[1], "Profil nerecreat în același proces.")
    reached = {}
    for step in range(7):
        require(nodes and all(n.get(k, "").strip() in ALLOWED for n in nodes
                              for k in ("text", "content-desc", "hint", "state-description")),
                "Conținut neprevăzut. Captură refuzată.")
        scroll, = [n.attrib for n in nodes if n.get("class") == "android.widget.ScrollView"]
        viewport = left, top, right, bottom = ui.bounds(scroll)
        require(0 <= left < right <= width and 0 <= top < bottom <= height - 48
                and (not profile[4] or top > 0), "Conținut sub decupaj sau bara de gesturi.")
        edge = top if step else header(nodes, viewport)
        rows = measure(nodes, viewport, order, edge)
        frame = f"M055-{name}-{step:02d}.png"
        ui.capture(c.target / frame, width, height)
        c.note("geometry", image=frame, profile=profile, viewport=viewport, rows=rows)
        reached.update(rows)
        if len(reached) == len(order):
            require(tuple(reached) == order and order[-1] in rows, "Ordine sau ultim rezultat incorect.")
            require(ui.display() == profile and c.rotation.activity() == activity, "Profil schimbat.")
            c.note("results", profile=name, groups=list(reached), scrolls=step)
            return activity
        require(scroll.get("scrollable") == "true", "Rezultate inaccesibile fără derulare.")
        c.login.roles.swipe(scroll)
        nodes = c.rotation.snapshot()
    raise AssertionError("Nu s-au putut vedea integral toate cele trei grupe.")


def exercise(owner):
    require(ui.display() == BASE and ui.SERIAL == c.local.SERIAL == "emulator-5580"
            and ui.PKG == c.local.PKG == "ro.sarbato.mobile.localqa"
            and TALL == ("720x1560", "320", "1.0", "no", True), "Profil inițial diferit.")
    c.step("M055 · pregătirea conferinței și verificarea celor trei surse")
    c.sign_in()
    base, expected, routes, _ = s.fixture(owner)
    initial = s.audit(owner, base, expected, routes)
    w.restore()
    w.enter_more()
    c.click(s.FIELD)
    w.wait_page("Căutare", "Caută")
    c.fill(s.FIELD, s.TERM)
    c.click("Caută")
    nodes, _ = s.results()
    order = tuple(n.get("text") for n in nodes if n.get("text") in s.GROUPS)
    previous = c.rotation.activity()
    try:
        for name, profile in (("compact", COMPACT), ("tall", TALL)):
            previous = inspect(name, profile, order, previous)
            require(s.audit(owner, base, expected, routes) == initial, "Căutarea a schimbat datele.")
    finally:
        ui.configure(BASE)
    nodes, _ = s.results()
    require(ui.display() == BASE and c.rotation.activity()[0] == previous[0], "Profil sau proces nerestaurat.")
    s.clear(nodes)
    c.back()
    w.more()
    require(s.audit(owner, base, expected, routes) == initial, "Date modificate după golirea căutării.")
    c.click("Schimbă evenimentul")
    w.wait_page("Evenimentele mele", c.TITLE)
    c.click("Deconectare")
    runner.login.welcome()
    runner.login.qa.no_saved_session()
    c.note("verified", profiles=2, results=3, restored=True, unchanged=True, cleared=True, logout=True)


if __name__ == "__main__":
    if len(sys.argv) != 2:
        sys.exit("android-search-profiles.py OUTPUT")
    c.target = Path(sys.argv[1])
    c.target.mkdir(parents=True, exist_ok=False)
    signal.signal(signal.SIGTERM, lambda *_: sys.exit(143))
    try:
        runner.run(exercise, s.HEIGHT)
        print("PASS M055 · trei rezultate lizibile pe compact la 200% și înalt cu decupaj.")
    except (Exception, SystemExit, KeyboardInterrupt) as exc:
        frames = [(Path(f.filename).name, f.lineno) for f in traceback.extract_tb(exc.__traceback__)]
        c.note("failure", error=type(exc).__name__, frames=frames)
        print("FAIL M055", c.stage, type(exc).__name__, frames, flush=True)
        sys.exit(1)
    finally:
        (c.target / "audit.json").write_text(json.dumps(c.diagnostics, ensure_ascii=False, indent=2))
