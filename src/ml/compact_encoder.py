"""Compact encoder payload and uncertainty reporting for advisory decisions."""
import io
import struct
import json
import numpy as np


def pack(weights):
    meta, chunks = [], []
    for name, value in sorted(weights.items()):
        scale = float(np.max(np.abs(value))) / 32767 or 1.
        meta.append((name, value.shape, scale))
        chunks.append(np.rint(value/scale).clip(-32767,32767).astype('<i2').tobytes())
    header = json.dumps(meta).encode()
    return struct.pack('<I',len(header))+header+b''.join(chunks)


def unpack(payload):
    stream = io.BytesIO(payload)
    size, = struct.unpack('<I',stream.read(4))
    result = {}
    for name, shape, scale in json.loads(stream.read(size)):
        result[name] = np.frombuffer(stream.read(2*int(np.prod(shape))),dtype='<i2').reshape(shape)*scale
    return result


def diagnosis(alarm, sample):
    if sample['received'] or sample['alive'] or sample.get('confirmed'):
        return 'reachable'
    if alarm and sample['replies'] >= 2:
        return 'suspected crash'
    return 'uncertain'


def pack_exact(weights):
    """Group corresponding float bytes before lossless compression."""
    import zlib
    meta, chunks = [], []
    for name,value in sorted(weights.items()):
        array = np.ascontiguousarray(value,dtype='<f8')
        meta.append((name,array.shape))
        chunks.append(array.view(np.uint8).reshape(-1,8).T.tobytes())
    header = json.dumps(meta).encode()
    return zlib.compress(struct.pack('<I',len(header))+header+b''.join(chunks))


def unpack_exact(payload, *, max_bytes=None):
    import zlib
    if max_bytes is None:
        decoded = zlib.decompress(payload)
    else:
        inflater = zlib.decompressobj()
        decoded = inflater.decompress(payload, max_bytes + 1)
        if len(decoded) > max_bytes or not inflater.eof or inflater.unused_data:
            raise ValueError("invalid or oversized encoder")
    stream = io.BytesIO(decoded)
    size, = struct.unpack('<I',stream.read(4))
    result = {}
    for name,shape in json.loads(stream.read(size)):
        raw = np.frombuffer(stream.read(8*int(np.prod(shape))),np.uint8)
        result[name] = raw.reshape(8,-1).T.copy().view('<f8').reshape(shape)
    if stream.read(1):
        raise ValueError("unexpected extra encoder data")
    return result
