"""M204. Inspect the two team-panel-profiles captures using their recorded selector bounds."""
from pathlib import Path
import json
import sys

from PIL import Image, ImageStat


def luminance(rgb):
    def linear(channel):
        x = channel / 255
        return x / 12.92 if x <= .04045 else ((x + .055) / 1.055) ** 2.4
    r, g, b = map(linear, rgb)
    return .2126 * r + .7152 * g + .0722 * b


def contrast(ink, paper):
    low, high = sorted((luminance(ink), luminance(paper)))
    return (high + .05) / (low + .05)


def selector(image, bounds):
    x, y, end, stop = bounds
    w, h = end - x, stop - y
    assert 0 <= x < end <= image.width and 0 <= y < stop <= image.height and min(w, h) >= 96
    # Omit the outline, right arrow and check indicator. The synthetic label
    # always starts at the left. Ignore isolated noise and antialiased edges.
    area = image.crop((x + 7, y + 7, x + w * 2 // 3, stop - 7)).convert("RGB")
    colors = area.getcolors(area.width * area.height)
    paper = max(colors)[1]
    ink = max((color for n, color in colors if n >= 12), key=lambda color: contrast(color, paper))
    return dict(background=paper, foreground=ink, contrast=contrast(ink, paper))


def dialog_buttons(image, action, night):
    """Find the gap between the two native labels in either layout."""
    brand = (211, 175, 212) if night else (72, 17, 56)
    danger = (255, 180, 174) if night else (186, 21, 28)
    colors = {"cancel": brand, action: danger if action == "revoke" else brand}
    rgb = image.convert("RGB")
    w, h = rgb.size
    # Both profiles have a blank margin inside the dialog at 10% of the width.
    # Stop at its lower edge to exclude actions on the dimmed panel underneath.
    paper = rgb.getpixel((w//10, h//2))
    bottom = next((y for y in range(h//2, h) if rgb.getpixel((w//10, y)) != paper), h)
    points = [(x, y) for y in range(h//2, bottom) for x in range(w//12, w-w//12)
              if rgb.getpixel((x, y)) in colors.values()]
    gaps = []
    for axis in (0, 1):
        offsets = sorted({p[axis] for p in points})
        gaps.extend((b - a, axis, a) for a, b in zip(offsets, offsets[1:]))
    gap, axis, split = max(gaps, default=(0, 0, 0))
    # At 320 dpi the two labels have at least 12 dp of separation. A gap
    # between letters of a single surviving label must not count as two buttons.
    if gap < 24:
        return {}
    values = {}
    for label, ink in colors.items():
        first = (label == action) if axis == 1 else (label == "cancel")
        selected = [p for p in points if (p[axis] <= split) == first]
        if len(selected) < 24 or any(rgb.getpixel(p) != ink for p in selected):
            continue
        xs, ys = zip(*selected)
        if max(xs) - min(xs) < 96 or max(ys) - min(ys) < 12:
            continue
        bounds = min(xs)-4, min(ys)-4, max(xs)+5, max(ys)+5
        area = rgb.crop(bounds)
        if max(area.getcolors(area.width * area.height))[1] != paper:
            continue
        values[label] = dict(bounds=bounds, pixels=len(selected), foreground=ink, background=paper,
                             contrast=contrast(ink, paper))
    return values


def report(folder, name, audit):
    entry = next(a for a in audit if a["event"] == "panel-layout" and a["profile"] == name
                 and a["state"] == "restored" and "assignee" in a["targets"])
    png = folder / f"M204-{name}-restored-{entry['scrolls']:02d}.png"
    with Image.open(png) as image:
        result = selector(image, entry["targets"]["assignee"])
    # Both confirmations are centered native dialogs. Inspect their body,
    # independently of the sheet behind the dialog.
    night = name == "compact"
    result["buttons"] = {}
    for action in ("transfer", "revoke"):
        with Image.open(folder / f"M204-{name}-{action}.png") as image:
            result["buttons"][action] = dialog_buttons(image, action, night)
            w, h = image.size
            area = image.crop((w//4, h*9//20, w*3//4, h*11//20))
            result[action] = ImageStat.Stat(area.convert("L")).median[0]
    result["themeMatches"] = all(result[a] < 100 if night else result[a] > 150 for a in ("transfer", "revoke"))
    measurements = [result] + [v for buttons in result["buttons"].values() for v in buttons.values()]
    result["passed"] = (result["themeMatches"] and
                        all(set(buttons) == {"cancel", action} for action, buttons in result["buttons"].items()) and
                        all(value["contrast"] >= 4.5 for value in measurements))
    # Preserve the report's display precision only after checking the raw ratios.
    for value in measurements:
        value["contrast"] = round(value["contrast"], 2)
    return result


if __name__ == "__main__":
    folder = Path(sys.argv[1])
    log = json.loads((folder / "audit.json").read_text())
    checks = {name: report(folder, name, log) for name in ("compact", "tall")}
    print(json.dumps(checks, indent=2))
    sys.exit(0 if all(case["passed"] for case in checks.values()) else 1)
