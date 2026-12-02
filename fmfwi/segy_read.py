"""Minimal SEG-Y reader for 2-D model files (one trace per x position): returns an array [n_traces, n_samples].

Handles IBM-float (format 1) and IEEE-float (format 5) data, big-endian as in the SEG-Y standard.
"""
import struct
import numpy as np


def ibm2ieee(u):
    u = u.astype(np.uint32)
    sign = np.where(u >> 31, -1.0, 1.0)
    expo = ((u >> 24) & 0x7F).astype(np.int32) - 64
    mant = (u & 0x00FFFFFF).astype(np.float64) / float(1 << 24)
    return (sign * mant * np.power(16.0, expo)).astype(np.float32)


def read_segy(path):
    raw = open(path, 'rb').read()
    bh = raw[3200:3600]
    dt_us = struct.unpack('>H', bh[16:18])[0]
    ns = struct.unpack('>H', bh[20:22])[0]
    fmt = struct.unpack('>H', bh[24:26])[0]
    ext = struct.unpack('>h', bh[304:306])[0]                     # number of extended textual headers
    off = 3600 + max(ext, 0) * 3200
    tr_bytes = 240 + 4 * ns
    ntr = (len(raw) - off) // tr_bytes
    assert off + ntr * tr_bytes == len(raw), 'unexpected file size'
    a = np.frombuffer(raw, dtype=np.uint8, count=ntr * tr_bytes, offset=off).reshape(ntr, tr_bytes)[:, 240:]
    words = a.copy().view('>u4').reshape(ntr, ns)
    if fmt == 1:
        data = ibm2ieee(words)
    elif fmt == 5:
        data = words.view('>f4').astype(np.float32)
    else:
        raise ValueError(f'unsupported data format {fmt}')
    return data, dict(dt_us=dt_us, ns=ns, fmt=fmt, ntr=ntr)
