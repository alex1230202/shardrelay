"""Run the real, pinned Java reference, not a second copy of our implementation."""
import argparse
from hashlib import sha256
import json
from pathlib import Path
import random
import struct
import subprocess
import sys
import tempfile

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT))
from shardrelay.codec import encode,recover
PIN="d3c481dc69471e0c47ff6f67f33d53bde941675e"
LAYOUTS=[(1,1,1),(3,2,64),(5,3,155),(8,4,512),(12,6,1024),(32,10,97)]


def main():
    a=argparse.ArgumentParser()
    a.add_argument('checkout',type=Path)
    a.add_argument('result',type=Path)
    args=a.parse_args()
    def run(*cmd):return subprocess.run(cmd,check=True,capture_output=True).stdout
    root=args.checkout.resolve()
    head=run('git','-C',str(root),'rev-parse','HEAD').decode().strip()
    if head!=PIN:raise SystemExit('checkout must be exactly '+PIN)
    if run('git','-C',str(root),'status','--porcelain','--','src/main/java'):
        raise SystemExit('upstream source checkout must be clean')
    rng=random.Random(975301)
    source=bytearray(struct.pack(">I",12*len(LAYOUTS)))
    parity=bytearray();recovered=bytearray();expected=bytearray()
    for k,m,L in LAYOUTS:
        for trial in range(12):
            orig=[rng.randbytes(L) for _ in range(k)]
            shards=encode(orig,m)
            loss=set(rng.sample(range(k+m),m))
            if all(i>=k for i in loss):
                loss.remove(min(loss));loss.add(trial%k)
            keep=bytes(i not in loss for i in range(k+m))
            restored=recover([shards[i] if keep[i] else None for i in range(k+m)],k,m)
            if restored!=orig:raise AssertionError('our decoder failed its known truth')
            source+=struct.pack(">BBH",k,m,L)+b"".join(orig)+keep
            par=b"".join(shards[k:]);data=b"".join(restored)
            expected+=par+data;parity+=par;recovered+=data
    with tempfile.TemporaryDirectory() as tmp:
        tmp=Path(tmp);classes=tmp/'classes';classes.mkdir()
        (tmp/'in.bin').write_bytes(source)
        run('java',str(ROOT/'tools/CompileReference.java'),str(root/'src/main/java'),str(ROOT/'tools/ComparePeer.java'),str(classes))
        run('java','-cp',str(classes),'ComparePeer',str(tmp/'in.bin'),str(tmp/'out.bin'))
        actual=(tmp/'out.bin').read_bytes()
    if expected!=actual:raise AssertionError("Python and executed Java reference differ")
    report=dict(upstream="Backblaze/JavaReedSolomon",commit=PIN,cases=12*len(LAYOUTS),
                layouts=[dict(data=k,parity=m,shard_bytes=L) for k,m,L in LAYOUTS],
                parity_bytes=len(parity),recovered_bytes=len(recovered),
                java_output_sha256=sha256(actual).hexdigest(),python_output_sha256=sha256(expected).hexdigest(),
                byte_exact=True)
    args.result.parent.mkdir(parents=True,exist_ok=True)
    args.result.write_text(json.dumps(report,indent=2)+'\n')
    print('PASS exact independently encoded parity and decoded payload',report['cases'],'cases')


if __name__=="__main__": main()
