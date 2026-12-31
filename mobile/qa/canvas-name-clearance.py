"""Measure the lower gap of the first letter Ș in the 500 px Bujor selection."""
import json
from pathlib import Path
import sys
from PIL import Image

def measure(path):
    with Image.open(path) as source:
        assert source.size == (500, 1055), "Alt profil"
        im = source.convert("RGB")
    def outline(x, y):
        r, g, b = im.getpixel((x, y))
        return 95 <= r <= 140 and g < 60 and 85 <= b <= 130
    edges = [y for y in range(im.height) if all(outline(x, y) for x in (100, 200, 300, 400))]
    assert len(edges) >= 2 and edges[-1] - edges[0] > 45, "Selecția nu este integral vizibilă"
    bottom = min(y for y in edges if y > (edges[0] + edges[-1]) // 2)
    def red(x, y):
        r, g, b = im.getpixel((x, y))
        return r > 100 and g < 75 and b < 75
    ink = [y for y in range(edges[0]+2, bottom) if any(red(x, y) for x in range(80, 110))]
    assert ink, "Lipsește litera din stânga"
    return dict(capture=path.name, last_ink=max(ink), bottom=bottom, gap=bottom-max(ink)-1)

if __name__ == "__main__":
    if len(sys.argv) < 2:
        sys.exit("Indică cel puțin o captură M062 cu Ștefan aliniat la stânga.")
    measurements = [measure(Path(name)) for name in sys.argv[1:]]
    print(json.dumps(measurements, indent=2))
    sys.exit(int(any(row["gap"] < 1 for row in measurements)))
