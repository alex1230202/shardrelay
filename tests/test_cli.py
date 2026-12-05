import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest


class OfflineCLI(unittest.TestCase):
    def test_same_burst_success_only_for_wider_order(self):
        with tempfile.TemporaryDirectory() as root:
            p=Path(root)
            raw=bytes(range(256))*200
            (p/'example.bin').write_bytes(raw)
            def cli(*a):
                return subprocess.run([sys.executable,"-m","shardrelay.lab",*map(str,a)],capture_output=True,
                                      env={**os.environ,"OPENBLAS_NUM_THREADS":"1"},text=True)
            for width,r in [(1,3),(4,0)]:
                folder=p/str(width)
                a=cli("pack",p/'example.bin',folder,"--interleave",width)
                self.assertEqual(a.returncode,0,a.stderr)
                capture=p/f"lost-{width}.sr"
                m=folder/"manifest.json"
                a=cli("drop-burst",m,folder/"capture.sr",capture,"--start",1,"--count",8)
                self.assertEqual(a.returncode,0,a.stderr)
                dest=p/f"restored-{width}.bin"
                a=cli("recover",m,capture,dest)
                self.assertEqual(a.returncode,r,a.stderr)
                if r: self.assertFalse(dest.exists())
                else: self.assertEqual(raw,dest.read_bytes())
