from hashlib import shake_256
from itertools import zip_longest
import os
from struct import pack
import zlib

from kiln.inspection import review

MIB = 1024 * 1024
CHUNK = 64 * 1024
LAST_BASE = 2049
A_KEYS = range(64, 832)


def sample(value):
    return pack('<h', value)


def recording(kind, key, size):
    return shake_256(f'kiln-v1/{kind}/{key}'.encode('ascii')).digest(size)


def base_value(key):
    return recording('base', key, CHUNK - (4 if key == LAST_BASE else 0))


def correction(key):
    return recording('A', key, CHUNK - (2 if key == A_KEYS[-1] else 0))


def seed(root, full):
    last = LAST_BASE if full else 2
    for number in range(last // 64 + 1):
        path = root / f'page-{number:08d}.bin'
        with path.open('xb') as stream:
            head = pack('<4sQ', b'KPG1', 1)
            stream.write(head)
            crc = zlib.crc32(head)
            for key in range(number * 64, min(last + 1, (number + 1) * 64)):
                if key < 2:
                    raw = sample(10 if key == 0 else 20)
                else:
                    raw = base_value(key) if full else bytes(128)
                item = pack('<II', key, len(raw))
                stream.write(item)
                stream.write(raw)
                crc = zlib.crc32(raw, zlib.crc32(item, crc))
            stream.write(pack('<I', crc))
            stream.flush()
            os.fsync(stream.fileno())
    fd = os.open(root, os.O_RDONLY)
    try:
        os.fsync(fd)
    finally:
        os.close(fd)


def stage_a(store, full):
    store.begin('A')
    store.append('A', 0, sample(90))
    if full:
        for key in A_KEYS:
            store.append('A', key, correction(key))
    else:
        store.append('A', 64, sample(-9))


def single(store, name, key, raw):
    store.begin(name)
    store.append(name, key, raw)
    return store.confirm(name)


class PairRows:
    def __init__(self, rows):
        self._rows = rows

    def rows(self):
        return iter(self._rows)


def pair(point):
    rows = []
    for key, raw in point.rows():
        if key > 1:
            break
        rows.append((key, raw))
    return {
        'raw': {str(key): raw.hex() for key, raw in rows},
        'outside': sum(count for _, count in review(PairRows(rows), 0, 20)),
    }


def expected_pair(x, y):
    return {
        'raw': {'0': sample(x).hex(), '1': sample(y).hex()},
        'outside': int(not 0 <= x <= 20) + int(not 0 <= y <= 20),
    }


def check_bulk(store, full, applied):
    with store.snapshot(A_KEYS.start, A_KEYS.stop) as point:
        if not full:
            expected = [(64, sample(-9))] if applied else []
            return list(point.rows()) == expected
        value = correction if applied else base_value
        expected = ((key, value(key)) for key in A_KEYS)
        return all(actual == wanted for actual, wanted in zip_longest(point.rows(), expected))
