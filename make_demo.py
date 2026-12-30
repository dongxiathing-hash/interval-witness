"""Render an entirely offline, static evidence reader from measured chart pages. No hosting required."""

import base64
import json
from pathlib import Path

import fitz

STYLE = """
:root{color-scheme:light;--ink:#122f31;--line:#d5ddd3;--bg:#f4f3eb;--accent:#006c61}*{box-sizing:border-box}body{margin:0;background:var(--bg);color:var(--ink);font:16px/1.55 system-ui,-apple-system,sans-serif}main{max-width:1040px;margin:0 auto;padding:36px 28px 65px}.eyebrow,.idx{font:700 12px/1.5 ui-monospace,monospace;letter-spacing:.125em;text-transform:uppercase;color:#386057}h1{margin:6px 0;font:600 clamp(30px,7vw,66px)/1 Georgia,serif;letter-spacing:-.035em}p{max-width:75ch}header{border-top:3px solid var(--ink);padding:17px 0 6px}nav{display:flex;gap:6px;flex-wrap:wrap;margin:20px 0}button{font:600 14px/1.3 inherit;font-family:inherit;color:#234842;border:1px solid #abbdb3;background:#fafaf4;border-radius:5px;padding:9px 12px;cursor:pointer}button[aria-pressed=true]{background:var(--ink);color:white;border-color:var(--ink)}button:focus-visible{outline:3px solid #ba6724;outline-offset:2px}article{padding:20px;background:white;border:1px solid var(--line);border-radius:4px;display:grid;grid-template-columns:minmax(0,1.1fr) minmax(0,1fr);gap:23px}figure{margin:0;align-self:start}figure img{width:100%;height:auto;border:1px solid var(--line);display:block}h2{font:600 27px/1.15 Georgia,serif;margin:6px 0 12px}dl{display:grid;grid-template-columns:minmax(90px,auto) 1fr;gap:5px 12px;margin:0}dt{color:#45625a}dd{margin:0;font:600 14px/1.6 ui-monospace,monospace;overflow-wrap:anywhere}.w{border-left:3px solid #bd5b26;background:#fbf6ed;padding:9px 12px;margin:14px 0 0;font-size:14px}figcaption,small{font-size:13px;color:#4b6158}.meta{margin:18px 0 0;display:flex;gap:26px;flex-wrap:wrap}.meta strong{display:block;font:600 28px/1.1 Georgia,serif}.foot{font-size:14px;border-top:1px solid #afc1b6;margin-top:26px;padding-top:14px}.foot a{color:var(--accent)}@media(max-width:710px){main{padding:17px 13px 45px}article{grid-template-columns:1fr;gap:14px;padding:13px}.meta{gap:15px}}"""
SCRIPT = """
const q=id=>document.getElementById(id), pages=JSON.parse(q('payload').textContent);
function show(i){const e=pages[i],r=e.audit;
  document.querySelectorAll('button').forEach((b,j)=>b.setAttribute('aria-pressed',String(i===j)));
  q('img').src=e.image; q('img').alt='Rendered transfer PDF page '+r.page+', calibrated number line; observations in the adjacent list.';
  q('pnum').textContent='Published transfer fixture / page '+r.page;
  q('title').textContent=e.label;q('action').textContent=r.decision;q('source').textContent=r.expected;
  q('ink').textContent=r.ink===null?r.ink_status:r.ink;q('cap').textContent=r.caption===null?r.caption_status:r.caption;
  q('rule').textContent=e.rule;
  const notes=['ink','caption'].map(k=>[k,r[k+'_witness']]).filter(z=>z[1]).map(([k,v])=>k+': x = '+v.x+' is '+(v.source_contains?'IN':'OUT')+' by source, '+(v.observed_contains?'IN':'OUT')+' in this export.');
  q('witness').textContent=notes.length?notes.join(' '):(r.decision==='RELEASE'?'No witness: the two recovered sets are equal to the source.':'No invented witness: missing or uncertain evidence is not a calculated different set.');
  q('pfx').textContent=e.bundle.slice(0,19)+'…';
}
pages.forEach((e,i)=>{let b=document.createElement('button');b.type='button';b.textContent=e.label;b.onclick=()=>show(i);q('choices').append(b);});
show(0);
"""


def make(here):
    result = json.loads((here / "examples/transfer/audit.json").read_text())
    ix = json.loads((here / "evidence/receipts/index.json").read_text())["results"]
    ls = []
    choices = [
        (8, "Both agree, both wrong"),
        (4, "Wrong dot"),
        (5, "Wrong limit"),
        (6, "Wrong caption"),
        (9, "Two distinct witnesses"),
        (10, "Unreadable mark"),
        (12, "No text"),
        (1, "Clean control"),
    ]
    with fitz.open(here / "examples/transfer/charts.pdf") as doc:
        for pg, title in choices:
            row = result[pg - 1]
            rule = ix[row["decision"]]["rule"]
            img = doc[pg - 1].get_pixmap(matrix=fitz.Matrix(1.5, 1.5), alpha=False)
            png = img.tobytes("png")
            cite = json.loads(
                (here / "evidence/receipts" / (rule + ".cite.json")).read_text()
            )
            ls.append(
                {
                    "label": title,
                    "audit": row,
                    "rule": rule,
                    "bundle": cite["bundleSha256"],
                    "image": "data:image/png;base64,"
                    + base64.b64encode(png).decode("ascii"),
                }
            )
    page = """<!doctype html><html lang="en"><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>Interval Witness · Evidence reader</title><style>__IW_CSS__</style>
    <main><header><div class="eyebrow">Calibration lab / proof sheet 01</div><h1>Interval Witness</h1><p>A plot and its selectable caption can agree and still exclude the wrong number. Compare a real rendered PDF page against its authored interval. Each repair links to a locally verifiable Knolo rule.</p></header>
    <nav id="choices" aria-label="Choose an evidence example"></nav><article><figure><img id="img" alt=""><figcaption id="pnum"></figcaption></figure><section aria-live="polite"><div class="idx" id="action"></div><h2 id="title"></h2><dl><dt>Source</dt><dd id="source"></dd><dt>Printed ink</dt><dd id="ink"></dd><dt>Selectable text</dt><dd id="cap"></dd><dt>Repair rule</dt><dd id="rule"></dd><dt>Receipt digest</dt><dd id="pfx"></dd></dl><p class="w" id="witness"></p></section></article>
    <div class="meta"><span><strong>144/144</strong><small>transfer actions correct</small></span><span><strong>12</strong><small>coherent wrong exports missed by an agreement-only gate</small></span><span><strong>6</strong><small>verified repair-rule receipts</small></span></div>
    <p class="foot">Fixed-template synthetic fixtures, not measured accuracy on arbitrary PDFs. Each receipt authenticates a rule retrieval, not the mathematical reading, an accessibility claim, or a competition score. For all inputs and executable checks see the <a href="README.md">README</a>.</p></main>
    <script id="payload" type="application/json">__IW_DATA__</script><script>__IW_JS__</script></html>"""
    return (
        page.replace("__IW_CSS__", STYLE)
        .replace(
            "__IW_DATA__", json.dumps(ls, separators=(",", ":")).replace("<", "\\u003c")
        )
        .replace("__IW_JS__", SCRIPT)
    )


if __name__ == "__main__":
    root = Path(__file__).resolve().parent
    (root / "demo.html").write_text(make(root))
