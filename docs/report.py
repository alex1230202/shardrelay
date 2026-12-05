import html
import json
from pathlib import Path
import sys

src,out=map(Path,sys.argv[1:])
s=json.loads(src.read_text(encoding='utf-8'))
names={"iid_8pct":"独立均匀丢包 · p=8%","burst8":"一段连续 8 包","paired_burst8":"两段各连续 8 包","burst20":"一段连续 20 包"}
widths=[1,2,4]
def summary(case,w):
    return next(r for r in s['results'] if r['scenario']==case and r['width']==w)
rows=[]
for case,label in names.items():
    r=[summary(case,w) for w in widths]
    nums=[f"{a['exact']}/{a['trials']}" for a in r]
    rows.append("<tr>"+"".join(f"<td>{html.escape(v)}</td>" for v in [label]+nums)+"</tr>")
bands=[]
for i,case in enumerate(names):
    y=45+66*i
    bands.append(f'<text x="8" y="{y+12}">{names[case]}</text>')
    for j,w in enumerate(widths):
        r=summary(case,w);ratio=r["exact"]/r["trials"];color=["#ffb386","#dbc083","#9be8bd"][j]
        bands.append(f'<rect x="218" y="{y+j*14}" width="426" height="9" rx="3" fill="#31464e"/>'
                     f'<rect x="218" y="{y+j*14}" width="{426*ratio:.2f}" height="9" rx="3" fill="{color}"/>')
tpl=Path(__file__).with_name('template.html').read_text(encoding="utf-8")
raw=summary("burst8",1);interleaved=summary("burst8",4);bad=summary("burst20",4)
for key,val in {"ROWS":"".join(rows),"PLOT":"".join(bands),"RAW8":f"{raw['exact']}/{raw['trials']}",
                "INT8":f"{interleaved['exact']}/{interleaved['trials']}","TRIALS":str(raw["trials"]),
                "FAIL20":f"{bad['trials']-bad['exact']}/{bad['trials']}"}.items():
    tpl=tpl.replace("%%"+key+"%%",val)
out.write_text(tpl,encoding="utf-8")
