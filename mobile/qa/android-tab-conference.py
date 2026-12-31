#!/usr/bin/env python3
"""M050 · navigare pe conferința fără invitație la 320 dp și text 130%."""
from importlib.util import module_from_spec, spec_from_file_location
from pathlib import Path
import signal
import sys
import traceback

from PIL import Image, ImageFont

sys.dont_write_bytecode = True
spec = spec_from_file_location("conference_menu", Path(__file__).with_name("android-more-menu.py"))
menu = module_from_spec(spec)
spec.loader.exec_module(menu)
events, runner, c, w, ui = menu.events, menu.runner, menu.c, menu.w, menu.ui
record, require = menu.record, menu.require
CONFERENCE = events.EVENTS[2]
COMPACT = ("640x1136", "320", "1.3", "no", False)
HOME, PLAN, PEOPLE, BUDGET, MORE = menu.HOME, "Plan", "Participanți", "Buget", menu.MORE
# This import has its own menu namespace. Use its native navigation checks with
# the conference vocabulary, without changing the wedding test on disk.
menu.TABS = (HOME, PLAN, PEOPLE, BUDGET, MORE)
FRAMES = ("M049", "M050", "M058", "M085", "M094", "M049-return")


def luminance(rgb):
    channels = [v / 255 for v in rgb]
    return sum(weight * (n / 12.92 if n <= .04045 else ((n + .055) / 1.055) ** 2.4)
               for weight, n in zip((.2126, .7152, .0722), channels))


