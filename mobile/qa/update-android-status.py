"""Refresh the visual QA inventory without altering editorial notes or page verdicts."""
import re
from collections import Counter, defaultdict
from pathlib import Path

root = Path(__file__).resolve().parents[2]
docs = root / "docs/mobile"
names = dict(re.findall(r"^## (G\d\d)\n\n\*\*(.*?)\*\*", (docs / "OBIECTIVE.md").read_text(), re.M))
frames = set()
groups = defaultdict(Counter)
columns = ["Confirmat QA Android", "În verificare", "Referință", "În așteptare"]
for row in (docs / "ECRANE.md").read_text().splitlines():
    if not row.startswith("| [M"):
        continue
    cells = [f.strip() for f in row.split("|")]
    frame = cells[1][1:5]
    group = cells[3][1:4]
    assert group in names and frame not in frames and cells[8] in columns, row
    groups[group][cells[8]] += 1
    frames.add(frame)
assert frames == {f"M{index:03d}" for index in range(1,289)}
totals = sum(groups.values(), Counter())
path = Path(__file__).with_name("STADIU-ANDROID.md")
status = path.read_text().split("\n## Verificări vizuale pe module")[0].rstrip()
counts = "{} de cadre confirmate, {} în verificare, {} referințe alternative și {} în așteptare".format(
    *(totals[key] for key in columns))
status, n = re.subn(r"Registrul cuprinde [^.]+\.", f"Registrul cuprinde {counts}.", status)
assert n == 1
table = ["## Verificări vizuale pe module",
         "Un cadru poate reprezenta o stare a aceleiași pagini. În verificare înseamnă că există dovezi și mai sunt probe sau corecții de făcut. În așteptare înseamnă că lipsește comparația documentată.",
         "| Modul | Confirmate | În verificare | Referințe alternative | În așteptare |\n|---|---:|---:|---:|---:|"]
for group, name in names.items():
    if groups[group]:
        table.append(f"| [{name}](../../docs/mobile/OBIECTIVE.md#{group.lower()}) | " +
                     " | ".join(str(groups[group][key]) for key in columns) + " |")
table.append("| **Total** | " + " | ".join(str(totals[key]) for key in columns) + " |")
path.write_text(status + "\n\n" + "\n\n".join(table[:3]) + "\n" + "\n".join(table[3:]) + "\n")
print(counts)
