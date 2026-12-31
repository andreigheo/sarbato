#!/usr/bin/env python3
"""M202–M203. Offline pixel checks for team-invite-compact and team-rotate."""
from importlib.util import module_from_spec, spec_from_file_location
import json
from pathlib import Path
import sys

from PIL import Image, ImageColor

sys.dont_write_bytecode = True
spec = spec_from_file_location("team_contrast", Path(__file__).with_name("android-team-contrast.py"))
team = module_from_spec(spec)
spec.loader.exec_module(team)


class Samples:
    def __init__(self, folder):
        self.folder = folder
        self.checks = {}

    def frame(self, name, size):
        self.name = name
        with Image.open(self.folder / (name + ".png")) as png:
            if png.size != size:
                raise ValueError(f"{name}: {png.size} != {size}")
            self.image = png.convert("RGB")

    def measure(self, label, box, ink, background, minimum=4.5):
        """Check solid glyph pixels and the actual modal background within this control."""
        x, y, right, bottom = box
        if not (0 <= x < right <= self.image.width and 0 <= y < bottom <= self.image.height):
            raise ValueError(f"{self.name}: {box}")
        area = self.image.crop(box)
        colors = area.getcolors(area.width * area.height)
        paper = max(colors)[1]
        rgb = ImageColor.getrgb(ink)
        count = sum(n for n, color in colors if color == rgb)
        ratio = team.contrast(rgb, paper) if count >= 12 else None
        self.checks[self.name + "/" + label] = dict(
            bounds=box, foreground=ink, pixels=count, background="#%02x%02x%02x" % paper,
            contrast=round(ratio, 2) if ratio is not None else None, minimum=minimum,
            passed=paper == ImageColor.getrgb(background) and ratio is not None and ratio >= minimum)

    def report(self):
        return dict(passed=bool(self.checks) and all(v["passed"] for v in self.checks.values()),
                    measurements=self.checks)


def compact(folder):
    log = json.loads((folder / "audit.json").read_text())
    targets = {v["name"]: v["bounds"] for v in log if v["event"] == "target"}
    buttons, = [v["bounds"] for v in log if v["event"] == "confirmation"]
    viewport, = [v["viewport"] for v in log if v["event"] == "summary-scroll"]
    s = Samples(folder)
    paper, ink, brand, muted = "#151116", "#f4eef5", "#d3afd4", "#cbbdcd"
    for profile, size in (("compact", (640, 1136)), ("landscape", (1136, 640))):
        def target(page, suffix):
            name = f"{page}-{profile}-{suffix}"
            s.frame(name, size)
            return targets[name]

        for field in ("email", "selected" if profile == "compact" else "role"):
            x, y, end, stop = target("M202", field)
            # Keep the mail/people glyph, chevron and outline outside the text sample.
            s.measure("text", (x+60, y+6, end-44, stop-6), ink, paper)
            s.measure("outline", (x, y, end, stop), "#8d7e87", paper, 3)
        for page, suffix in (("M202", "verify"), ("M203", "review")):
            x, y, end, stop = target(page, suffix)
            s.measure("action", (x+20, y+6, end-20, stop-6), paper, brand)
        for section in ("Buget", "Logistică"):
            x, y, end, stop = target("M203", section)
            text = (x+105, y, end-54, stop)
            s.measure("heading", text, ink, paper)
            s.measure("summary", text, muted, paper)
            s.measure("status", text, "#35853a", paper, 3)
            suffix = "-changed" if profile == "compact" else "-right"
            x, y, end, stop = target("M203", section + suffix)
            s.measure("checkbox", (x, y, x+60, stop), brand, paper, 3)
            s.measure("permission", (x+64, y, end, stop), ink, paper)

    # The four single-line rows start at the recorded spinner origin on this
    # 320 dpi profile. The last row is the preselected role in this fixture.
    s.frame("M202-compact-choices", (640, 1136))
    x, y, end, stop = targets["M202-compact-role"]
    height = stop-y
    for index in range(4):
        top = y + index * height
        s.measure(f"choice-{index+1}", (x+6, top+4, end, top+height-4),
                  ink, "#4b334a" if index == 3 else paper)

    for suffix in ("confirm", "confirm-end"):
        s.frame("M203-landscape-" + suffix, (1136, 640))
        s.measure("message", viewport, "#ffffff", "#424242")
        for key in ("button1", "button2"):
            s.measure(key, buttons[key], brand, "#424242")
    return s.report()


def reference(folder):
    # These archived 500×1057 frames have no per-row bounds in the audit.
    # Use separate text samples inside the known rows, away from side icons.
    s = Samples(folder)
    paper, ink, brand, muted = "#f8f7f3", "#281324", "#481138", "#615163"
    s.frame("M202-before", (500, 1057))
    for label, top in (("email", 323), ("role", 459), ("event", 599)):
        s.measure(label, (65, top+5, 429, top+55), ink, paper)
    s.measure("outline", (28, 459, 472, 519), "#8d7e87", paper, 3)
    s.measure("verify", (48, 949, 452, 989), paper, brand)
    s.frame("M203-collapsed", (500, 1057))
    for i, section in enumerate(("Plan", "Participanți", "Buget", "Documente",
                                 "Invitații", "Coordonare", "Logistică")):
        top = 184 + 82*i
        box = (107, top, 425, top+78)
        s.measure(section + "/heading", box, ink, paper)
        s.measure(section + "/summary", box, muted, paper)
        s.measure(section + "/status", box, "#35853a", paper, 3)
    s.measure("review", (48, 949, 452, 989), paper, brand)
    s.frame("M203-before", (500, 1057))
    for state, top in (("checked", 233), ("unchecked", 443)):
        s.measure(state, (31, top, 65, top+60), brand, paper, 3)
        s.measure(state + "/text", (67, top, 450, top+60), ink, paper)
    return s.report()


if __name__ == "__main__":
    if len(sys.argv) != 3:
        sys.exit("android-team-invite-contrast.py TEAM_INVITE_COMPACT TEAM_ROTATE")
    results = dict(compact=compact(Path(sys.argv[1])), reference=reference(Path(sys.argv[2])))
    print(json.dumps(results, ensure_ascii=False, indent=2))
    sys.exit(0 if all(case["passed"] for case in results.values()) else 1)
