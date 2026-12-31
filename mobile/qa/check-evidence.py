#!/usr/bin/env python3
"""Verificare structurală a probelor Android. Nu acordă un verdict vizual."""
import argparse
from pathlib import Path
import re
import struct
from urllib.parse import unquote, urlsplit
import zlib

QA = Path(__file__).resolve().parent
ROOT = QA.parents[1]
LINK = re.compile(r'(?:\]\(\s*|^\s*\[[^\]]+\]:\s*)(?:<([^>]+)>|((?:[^\s()]|\([^()]*\))+))', re.M)
OUTPUTS = ("comparison.png", "overlay.png", "diff-x8.png")


def png_size(path):
    data = memoryview(path.read_bytes())
    if data[:8] != b"\x89PNG\r\n\x1a\n":
        raise ValueError("semnătură PNG invalidă")
    offset, size, payload = 8, None, 0
    while offset + 12 <= len(data):
        length, kind = struct.unpack_from(">I4s", data, offset)
        end = offset + 8 + length
        if end + 4 > len(data):
            raise ValueError("bloc PNG trunchiat")
        if zlib.crc32(data[offset + 4:end]) != struct.unpack_from(">I", data, end)[0]:
            raise ValueError("CRC invalid")
        if size is None or kind == b"IHDR":
            if offset != 8 or kind != b"IHDR" or length != 13:
                raise ValueError("antet IHDR invalid")
            size = struct.unpack_from(">II", data, offset + 8)
            if not all(size):
                raise ValueError("dimensiune nulă")
        elif kind == b"IDAT":
            payload += length
        elif kind == b"IEND":
            if payload and not length and end + 4 == len(data):
                return size
            break
        offset = end + 4
    raise ValueError("date IDAT sau final IEND invalid")


def check(frame):
    folder = QA / frame
    reference = ROOT / "docs/mobile/referinte" / f"{frame}.png"
    report = folder / "raport.md"
    errors, links, sizes = [], set(), {}
    if not report.is_file() or not report.stat().st_size:
        errors.append("raport.md lipsește sau este gol")
    else:
        for angle, plain in LINK.findall(report.read_text(encoding="utf-8")):
            url = urlsplit(angle or plain)
            if url.scheme or url.netloc or not url.path or url.path.startswith("/"):
                continue
            target = (folder / unquote(url.path)).resolve()
            if not target.is_relative_to(ROOT) or not target.is_file() or not target.stat().st_size:
                errors.append(f"legătură locală invalidă — {url.path}")
            else:
                links.add(target)

    images = {reference, folder / "android.png", *folder.rglob("*.png")}
    groups = {p.parent for p in images if p.name in OUTPUTS}
    images.update(p for p in links if p.suffix.lower() == ".png")
    groups.update(p for p in folder.rglob("analysis") if p.is_dir())
    if not groups:
        errors.append("lipsește setul de comparație")
    for group in groups:
        images.update(group / name for name in OUTPUTS)
    for path in sorted(images):
        try:
            sizes[path] = png_size(path)
        except (OSError, ValueError) as error:
            errors.append(f"{path.relative_to(ROOT)} — {error}")

    if reference in sizes:
        width, height = sizes[reference]
        for path, size in sizes.items():
            if path.name in OUTPUTS or path == folder / "android.png":
                expected = (width * (2 if path.name == "comparison.png" else 1), height)
                if size != expected:
                    errors.append(f"{path.relative_to(ROOT)} — {size}, așteptat {expected}")
    for group in sorted(groups):
        dimensions = []
        for name in OUTPUTS:
            size = sizes.get(group / name)
            dimensions.append(f"{name} {size[0]}×{size[1]}" if size else f"{name} invalid")
        print(group.relative_to(folder), "·", " · ".join(dimensions))
    if not any(group.name == "analysis" and group.parent.parent == folder
               and group.parent.name.startswith("retest")
               and all(group / name in sizes for name in OUTPUTS) for group in groups):
        print("Notă — niciun set complet de comparație în retest*/analysis/")
    if groups and not any(all(group / name in links for name in OUTPUTS) for group in groups):
        print("Notă — raportul nu trimite la toate cele trei imagini din același set.")
    for error in errors:
        print("Eroare —", error)
    print(f"{frame} · {len(links)} fișiere legate · {len(sizes)}/{len(images)} PNG-uri citite · "
          f"erori structurale {len(errors)} · fără verdict vizual")
    return int(bool(errors))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("frame", nargs="?", default="M003", help="M003 (implicit) sau M002")
    args = parser.parse_args()
    if not re.fullmatch(r"M[0-9]{3}", args.frame):
        parser.error("Folosește un identificator de forma M003.")
    raise SystemExit(check(args.frame))