def check_ink(image, name, box, selected):
    """Check actual pixels as well as native labels, which can survive truncation."""
    tile = image.crop(box)
    width, height = tile.size
    ink = tile.convert("L").point(lambda v: 255 if v < 160 else 0)
    # Find the empty horizontal strip between the icon and the single text line.
    gaps = [y for y in range(height // 2, 3 * height // 4)
            if not ink.crop((0, y, width, y + 1)).getbbox()]
    require(gaps, "Simbolul și textul nu sunt separate.")
    split = min(gaps, key=lambda y: abs(y - height * .60))
    icon = ink.crop((0, 0, width, split)).getbbox()
    text = ink.crop((0, split, width, height)).getbbox()
    require(icon and text, "Simbol sau text lipsă.")
    x, y, r, b = text
    y += split
    b += split
    require(0 < icon[0] < icon[2] < width and 0 < icon[1] < icon[3] < y
            and 0 < x < r < width and b < height, "Desen tăiat de marginea filei.")
    # At this profile 11 sp is approximately 29 px. Account for Android shaping
    # and hinting while rejecting a wrapped line or a clipped long label.
    font = ImageFont.truetype(str(Path(__file__).parents[1] / "shared/res/font/inter.ttf"), 29)
    font.set_variation_by_axes([14, 740 if selected else 550])
    expected = font.getlength(name)
    require(.86 * expected <= r - x <= 1.12 * expected and 17 <= b - y <= 34,
            "Eticheta este prea mică, tăiată sau împărțită pe două rânduri.")
    colors = tile.crop((0, split, width, height)).getcolors(width * height)
    background = max(colors)[1]
    foreground = (72, 17, 56) if selected else (40, 19, 36)
    solid = sum(count for count, rgb in colors if max(abs(a - b) for a, b in zip(rgb, foreground)) <= 4)
    ratio = (luminance(background) + .05) / (luminance(foreground) + .05)
    require(solid >= 12 and ratio >= 4.5, "Contrast sau culoare de selecție incorectă.")
    return dict(icon=icon, label=(x, y, r, b), ink_pixels=solid, contrast=round(ratio, 2))


def page(active):
    if active == HOME:
        nodes = w.wait_page(c.TITLE, "Conferință · Proprietar · " + CONFERENCE.display_date, "PLANUL TĂU")
    elif active == PLAN:
        nodes = w.wait_page(PLAN, c.TITLE, "Etape", "Sarcini", "Calendar",
                            "Nu ai încă etape. Poți începe cu sarcini și repere individuale.")
    elif active == PEOPLE:
        nodes = w.wait_page(c.TITLE, PEOPLE, "Persoane", "Grupuri")
    elif active == BUDGET:
        nodes = c.screen("Acest eveniment nu are încă un buget.")
        require(any(node.get("text") == c.TITLE for node in nodes), "Alt eveniment în buget.")
    else:
        nodes = w.more()
    texts = {node.get("text") for node in nodes}
    require(not texts.intersection({"Invitați", "Invitația ta", "Publică invitația",
                                    "Publică invitația digitală", "Continuă editarea",
                                    *(event.title for event in events.EVENTS if event != CONFERENCE)}),
            "Date din alt eveniment sau solicitare de invitație la conferință.")
    return nodes


def visit():
    initial = None
    issues = []
    order = (*menu.TABS, HOME)
    for index, (active, frame) in enumerate(zip(order, FRAMES, strict=True)):
        c.step(frame + " · " + active + " · conferință 130%")
        nodes = page(active)
        require(ui.display() == COMPACT and not menu._access.bound(), "Profil compact modificat.")
        filename = frame + "-640x1136.png"
        menu.capture(nodes, filename, COMPACT)
        viewport, tabs = menu.navigation(nodes, active, COMPACT)
        if active == PEOPLE:
            row = []
            for name in ("Persoane", "Grupuri", "Confirmări", "Adaugă primul participant"):
                node, = [n for n in nodes if n.get("text") == name and n.get("clickable") == "true"]
                row.append(menu.measure(node, viewport, COMPACT))
            record("people-actions", segments=row[:3], primary=row[3], margin=viewport[3] - row[3][3])
            require(len({(y, b) for x, y, r, b in row[:3]}) == 1
                    and row[0][2] <= row[1][0] and row[1][2] <= row[2][0]
                    and row[2][3] < row[3][1] and row[3][3] < viewport[3],
                    "Selector pe mai multe rânduri sau buton acoperit de meniu.")
        boxes = {name: menu.bounds(node) for name, node in tabs.items()}
        if initial is None:
            initial = viewport, boxes
        require((viewport, boxes) == initial, "Pozițiile filelor s-au schimbat.")
        with Image.open(c.target / filename) as source:
            image = source.convert("RGB")
        for name, box in boxes.items():
            try:
                details = check_ink(image, name, box, name == active)
            except c.rotation.Failure as exc:
                # The touch targets are safe. Finish the route to collect all
                # six screenshots before failing on any visual regression.
                issues.append((frame, name))
                record("tab-issue", frame=frame, tab=name, problem=str(exc))
            else:
                record("tab-ink", frame=frame, tab=name, selected=name == active, **details)
        if index + 1 < len(order):
            # navigation() verified the entire target inside the current screen
            # and above the gesture area. Do not use the 500 px rotation helper.
            menu.tap(tabs[order[index + 1]])
    return issues


def exercise(owner):
    require(ui.display() == menu.BASE and not menu._access.bound(), "Profil inițial diferit.")
    c.step("M050 · alegerea conferinței dintre cele trei evenimente sintetice")
    c.TITLE = CONFERENCE.title
    ids = events.prepare(owner)
    c.sign_in(expected=events.LIST)
    _, cards = events.listing()
    menu.tap(cards[events.EVENTS.index(CONFERENCE)])
    w.home()
    try:
        ui.configure(COMPACT)
        issues = visit()
    finally:
        ui.configure(menu.BASE)
        record("restored", config=ui.display())
    w.home()
    c.back()
    events.listing()
    events.readback(owner, ids)
    c.click("Deconectare")
    runner.login.welcome()
    runner.login.qa.no_saved_session()
    record("route", tabs=len(menu.TABS), returned=True, invitation=False, logout=True, issues=issues)
    require(not issues, "Diferențe vizuale în navigarea conferinței.")


if __name__ == "__main__":
    if len(sys.argv) != 2:
        sys.exit("Utilizare — android-tab-conference.py OUT")
    c.target = Path(sys.argv[1])
    c.target.mkdir(parents=True, exist_ok=False)
    signal.signal(signal.SIGTERM, lambda *_: sys.exit(143))
    try:
        runner.run(exercise, 1055)
        print("PASS M050 · conferință fără invitație, cinci file, text 130%, revenire și deconectare.")
    except (Exception, SystemExit) as exc:
        lines = [(Path(f.filename).name, f.lineno) for f in traceback.extract_tb(exc.__traceback__)]
        record("failure", error=type(exc).__name__, lines=lines)
        print("FAIL M050", c.stage, type(exc).__name__, lines, flush=True)
        sys.exit(1)
