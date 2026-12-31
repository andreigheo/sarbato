"""Measure contrast in existing M042 captures, using only the recorded native bounds."""
import json
from pathlib import Path
import sys
from PIL import Image
from android_recovery_reader import _luminance

def measure(folder):
    records = json.loads((folder / "audit.json").read_text())
    seen = set()
    for item in records:
        if item.get("event") != "M042-geometry":
            continue
        boxes = dict(item["controls"])
        if item.get("identity"):
            boxes["Identitatea evenimentului"] = item["identity"]
        frame = folder / item["image"]
        with Image.open(frame) as source:
            image = source.convert("RGB")
        for label, (x, y, r, b) in boxes.items():
            side = (r - x)//6
            area = image.crop((x + side, y + 9, r - side, b - 9))
            counts = sorted(area.getcolors(area.width * area.height), reverse=True)
            if len(counts) < 2:
                raise ValueError(f"{frame.name} · nicio inscripție vizibilă")
            background = counts[0][1]
            # Sample only flat colours present in many pixels, away from the border.
            ink = next((rgb for count, rgb in counts[1:] if count >= 24 and
                        abs(_luminance(rgb) - _luminance(background)) >= .07), None)
            if ink is None:
                raise ValueError(f"{frame.name} · culoare nedetectabilă pentru {label}")
            low, high = sorted(map(_luminance, (background, ink)))
            ratio = (high + .05)/(low + .05)
            print(frame.name, label, background, ink, round(ratio, 2))
            if ratio < 4.5:
                raise ValueError(f"{frame.name} · contrast insuficient")
            seen.add(label)
    if seen != {"Înapoi", "Încearcă din nou", "Continuă manual", "Înapoi acasă", "Identitatea evenimentului"}:
        raise ValueError("M042 · acoperire incompletă")

if __name__ == "__main__":
    for directory in sys.argv[1:]:
        measure(Path(directory))
