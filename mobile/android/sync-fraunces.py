"""Reproduce the two bundled Fraunces subsets from the existing Next font cache."""
import ctypes as c
import hashlib
from pathlib import Path
import struct

base = Path(__file__).resolve().parent
cache = base.parent.parent / ".next/dev/static/media"
ft = c.CDLL("libfreetype.so.6")
library = c.c_void_p()
assert ft.FT_Init_FreeType(c.byref(library)) == 0
for name, prefix, chars, digest in [
    ("latin", "77325a6a4c36b5c4", "ÂâÎî", "c280d5e5d2e48136c638c862fca65ce9cf40fdd0e3937f3f3fea802637273800"),
    ("ext", "a03793faf9ebb2f1", "ĂăȘșȚț", "cff6835186dc5605e7f865b0a481febf9f85e9a02215bb40c046b993ac7e3983"),
]:
    dest = base / f"src/main/res/font/fraunces_{name}.ttf"
    source = next(cache.glob(prefix + "*.woff2"), dest)
    face = c.c_void_p()
    assert ft.FT_New_Face(library, bytes(source), 0, c.byref(face)) == 0
    assert all(ft.FT_Get_Char_Index(face, ord(ch)) for ch in chars)
    size = c.c_ulong()
    assert ft.FT_Load_Sfnt_Table(face, 0, 0, None, c.byref(size)) == 0
    buf = c.create_string_buffer(size.value)
    assert ft.FT_Load_Sfnt_Table(face, 0, 0, buf, c.byref(size)) == 0
    ft.FT_Done_Face(face)
    data = buf.raw
    # FreeType reorders the WOFF2 tables. Recompute the SFNT checksum adjustment.
    data = bytearray(data)
    tables = struct.unpack_from(">H", data, 4)[0]
    offset, = [pos for tag, _, pos, _ in struct.iter_unpack(">4sIII", data[12:12+16*tables]) if tag == b"head"]
    struct.pack_into(">I", data, offset + 8, 0)
    checksum = sum(x for x, in struct.iter_unpack(">I", data))
    struct.pack_into(">I", data, offset + 8, (0xB1B0AFBA - checksum) % 2**32)
    assert hashlib.sha256(data).hexdigest() == digest
    if source != dest:
        dest.write_bytes(data)
    print(name, chars, len(data))
ft.FT_Done_FreeType(library)
