from dataclasses import replace
from itertools import combinations
import random
import unittest
import zlib
import numpy as np
from shardrelay.codec import MUL,combine,encode,generator,inverse,recover
from shardrelay.transport import CRC,HEAD,Manifest,assemble,fragment,order


class Algebra(unittest.TestCase):
    def test_field_by_shift_reduce(self):
        r=random.Random(109)
        for _ in range(1500):
            x,y=r.randrange(256),r.randrange(256)
            t=0;a=x;b=y
            while b:
                if b&1:t^=a
                b>>=1;a<<=1
                if a&256:a^=285
            self.assertEqual(t,MUL[x,y])

    def test_all_three_missing_positions_recover(self):
        src=[bytes([a]*39) for a in [9,19,203,237,250]]
        packed=encode(src,3)
        for gone in combinations(range(8),3):
            self.assertEqual(recover([p if i not in gone else None for i,p in enumerate(packed)],5,3),src)

    def test_systematic_and_invertible(self):
        for k,m in [(1,1),(4,2),(8,4),(32,16)]:
            self.assertTrue(np.array_equal(generator(k,m)[:k],np.eye(k,dtype=np.uint8)))
            a=generator(k,m)[m:]
            self.assertTrue(np.array_equal(combine(a,inverse(a)),np.eye(k,dtype=np.uint8)))
        with self.assertRaises(ValueError): inverse(np.zeros((3,3),np.uint8))

    def test_insufficient_and_lengths(self):
        with self.assertRaises(ValueError):recover([b"a",None,None],2,1)
        with self.assertRaises(ValueError):recover([b"b",b"ac",None],2,1)


class Wire(unittest.TestCase):
    def setUp(self):
        self.payload=random.Random(51).randbytes(8*8*512-17)
        self.mf,self.blocks=fragment(self.payload)

    def test_same_loss_positions_different_outcome(self):
        for width,want in [(1,None),(4,self.payload)]:
            wire=list(order(self.blocks,width))
            got,count=assemble([x for i,x in enumerate(wire) if not 1<=i<9],self.mf)
            self.assertEqual(got,want)
            self.assertEqual(count["blocks_failed"]==0,width==4)

    def test_crc_erasures_reorder_and_duplicates(self):
        packets=list(order(self.blocks,4))
        a=bytearray(packets[0]);a[HEAD.size]^=4
        packets[0]=bytes(a)
        packets+=packets[1:4];packets.reverse()
        got,n=assemble(packets,self.mf)
        self.assertEqual(got,self.payload)
        self.assertEqual((n["rejected"],n["duplicates"]),(1,3))

    def test_crc_valid_wrong_data_detected_by_object_hash(self):
        wire=list(order(self.blocks,1))
        a=bytearray(wire[0][:-4]);a[HEAD.size]^=4
        wire[0]=bytes(a)+CRC.pack(zlib.crc32(a))
        got,n=assemble(wire,self.mf)
        self.assertIsNone(got)
        self.assertEqual(n["reason"],"object_sha256_mismatch")

    def test_conflicting_valid_duplicate_rejected(self):
        wire=list(order(self.blocks,1))
        a=bytearray(wire[0][:-4]);a[HEAD.size]^=4
        wire.append(bytes(a)+CRC.pack(zlib.crc32(a)))
        got,n=assemble(wire,self.mf)
        self.assertIsNone(got)
        self.assertEqual(n["reason"],"conflicting_valid_duplicate")

    def test_cross_capture_packets_not_accepted(self):
        other,groups=fragment(b'not-this-object')
        self.assertNotEqual(other.tag,self.mf.tag)
        x,n=assemble(list(order(groups,1)),self.mf)
        self.assertIsNone(x);self.assertEqual(n["rejected"],12)

    def test_empty_and_final_ragged_group(self):
        mf,blocks=fragment(b"",3,2,128)
        self.assertEqual(assemble(order(blocks,4),mf)[0],b"")
        x=self.payload[:1599];mf,b=fragment(x,3,2,128)
        self.assertEqual(assemble(order(b,4),mf)[0],x)

    def test_manifest_bounds(self):
        with self.assertRaises(ValueError): Manifest(8,4,512,-1,'0'*64)
        with self.assertRaises(ValueError): replace(self.mf,sha256_hex='x'*64)


if __name__=='__main__':
    unittest.main()
