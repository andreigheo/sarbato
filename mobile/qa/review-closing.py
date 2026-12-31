"""M106, M107 and M228. Inspect native screenshots without changing the originals."""
import json
from itertools import groupby
from pathlib import Path
import sys

from PIL import Image, ImageStat


def banner(path):
    with Image.open(path) as source:
        image = source.convert("RGB")
    if image.width != 500 or image.height not in (1055, 1056):
        raise ValueError(f"{path.name} — profil nerecunoscut")
    # A light photo can be as bright as the page itself. Test each colour against
    # the header background at six points outside the text column.
    background = image.getpixel((4, 65))
    def photo(y):
        def distance(x):
            return max(abs(a - b) for a, b in zip(background, image.getpixel((x, y))))
        # Ignore the soft shadow at the edge of a concept image.
        return (sum(distance(x) > 5 for x in (4, 8, 11, 490, 493, 495)) >= 3
                and max(distance(x) for x in range(25, 490, 25)) > 30)

    run = max((list(rows) for match, rows in groupby(range(50, 730), photo) if match), key=len)
    def band(y):
        return ImageStat.Stat(image.crop((0, y, image.width, y + 15)).convert("L"))

    # Below the text, a dark overlay alone has the right brightness but no texture.
    bottom = band(run[-1] - 20)
    return dict(image=path.name, top=run[0], bottom=run[-1], height=len(run),
                topMedian=band(run[0] + 5).median[0], bottomMedian=bottom.median[0],
                bottomStdDev=bottom.stddev[0])


def stars(folder):
    records = json.loads((folder / "audit.json").read_text())
    bounds, = [r["bounds"] for r in records if r["event"] == "rating"]
    x, y, right, bottom = bounds
    result = {"bounds": bounds}
    for name in ("empty", "rated"):
        with Image.open(folder / f"M107-{name}.png") as source:
            if source.size != (500, 1055):
                raise ValueError("M107 — dimensiuni greșite")
            image = source.convert("RGB")
        # Count dark plum ink in each of the five native touch regions.
        positions = [round(x + (right - x) * n / 5) for n in range(6)]
        counts = []
        for left, end in zip(positions, positions[1:]):
            area = image.crop((left, y, end, bottom))
            counts.append(sum(count for count, (r, g, b) in area.getcolors(area.width * area.height)
                              if g < 75 and r > g + 15 and b > g + 15))
        result[name] = counts
    result["contoursAndFills"] = all(0 < outline < fill / 2 for outline, fill in
                                    zip(result["empty"], result["rated"]))
    return result


if __name__ == "__main__":
    for item in map(Path, sys.argv[1:]):
        print(json.dumps(stars(item) if item.is_dir() else banner(item), ensure_ascii=False))
