"""List paired captures from the Android sizing revision, independently of historical verdicts."""
import csv
from pathlib import Path
import re
import sys

qa = Path(__file__).resolve().parent
docs = qa.parents[1] / "docs/mobile"
# Explicit build provenance, independent of file dates after copying a working tree.
builds = ["67708552", "acbde0ee", "34ea8e81", "c32ab023", "2d4437c4", "1c66cba9", "9d712de7", "376ada18", "99523295", "eac89d62", "bb92db23", "afa1f242", "7f99b76a", "9492dc3c", "a49b442c", "7c5cb38d", "43ccbfb8", "42b0dfa3", "aa2cbee8", "ab468479", "06403cfa", "c9028afe", "abfc92a1", "13917cc3", "32922ebf", "51dbe1e7", "1f2b6a5e", "d4684d23", "0e94c3ff", "be9bf1b0", "8d83178a", "266f9955", "2d5fc7a3", "9416069c", "6dd9edc9", "7ea2d09a", "0cc3f9f1", "38dd3130", "f65b4534", "95134838", "7ebcb34e", "7987c242", "c3e2ec1b", "59ed48f8", "e86a8df9"]
compact = ["093957da", "400dd2e4", "c4e98c6e", "b612f9d9", "22486e8e", "4c7db8ff"]
builds.extend(compact)
menu = ["56c092aa", "92eb79a4", "a2efe3a6", "34831a5a", "d2be03e0", "188da5c3", "6b242aff", "edcf9c25", "4f4b7374", "921f46da", "62be7b1a", "e8b90ca4", "7644aec1", "3fb971d1", "c26d6cf5", "82f59dac", "68b4db87", "a38b630c", "30263127", "3103c9af", "48045743", "95e35c61", "7c13081c", "14f4f90d", "e0693ab0", "4c5841c8", "dd3a00d0", "287be381", "5e2846e4", "fb1aa328", "2cbe8b42", "ac4b5edf", "7607253b", "0c925739", "5b244fc6", "266d8f8c", "abd0d22d", "d1a0da2d", "796008ed", "ca5a9a41", "aec3f5ef"]
builds.extend(menu)
for build in builds:
    log = (qa / "integration" / build / "build.txt").read_text()
    if not re.search(rf"^{build}[a-f0-9]{{56}} ", log, re.M):
        sys.exit(f"Identitate APK absentă pentru {build}")
rows = [[v.strip() for v in x.strip("|").split("|")] for x in
        (docs / "ECRANE.md").read_text().splitlines() if x.startswith("| [M")]
out = csv.writer(sys.stdout, lineterminator="\n")
out.writerow(["Cadru", "Grup", "Pagină", "Verdict istoric", "Ultima comparație după redimensionare",
              "Comparație după a doua reducere", "Comparație după refacerea meniului"])
seen = set()
for row in rows:
    frame = row[0][1:5]
    if frame in seen:
        sys.exit("Cadru repetat " + frame)
    seen.add(frame)
    result = second = revised = ""
    for build in reversed(builds):
        root = qa / frame / ("retest-" + build)
        files = [root / "android.png", *(root / "analysis" / name for name in
                 ("comparison.png", "overlay.png", "diff-x8.png"))]
        if all(f.is_file() and f.stat().st_size for f in files):
            path = str(files[1].relative_to(qa))
            result = result or path
            if build in compact:
                second = second or path
            if build in menu:
                revised = revised or path
    out.writerow([frame, row[2][1:4], row[3], row[-1], result, second, revised])
if seen != {f"M{i:03}" for i in range(1, 289)}:
    sys.exit("Inventar incomplet")
