"""Independent systematic erasure codec, GF(256), modulus x^8+x^4+x^3+x^2+1."""
from functools import lru_cache

import numpy as np


def _tables():
    exp=np.empty(510,dtype=np.uint8)
    logs=np.zeros(256,dtype=np.uint16)
    symbol=1
    for i in range(255):
        exp[i]=symbol;logs[symbol]=i
        symbol <<= 1
        if symbol&256:symbol^=0x11d
    exp[255:]=exp[:255]
    times=exp[logs[:,None]+logs[None,:]]
    times[0,:]=0;times[:,0]=0
    inv=np.zeros(256,dtype=np.uint8);inv[1:]=exp[255-logs[1:]]
    times.setflags(write=False);inv.setflags(write=False)
    return times,inv


MUL,INV=_tables()


def parameters(k,m):
    if type(k) is not int or type(m) is not int or not 1<=k<=64 or not 1<=m<=32 or k+m>96:
        raise ValueError("supported layout: 1..64 data shards, 1..32 parity shards, <=96 total")


def inverse(a):
    m=np.asarray(a,dtype=np.uint8)
    if m.ndim!=2 or m.shape[0]!=m.shape[1]:
        raise ValueError("inverse needs square matrix")
    n=len(m)
    t=np.concatenate((m,np.eye(n,dtype=np.uint8)),axis=1)
    for col in range(n):
        piv=np.flatnonzero(t[col:,col])
        if not len(piv):
            raise ValueError("singular GF(256) matrix")
        p=col+int(piv[0])
        t[[p,col]]=t[[col,p]]
        t[col]=MUL[INV[t[col,col]],t[col]]
        weights=t[:,col].copy();weights[col]=0
        t^=MUL[weights[:,None],t[col]]
    return t[:,n:]


def combine(weights,data):
    if weights.ndim!=2 or data.ndim!=2 or weights.shape[1]!=data.shape[0]:
        raise ValueError("matrix dimensions")
    # Work by input row, to avoid a parity × data × shard-size allocation.
    out=np.zeros((weights.shape[0],data.shape[1]),np.uint8)
    for j in range(weights.shape[1]):
        out^=MUL[weights[:,j,None],data[j]]
    return out


@lru_cache(maxsize=32)
def generator(k,m):
    parameters(k,m)
    v=np.ones((k+m,k),dtype=np.uint8)
    points=np.arange(k+m,dtype=np.uint8)
    for j in range(1,k):
        v[:,j]=MUL[v[:,j-1],points]
    w=combine(v,inverse(v[:k]))
    w.setflags(write=False)
    return w


@lru_cache(maxsize=512)
def _recover_rows(k,m,selected):
    w=inverse(generator(k,m)[list(selected)])
    w.setflags(write=False)
    return w


def encode(data,m):
    k=len(data);parameters(k,m)
    if not all(isinstance(x,bytes) and len(x)==len(data[0]) and 0<len(x)<=16384 for x in data):
        raise ValueError("uniform nonempty bytes shards required")
    y=np.frombuffer(b"".join(data),dtype=np.uint8).reshape(k,-1)
    extra=combine(generator(k,m)[k:],y)
    return list(data)+[r.tobytes() for r in extra]


def recover(shards,k,m):
    parameters(k,m)
    if len(shards)!=k+m or any(x is not None and not isinstance(x,bytes) for x in shards):
        raise ValueError("invalid erasure list")
    have=tuple(i for i,x in enumerate(shards) if x is not None)
    if len(have)<k:
        raise ValueError("not enough shards")
    size=len(shards[have[0]])
    if not 0<size<=16384 or any(len(shards[i])!=size for i in have):
        raise ValueError("inconsistent shard lengths")
    if all(x is not None for x in shards[:k]):
        return list(shards[:k])
    selected=have[:k]
    y=np.frombuffer(b"".join(shards[i] for i in selected),dtype=np.uint8).reshape(k,-1)
    rows=_recover_rows(k,m,selected)
    missing=[i for i,x in enumerate(shards[:k]) if x is None]
    fixed=combine(rows[missing],y)
    out=list(shards[:k])
    for i,x in zip(missing,fixed):out[i]=x.tobytes()
    return out
