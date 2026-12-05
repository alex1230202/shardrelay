import argparse
from dataclasses import asdict
import csv
import json
from pathlib import Path
import random

from .transport import Manifest,MAX_OBJECT,assemble,fragment,order


def experiment(out,trials=96):
    if not 1<=trials<=400:raise ValueError("trials must be 1..400")
    out.mkdir(parents=True,exist_ok=True)
    rng=random.Random(713683)
    blob=rng.randbytes(24*8*512-175)
    layout,blocks=fragment(blob)
    modes={w:list(order(blocks,w)) for w in (1,2,4)}
    count=len(modes[1])
    rows=[]
    for case in ("iid_8pct","burst8","paired_burst8","burst20"):
        for trial in range(trials):
            q=random.Random(97823+trial)
            if case=="iid_8pct":
                mask={i for i in range(count) if q.random()<.08}
            else:
                width=20 if case=="burst20" else 8
                times=2 if case=="paired_burst8" else 1
                mask={j for _ in range(times) for start in [q.randrange(count-width+1)] for j in range(start,start+width)}
            for w,packets in modes.items():
                got,d=assemble((p for i,p in enumerate(packets) if i not in mask),layout)
                rows.append((case,trial,w,len(mask),int(got==blob),d['blocks_failed']))
    with (out/"trials.csv").open("w",newline="",encoding="utf-8") as f:
        a=csv.writer(f);a.writerow(["scenario","trial","interleave_width","wire_drops","exact_object","blocks_failed"]);a.writerows(rows)
    summary=[]
    for case in dict.fromkeys(r[0] for r in rows):
        for w in modes:
            ys=[r for r in rows if r[0]==case and r[2]==w]
            summary.append(dict(scenario=case,width=w,trials=len(ys),exact=sum(r[4] for r in ys),
                                mean_drops=sum(r[3] for r in ys)/len(ys),failed_blocks=sum(r[5] for r in ys)))
    payload=dict(layout=asdict(layout),packet_count=count,each_header_bytes=layout.record_bytes-layout.shard_bytes,
                 trial_count=len(rows),seed=97823,results=summary)
    (out/"summary.json").write_text(json.dumps(payload,indent=2)+"\n",encoding="utf-8")
    for r in summary:print(r["scenario"], f"width={r['width']}",f"{r['exact']}/{r['trials']}",flush=True)
    return payload


def _manifest(path):
    if path.stat().st_size>4096:
        raise ValueError("manifest too large")
    return Manifest(**json.loads(path.read_text(encoding="utf-8")))


def _load(path,m):
    size=path.stat().st_size
    if size>64*1024*1024 or size%m.record_bytes:
        raise ValueError("broken capture size/framing")
    with path.open("rb") as f:
        while p:=f.read(m.record_bytes):
            if len(p)!=m.record_bytes:raise ValueError("truncated record")
            yield p


def main():
    p=argparse.ArgumentParser(description="ShardRelay · offline datagram-shaped erasure lab")
    sp=p.add_subparsers(dest="cmd",required=True)
    a=sp.add_parser("pack");a.add_argument("input",type=Path);a.add_argument("directory",type=Path);a.add_argument("--interleave",type=int,default=4)
    a=sp.add_parser("recover");a.add_argument("manifest",type=Path);a.add_argument("capture",type=Path);a.add_argument("output",type=Path)
    a=sp.add_parser("drop-burst");a.add_argument("manifest",type=Path);a.add_argument("capture",type=Path);a.add_argument("output",type=Path)
    a.add_argument("--start",type=int,required=True);a.add_argument("--count",type=int,required=True)
    a=sp.add_parser("bench");a.add_argument("directory",type=Path);a.add_argument("--trials",type=int,default=96)
    w=p.parse_args()
    try:
        if w.cmd=="bench":
            experiment(w.directory,w.trials);return
        if w.cmd=="pack":
            if not 1<=w.interleave<=32 or w.input.stat().st_size>MAX_OBJECT:raise ValueError("layout/input out of range")
            mf,blocks=fragment(w.input.read_bytes())
            w.directory.mkdir()
            (w.directory/"manifest.json").write_text(json.dumps(asdict(mf),indent=2)+"\n")
            with (w.directory/"capture.sr").open("xb") as f:
                for z in order(blocks,w.interleave):f.write(z)
            print(json.dumps(dict(blocks=mf.block_count,record_bytes=mf.record_bytes,interleave=w.interleave)))
            return
        mf=_manifest(w.manifest)
        if w.cmd=="recover":
            data,status=assemble(_load(w.capture,mf),mf)
            print(json.dumps(status))
            if data is None: p.exit(3)
            with w.output.open("xb") as f:f.write(data)
        else:
            count=w.capture.stat().st_size//mf.record_bytes
            if not 0<=w.start<count or not 1<=w.count<=count-w.start:raise ValueError("burst outside capture")
            packets=_load(w.capture,mf)
            first=next(packets)  # validate framing before creating the destination
            with w.output.open("xb") as f:
                if w.start!=0:
                    f.write(first)

                for i,x in enumerate(packets,start=1):
                    if not w.start<=i<w.start+w.count:f.write(x)
    except (ValueError,TypeError,OSError) as exc:
        p.exit(2,f"shardrelay: {exc}\n")

if __name__=="__main__":
    main()
