"""Cross-check Android evidence inventory. No device, service or acceptance changes."""
import csv
import filecmp
import os
from collections import Counter
from pathlib import Path
import re
import sys

qa = Path(__file__).resolve().parent
docs = qa.parents[1] / 'docs/mobile'
album = Path(os.environ['SARBATO_ALBUM'])
if not filecmp.cmp(album/'Telefon-index.pdf', docs/'referinte/Ecrane.pdf', shallow=False):
    sys.exit('Albumul nu corespunde registrului.')
rows = [[v.strip() for v in x.strip('|').split('|')] for x in
        (docs/'ECRANE.md').read_text().splitlines() if x.startswith('| [M')]
summary = (qa/'STADIU-ANDROID.md').read_text()
counts = Counter()
statuses = ['Confirmat QA Android', 'În verificare', 'Referință', 'În așteptare']
seen = set()
out = csv.writer(sys.stdout, lineterminator='\n')
out.writerow(['Cadru','Modul','Stare','Decizie','Original local','Seturi retest*/analysis complete'])
for row in rows:
    frame = re.match(r'^\[(M\d+)\]', row[0])[1]
    group = re.match(r'^\[(G\d+)\]', row[2])[1]
    if frame in seen or len(row) != 8 or row[-1] not in statuses:
        sys.exit('Rând invalid ' + frame)
    seen.add(frame)
    counts[group, row[-1]] += 1
    original = album/'Ecrane'/('Sarbato-' + frame[1:] + '.png')
    local = docs/'referinte'/(frame+'.png')
    if not original.is_file() or (local.exists() and not filecmp.cmp(local, original, shallow=False)):
        sys.exit('Original lipsă sau diferit ' + frame)
    if not local.exists() and row[-1] != 'În așteptare':
        sys.exit('Referință locală lipsă ' + frame)
    sets = sum(all((p/name).is_file() for name in ('comparison.png','diff-x8.png','overlay.png'))
               for p in (qa/frame).glob('retest*/analysis'))
    out.writerow([frame,group,row[3],row[-1], 'identic' if local.exists() else 'neimportat',sets])
if not {f'M{i:03}' for i in range(1,289)} <= seen:
    sys.exit('Cadre lipsă din M001–M288.')
for g in [f'G{i:02}' for i in range(23)] + ['Total']:
    key = '#'+g.lower()+')' if g != 'Total' else '**Total**'
    line, = [line for line in summary.splitlines() if line.startswith('| ') and key in line]
    actual = [int(x) for x in line.split('|')[2:-1]]
    expected = [sum(v for (group, state),v in counts.items() if state == s and g in (group,'Total'))
                for s in statuses]
    if actual != expected:
        sys.exit('Situație diferită de registru la ' + g)
