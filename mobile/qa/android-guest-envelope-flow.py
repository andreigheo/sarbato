#!/usr/bin/env python3
"""M166–168. Private Bujor stationery, reduced motion and access to the actual schedule."""
from importlib.util import module_from_spec, spec_from_file_location
import json
from pathlib import Path
import re
import signal
import sys
import traceback

from PIL import Image, ImageChops

sys.dont_write_bytecode = True
spec = spec_from_file_location("envelope_reveal", Path(__file__).with_name("android-guest-reveal-flow.py"))
reveal = module_from_spec(spec)
spec.loader.exec_module(reveal)
g, c, w, require = reveal.g, reveal.c, reveal.w, reveal.require
g.HEIGHT = 1056
reveal.GROUP = "familia Pop"
HEADING = "Pentru " + reveal.GROUP
SEAL = "Atinge sigiliul"
REDUCED = "Plicul invitației · Mișcare redusă"
PARTIAL = "Plicul invitației · Deschidere parțială"
PROGRAM = "Vezi programul"


def envelope(description):
    deadline = c.monotonic() + 18
    while c.monotonic() < deadline:
        nodes = c.rotation.snapshot()
        frames = [n for n in nodes if n.get("content-desc") == description]
        if len(frames) == 1:
            frame = frames[0]
            x, y, right, bottom = map(int, re.findall(r"-?\d+", frame.get("bounds")))
            if y < 120 or not any(n.get("text") == HEADING for n in nodes):
                # The secondary action can require a short scroll on compact screens.
                c.local.shell("input", "swipe", "488", "425", "488", "845", "600")
                c.sleep(.45)
                continue
            require(frame.get("enabled") == "true" and frame.get("clickable") == "true"
                    and 0 <= x < right <= 500 and right-x >= 400 and bottom-y >= 400 and bottom < g.HEIGHT,
                    "Plicul nu este complet vizibil sau accesibil.")
            # A normal dump includes views excluded by NO_HIDE_DESCENDANTS.
            # Check TalkBack traversal separately from the visual hierarchy.
            if any(n.get("text") == c.TITLE for n in nodes):
                raw = c.local.adb("exec-out", "uiautomator dump --compressed /dev/stdout | cat")
                tree = re.search(rb"<hierarchy\b.*?</hierarchy>", raw, re.S)
                require(tree is not None, "Ierarhie de accesibilitate indisponibilă.")
                exposed = list(c.rotation.ElementTree.fromstring(tree[0]).iter("node"))
                require(any(n.get("content-desc") == description for n in exposed)
                        and not any(n.get("text") == c.TITLE for n in exposed),
                        "Coperta ascunsă este accesibilă sau plicul lipsește.")
            return x, y, right, bottom
        c.sleep(.3)
    raise c.rotation.Failure("Starea plicului nu este accesibilă.")


def cover():
    reveal.invitation()
    nodes = c.rotation.snapshot()
    require(not any(n.get("text") == SEAL or n.get("content-desc", "").startswith("Plicul invitației")
                    for n in nodes), "Plicul este încă deschis.")


def schedule(title):
    c.click(PROGRAM)
    w.wait_page("Ghidul zilei", c.TITLE, reveal.GROUP + " · 2 persoane")
    c.controls(title)
    reveal.capture("M168-program")
    c.back()
    cover()


def compare(bounds):
    with Image.open(c.target / "M166.png") as original, Image.open(c.target / "M167.png") as partial, \
            Image.open(c.target / "M166-closed.png") as restored:
        closed = original.convert("RGB").crop(bounds)
        def changed(screen):
            diff = ImageChops.difference(closed, screen.convert("RGB").crop(bounds))
            return sum(diff.convert("L").histogram()[20:]) / (diff.width * diff.height)
        opened = changed(partial)
        returned = changed(restored)
        require(opened > .04 and returned < .01, "Deschiderea sau reînchiderea nu corespunde vizual.")
        c.note("verified-envelope", changed=round(opened, 3), restored=round(returned, 3))


def exercise(owner, mode):
    require(mode == "matched", "Mod de deschidere incorect.")
    data = reveal.fixture(owner, mode)
    reveal.links.check_state(owner, *data)
    link = data[-1]
    public = g.public_read(link, "invitation")
    event, = public["events"]
    experience = public["invitation"]["experience"]
    require(experience["style"] == "envelope" and not experience.get("coverMediaId")
            and event["title"] and public["interaction"]["shouldPlayReveal"], "Invitația nu este la prima accesare.")
    g.step("prima vizită cu mișcare redusă · acces direct la program")
    g.share.private_share(link)
    cover()
    first, last = reveal.opened(owner, data)
    reveal.capture("M168-first")
    schedule(event["title"])
    require(reveal.opened(owner, data, first)[1] == last, "Ghidul a înregistrat o deschidere nouă.")

    g.step("M166 · plic închis și sigiliu accesibil")
    c.click(reveal.REPLAY)
    bounds = envelope(REDUCED)
    reveal.capture("M166")
    reveal.links.button(SEAL)
    c.click("Întredeschide")
    g.step("M167 · deschidere parțială și revenire")
    require(envelope(PARTIAL) == bounds, "Cadrul s-a deplasat la deschidere.")
    reveal.capture("M167")
    c.click("Închide plicul")
    require(envelope(REDUCED) == bounds, "Cadrul s-a deplasat la închidere.")
    reveal.capture("M166-closed")
    compare(bounds)
    require(reveal.opened(owner, data, first)[1] == last, "Redare marcată înainte de deschiderea completă.")

    g.step("M168 · atingerea sigiliului și recitirea copertei")
    x, y, right, bottom = bounds
    # EnvelopeScene centers the 460 × 620 design. The closed seal lies at (230, 372).
    scale = min((right-x)/460, (bottom-y)/620)
    c.local.tap((x+right)//2, round((y+bottom)/2 + 62*scale))
    cover()
    reveal.capture("M168")
    replay = reveal.opened(owner, data, first)[1]
    require(replay > last, "Atingerea sigiliului nu a înregistrat redarea.")
    c.click(reveal.REPLAY)
    envelope(REDUCED)
    c.click("Întredeschide")
    envelope(PARTIAL)
    c.click(reveal.SKIP)
    cover()
    skipped = reveal.opened(owner, data, first)[1]
    require(skipped > replay, "Saltul din plicul parțial nu a fost confirmat.")

    g.step("repornire la rece · acces privat, fără reluarea plicului")
    g.share.private_share(link)
    cover()
    reveal.links.button(PROGRAM)
    require(reveal.opened(owner, data, first)[1] > skipped, "Redeschidere neînregistrată.")
    reveal.links.check_state(owner, *data)
    reveal.login.qa.no_saved_session()
    c.note("verified", animated=False, reduced=True, seal=True, schedule=True, skipped=True)


if __name__ == "__main__":
    c.target = Path(sys.argv[1])
    c.target.mkdir(parents=True, exist_ok=False)
    signal.signal(signal.SIGTERM, lambda *_: sys.exit(143))
    try:
        reveal.run(modes=("matched",), check=exercise)
        print("PASS M166–168 plic static, sigiliu, salt, program și revenire fără distribuire sau RSVP.")
    except (Exception, SystemExit) as exc:
        frames = [f.lineno for f in traceback.extract_tb(exc.__traceback__)]
        c.note("failure", error=type(exc).__name__, lines=frames)
        print("FAIL M166–168", c.stage, type(exc).__name__, frames)
        sys.exit(1)
    finally:
        (c.target / "audit.json").write_text(json.dumps(c.diagnostics, ensure_ascii=False, indent=2))
