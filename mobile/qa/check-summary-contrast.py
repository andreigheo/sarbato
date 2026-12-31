"""Measure label, detail and action contrast inside actual M014 control bounds."""
import json
from pathlib import Path
import runpy
import sys
from collections import Counter
from PIL import Image

lum = runpy.run_path(str(Path(__file__).with_name("check-preferences-contrast.py")))["luminance"]
root = Path(sys.argv[1])
for name, paper, ink, brand in [("tall-00", "f8f7f3", "281324", "481138"),
                                ("compact-02", "151116", "f4eef5", "d3afd4")]:
    path = root / f"M014-{name}.png"
    boxes, = [v["controls"] for v in json.loads((root / "audit.json").read_text()) if v.get("image") == path.name]
    im = Image.open(path).convert("RGB")
    for key, bg, fg in [("Bugetul și stilul", paper, ink), ("Bugetul și stilul", paper, brand),
                        ("Generează planul", brand, paper)]:
        x, y, r, b = boxes[key]
        pixels = Counter(im.crop((x+90, y+5, r-90, b-5)).get_flattened_data())
        low, high = sorted([lum(bg), lum(fg)])
        ratio = (high+.05)/(low+.05)
        count = pixels[tuple(bytes.fromhex(fg))]
        print(path.name, key, bg, fg, round(ratio, 2), count)
        if count < 10 or pixels[tuple(bytes.fromhex(bg))] < 10 or ratio < 4.5:
            raise ValueError("Contrast insuficient sau culori absente.")
