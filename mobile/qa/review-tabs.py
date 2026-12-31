"""Measure rendered navigation icons and labels using real button bounds, independently of selection."""
import csv
import json
from pathlib import Path
import sys
from PIL import Image

ROOT = Path(__file__).resolve().parent
FRAMES = {"M049": "Acasă", "M050": "Plan", "M058": "Invitați", "M085": "Buget", "M094": "Mai mult"}

def ink(image, box):
    left, top, right, bottom = box
    bounds = image.crop(box).point(lambda g: 255 if g < 155 else 0).getbbox()
    if not bounds:
        raise ValueError(f"Zonă goală {box}")
    x, y, r, b = bounds
    return left + x, top + y, left + r - 1, top + b - 1

def measure(output, source, frame, path, boxes):
    with Image.open(path) as raw:
        image = raw.convert("RGB").getchannel("G")
    for title, box in boxes.items():
        l, t, r, b = box
        mask = image.crop(box).point(lambda g: 255 if g < 155 else 0)
        lines = [y for y in range(b-t) if mask.crop((0, y, r-l, y+1)).getbbox()]
        gap, split = max((v-u, (u+v)//2) for u, v in zip(lines, lines[1:]))
        if gap < 3:
            raise ValueError(f"Separare neclară pentru {title} în {path}")
        icon = ink(image, (l, t, r, t+split))
        label = ink(image, (l, t+split, r, b))
        output.writerow([source, frame, image.width, title, int(FRAMES[frame] == title), *icon, *label])

def main():
    out = csv.writer(sys.stdout, lineterminator="\n")
    out.writerow(["Sursă", "Cadru", "Lățime", "Filă", "Selectată", "Icon X1", "Icon Y1", "Icon X2",
                  "Icon Y2", "Text X1", "Text Y1", "Text X2", "Text Y2"])
    for frame, active in FRAMES.items():
        boxes = {name:(i*100, 951, i*100+100, 1024) for i, name in enumerate(FRAMES.values())}
        measure(out, "Concept", frame, ROOT.parents[1] / "docs/mobile/referinte" / (frame+".png"), boxes)
        for build in sys.argv[1:]:
            directory = ROOT / "integration" / build / "more-menu"
            log = json.loads((directory / "audit.json").read_text())
            for profile, suffix in (("500x1055", ""), ("1224x2700", "-1224x2700")):
                geometry = [r["tabs"] for r in log if r["event"] == "navigation" and
                            r["config"][0] == profile and r["active"] == active]
                if not geometry or any(other != geometry[0] for other in geometry):
                    raise ValueError(f"Geometrie lipsă sau instabilă la {build}, {frame}, {profile}")
                measure(out, build, frame, directory / (frame+suffix+".png"), geometry[0])

if __name__ == "__main__":
    main()
