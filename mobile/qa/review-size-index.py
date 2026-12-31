"""Generate a local, offline viewer for the 1:1 Android comparisons."""
from pathlib import Path
from html import escape
import csv
import re

qa = Path(__file__).resolve().parent
directory = qa / "review-20261230" / "compact-024"
rows = list(csv.reader((directory / "dimensiuni.csv").read_text().splitlines()))[1:]
options = []
for frame, group, title, _, _, _, source in rows:
    if not source:
        continue
    assert re.fullmatch(frame + r"/retest-[0-9a-f]{8}/analysis/comparison.png", source)
    assert (qa / source).is_file()
    report = "../../../design-qa.md" if frame == "M001" else f"../../{frame}/raport.md"
    assert (directory / report).is_file()
    label = f"{frame} · {title}" + (" (variantă)" if "M043" <= frame <= "M048" else "")
    capture = Path(source).parents[1] / "android.png"
    assert (qa / capture).is_file()
    before = f"../../{frame}/android.png" if (qa / frame / "android.png").is_file() else ""
    options.append(f'<option value="{frame}" data-file="../../{capture}" data-before="{before}" data-report="{report}">{escape(label)}</option>')

wedding = qa / "M049/retest-a38b630c/android.png"
page = """<!doctype html>
<html lang="ro"><meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>Sarbato · Comparații pe Android</title>
<style>
*{box-sizing:border-box}body{margin:0;color:#36132e;background:#f8f7f3;font:15px system-ui}
header{margin:auto;padding:14px;max-width:1070px}nav,section{display:flex;align-items:center;gap:8px;flex-wrap:wrap}
b{font-size:20px;letter-spacing:-.7px}small{margin-left:auto}nav{margin:12px auto}
button,a,select{background:white;color:#481138;font:inherit;padding:9px 13px;border:1px solid #d5c6cf;border-radius:10px}
button,select{cursor:pointer}select{flex:1;min-width:0}button:disabled{opacity:.42}
p{font-size:13px;margin:9px 0 0;color:#6b5264}main{overflow:auto;text-align:center;padding:0 10px 24px}
article{display:flex;justify-content:center;align-items:flex-start;gap:8px;min-width:min-content}
figure{margin:0;min-width:0}figcaption{font-weight:bold;margin:0 0 6px}
img{display:block;margin:auto;max-height:calc(100dvh - 198px);max-width:calc((100vw - 56px) / var(--columns,2));width:auto;height:auto}
.full img{max-height:none;max-width:none}a{text-decoration:none}a:hover,button:hover{background:#eee3eb}
</style>
<header><section><b>Sarbato · Android</b><small>COUNT din 288 de cadre comparate</small></section>
<nav><button id="prev" aria-label="Precedentul">←</button><select id="frame" aria-label="Cadru">OPTIONS</select>
<button id="next" aria-label="Următorul">→</button><button id="size">Mărime reală</button><a id="report">Fișă</a></nav>
<section><label><input id="compare" type="checkbox" checked> Include versiunea veche</label>
<label id="home" hidden><input id="wedding" type="checkbox" checked> Nunta din concept</label>
<small id="build"></small></section>
<p>Capturile provin din mai multe versiuni de test. Unele diferențe țin de datele evenimentului. Verificarea finală rămâne deschisă.</p></header>
<main><article id="frames">
<figure><figcaption>Concept</figcaption><img id="concept" alt="Planșă originală"></figure>
<figure id="previous"><figcaption>Înainte</figcaption><img id="old" alt="Captură anterioară"></figure>
<figure><figcaption>Acum</figcaption><img id="image" alt="Captură Android"></figure>
</article></main>
<script>
const el=id=>document.getElementById(id), select=el('frame');
function show(){
  const o=select.selectedOptions[0];
  const wedding='WEDDING_FILE';
  el('home').hidden=o.value!=='M049' || !wedding;
  const src=!el('home').hidden && el('wedding').checked?wedding:o.dataset.file;
  el('concept').src='../../../../docs/mobile/referinte/'+o.value+'.png';
  el('compare').disabled=!o.dataset.before;
  const before=el('compare').checked && !!o.dataset.before;
  el('previous').hidden=!before;
  if(before)el('old').src=o.dataset.before;
  el('frames').style.setProperty('--columns',before?3:2);
  el('image').src=src;
  el('image').alt=o.textContent;
  el('report').href=o.dataset.report;
  el('build').textContent='Versiunea '+src.split('retest-')[1].split('/')[0];
  el('prev').disabled=select.selectedIndex===0;
  el('next').disabled=select.selectedIndex===select.length-1;
  location.hash=o.value;
}
function start(){select.value=location.hash.slice(1)||'M019';if(select.selectedIndex<0)select.selectedIndex=0;show()}
el('prev').onclick=()=>{select.selectedIndex--;show()};
el('next').onclick=()=>{select.selectedIndex++;show()};
el('size').onclick=()=>{el('size').textContent=document.body.classList.toggle('full')?'Încadrează':'Mărime reală'};
el('wedding').onchange=show;el('compare').onchange=show;select.onchange=show;window.onhashchange=start;start();
</script></html>"""
page = page.replace("WEDDING_FILE", "../../" + str(wedding.relative_to(qa)) if wedding.is_file() else "")
(directory / "comparatii.html").write_text(page.replace("COUNT",str(len(options))).replace("OPTIONS","\n".join(options)))
