"""M013 · verify sampled foreground/background colors in native screenshots."""
from collections import Counter
from pathlib import Path
import sys
from PIL import Image


def rgb(code):
    return tuple(bytes.fromhex(code))


def luminance(code):
    def linear(channel):
        v = channel / 255
        return v / 12.92 if v <= .04045 else ((v + .055) / 1.055) ** 2.4
    return sum(k * linear(c) for k, c in zip((.2126, .7152, .0722), rgb(code)))


def check(path, paper, ink, plum, caption, selected, mark):
    with Image.open(path) as source:
        image = source.convert("RGB")
    pixels = Counter(image.get_flattened_data())
    for name, bg, fg, minimum in [
        ("text", paper, ink, 4.5), ("titlu", paper, plum, 4.5), ("pas", paper, caption, 4.5),
        ("chenar", paper, "8d7e87", 3), ("selecție", paper, selected, 3), ("bifă", selected, mark, 3)
    ]:
        lower, higher = sorted((luminance(bg), luminance(fg)))
        ratio = (higher + .05) / (lower + .05)
        count = pixels[rgb(fg)]
        if name == "bifă":
            # Check the mark only inside the selected square, away from page and system bars.
            mask = Image.new("L", image.size)
            mask.putdata([255 if v == rgb(selected) else 0 for v in image.get_flattened_data()])
            bounds = mask.getbbox()
            if bounds is None:
                raise ValueError("Selecție absentă")
            count = Counter(image.crop(bounds).get_flattened_data())[rgb(fg)]
        print(path.name, name, bg, fg, round(ratio, 2), count)
        if pixels[rgb(bg)] < 10 or count < 4 or ratio < minimum:
            raise ValueError("Culoare absentă sau contrast insuficient pentru " + name)


if __name__ == "__main__":
    root = Path(sys.argv[1])
    check(root / "preferences-layout/M013-tall-00.png", "f8f7f3", "281324", "481138",
          "695569", "48632d", "ffffff")
    check(root / "preferences-layout/M013-compact-00.png", "151116", "f4eef5", "d3afd4",
          "c0b6c3", "c7efce", "151116")
