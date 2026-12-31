#!/usr/bin/env python3
"""Limite vizibile incluse, în ordinea regiunilor din metrics.json (referință, Android)."""
import argparse
import json
from pathlib import Path

from PIL import Image

QA = Path(__file__).resolve().parent
REFERENCES = QA.parents[1] / "docs/mobile/referinte"
INK = [255 if g < 155 else 0 for g in range(256)]
LIGHT = [255 if g > 150 else 0 for g in range(256)]


def green(path):
    with Image.open(path) as image:
        return image.convert("RGB").getchannel("G")


def bounds(channel, region, threshold):
    # PIL exclude dreapta și jos atât la crop, cât și la getbbox.
    box = channel.crop(region).point(threshold).getbbox()
    if box is None:
        return None
    x, y = region[:2]
    left, top, right, bottom = box
    return [x + left, y + top, x + right - 1, y + bottom - 1]


def main():
    parser = argparse.ArgumentParser(description=__doc__, allow_abbrev=False)
    parser.add_argument("page", help="de exemplu M031")
    parser.add_argument("run", help="directorul probei, de exemplu retest")
    parser.add_argument("--light-label", action="append", default=[], metavar="REGIUNE",
                        help="text deschis pe fundal închis (opțiune repetabilă)")
    parser.add_argument("--exclude", action="append", default=[], metavar="REGIUNE",
                        help="omite o regiune suplimentară (opțiune repetabilă)")
    args = parser.parse_args()
    folder = QA / args.page / args.run
    try:
        metrics = json.loads((folder / "analysis/metrics.json").read_text(encoding="utf-8"))
        reference = green(REFERENCES / f"{args.page}.png")
        android = green(folder / "android.png")
    except (OSError, ValueError) as error:
        parser.error(str(error))
    if reference.size != android.size:
        parser.error(f"Dimensiuni diferite — {reference.size} și {android.size}")
    width, height = reference.size
    excluded = {"full", *args.exclude}
    unknown = set(args.light_label + args.exclude) - metrics.keys()
    if unknown:
        parser.error("Regiuni necunoscute — " + ", ".join(sorted(unknown)))

    rows = []
    for name, entry in metrics.items():
        if name in excluded:
            continue
        region = entry.get("bounds") if isinstance(entry, dict) else None
        if not (isinstance(region, list) and len(region) == 4 and all(type(v) is int for v in region)
                and 0 <= region[0] < region[2] <= width and 0 <= region[1] < region[3] <= height):
            parser.error(f"Limite nevalide pentru {name} — {region}")
        threshold = LIGHT if name in args.light_label else INK
        rows.append((name, bounds(reference, region, threshold), bounds(android, region, threshold)))

    print("Componente vizibile la G < 155 sau G > 150 pentru textul butonului principal. Coordonate incluse.")
    for row in rows:
        print(*row)


if __name__ == "__main__":
    main()
