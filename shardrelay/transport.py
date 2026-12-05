"""Bounded offline packet format with shard CRC and whole-object integrity."""
from dataclasses import dataclass
from hashlib import sha256
import struct
import zlib

from .codec import encode,recover,parameters

MAGIC=b"SR01"
HEAD=struct.Struct(">4s8sIB")
CRC=struct.Struct(">I")
MAX_OBJECT=16*1024*1024


@dataclass(frozen=True)
class Manifest:
    k:int
    m:int
    shard_bytes:int
    object_bytes:int
    sha256_hex:str

    def __post_init__(self):
        parameters(self.k,self.m)
        if type(self.shard_bytes) is not int or not 64<=self.shard_bytes<=4096:
            raise ValueError("shard_bytes must be 64..4096")
        if type(self.object_bytes) is not int or not 0<=self.object_bytes<=MAX_OBJECT:
            raise ValueError("object size outside supported range")
        if not isinstance(self.sha256_hex,str) or len(self.sha256_hex)!=64 or any(c not in "0123456789abcdef" for c in self.sha256_hex):
            raise ValueError("expected lowercase SHA-256")
        if self.block_count>4096:
            raise ValueError("too many blocks")
        if self.block_count*(self.k+self.m)*self.record_bytes>64*1024*1024:
            raise ValueError("capture exceeds 64 MiB budget")

    @property
    def tag(self):
        # Demux identifier, not authentication.
        return bytes.fromhex(self.sha256_hex[:16])

    @property
    def block_count(self):
        n=self.k*self.shard_bytes
        return (self.object_bytes+n-1)//n

    @property
    def record_bytes(self):
        return HEAD.size+self.shard_bytes+CRC.size


def fragment(blob,k=8,m=4,shard_bytes=512):
    if not isinstance(blob,bytes) or len(blob)>MAX_OBJECT:raise ValueError("input too large or invalid")
    layout=Manifest(k,m,shard_bytes,len(blob),sha256(blob).hexdigest())
    blocks=[]
    step=k*shard_bytes
    for block_id,start in enumerate(range(0,len(blob),step)):
        x=blob[start:start+step].ljust(step,b"\x00")
        content=[x[j:j+shard_bytes] for j in range(0,step,shard_bytes)]
        shards=[]
        for seq,payload in enumerate(encode(content,m)):
            data=HEAD.pack(MAGIC,layout.tag,block_id,seq)+payload
            shards.append(data+CRC.pack(zlib.crc32(data)))
        blocks.append(shards)
    return layout,blocks


def order(blocks,width):
    if type(width) is not int or not 1<=width<=32:
        raise ValueError("interleave width must be 1..32")
    # Within each group, take shard j from each block before shard j+1.
    for pos in range(0,len(blocks),width):
        yield from (packet for col in zip(*blocks[pos:pos+width]) for packet in col)


def assemble(packets,layout):
    buf=[{} for _ in range(layout.block_count)]
    rejected=duplicates=0
    for packet in packets:
        if len(packet)!=layout.record_bytes or zlib.crc32(packet[:-4])!=CRC.unpack(packet[-4:])[0]:
            rejected+=1;continue
        magic,tag,block,seq=HEAD.unpack_from(packet)
        if magic!=MAGIC or tag!=layout.tag or block>=len(buf) or seq>=layout.k+layout.m:
            rejected+=1;continue
        payload=packet[HEAD.size:-4]
        if seq in buf[block]:
            if buf[block][seq]!=payload:
                return None,dict(rejected=rejected,duplicates=duplicates,reason="conflicting_valid_duplicate",blocks_failed=None)
            duplicates+=1;continue
        buf[block][seq]=payload
    failed=[i for i,b in enumerate(buf) if len(b)<layout.k]
    note=dict(rejected=rejected,duplicates=duplicates,blocks_failed=len(failed),reason="erasure_budget_exceeded" if failed else "ok")
    if failed:return None,note
    raw=bytearray()
    for block in buf:
        raw.extend(b"".join(recover([block.get(j) for j in range(layout.k+layout.m)],layout.k,layout.m)))
    data=bytes(raw[:layout.object_bytes])
    if sha256(data).hexdigest()!=layout.sha256_hex:
        note["reason"]="object_sha256_mismatch"
        return None,note
    return data,note
