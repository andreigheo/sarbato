"""M012 at 500×1055. Compare the lower TalkBack outline against label ink in the plain frame."""
from pathlib import Path
import json
import sys
from PIL import Image

root = Path(sys.argv[1])
events = json.loads((root / "profile.json").read_text())
frame, = [e for e in events if e["event"] == "layout" and e["png"] == "M012.png"]
plain = Image.open(root / frame["png"]).convert("RGB")
if plain.size != (500, 1055):
    sys.exit("Profil de referință incorect.")
failed = []
for title in ("Grădină", "Modern", "Tradițional", "Minimalist"):
    event, = [e for e in events if e["event"] == "tab" and e["control"] == title and e["talkback"]]
    focused = Image.open(root / event["png"]).convert("RGB")
    if focused.size != plain.size:
        sys.exit("Dimensiuni diferite.")
    x, _, right, bottom = frame["controls"][title]
    ink, border = [], []
    for y in range(bottom - 35, bottom + 2):
        pixels = [plain.getpixel((i, y)) for i in range(x + 24, right - 24)]
        overlay = [focused.getpixel((i, y)) for i in range(x + 24, right - 24)]
        if any(g < 140 and g < r - 20 for r, g, b in pixels):
            ink.append(y)
        if sum(g > r + 22 and g > b + 22 for r, g, b in overlay) > .9 * len(overlay):
            border.append(y)
    if not ink or not border:
        sys.exit("Text sau contur nedetectat la " + title)
    gap = min(border) - max(ink) - 1
    print(title, "· ultimul pixel de text", max(ink), "· contur de la", min(border), "· spațiu", gap)
    if gap < 2:
        failed.append(title)
if failed:
    sys.exit("Contur prea aproape de text la " + ", ".join(failed))
