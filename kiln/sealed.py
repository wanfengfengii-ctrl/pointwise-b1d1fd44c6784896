import zlib

from .cells import Cell
from .counts import MAX_RAW
from .record import CRC, HEADER, IO_CHUNK, ITEM


def checksum(blob, length):
    value = 0
    for offset in range(0, length, IO_CHUNK):
        raw = blob.read_at(offset, min(IO_CHUNK, length - offset))
        value = zlib.crc32(raw, value)
    return value


def load(blob, expected_magic):
    end = blob.stat().st_size - CRC.size
    if end < HEADER.size:
        raise ValueError('short sealed object')
    magic, sequence = HEADER.unpack(blob.read_at(0, HEADER.size))
    if magic != expected_magic:
        raise ValueError('incorrect sealed object type')
    (expected_crc,) = CRC.unpack(blob.read_at(end, CRC.size))
    if checksum(blob, end) != expected_crc:
        raise ValueError('sealed object checksum mismatch')
    cells = {}
    cursor = HEADER.size
    while cursor < end:
        if end - cursor < ITEM.size:
            raise ValueError('short cell header')
        key, size = ITEM.unpack(blob.read_at(cursor, ITEM.size))
        cursor += ITEM.size
        if key in cells or size > MAX_RAW or size % 2 or cursor + size > end:
            raise ValueError('invalid cell extent')
        cells[key] = Cell(blob, cursor, size)
        cursor += size
    return sequence, cells


def packet(magic, sequence, cells):
    size = HEADER.size + sum(ITEM.size + cell.size for cell in cells.values()) + CRC.size
    data = bytearray(size)
    HEADER.pack_into(data, 0, magic, sequence)
    cursor = HEADER.size
    for key, cell in sorted(cells.items()):
        ITEM.pack_into(data, cursor, key, cell.size)
        cursor += ITEM.size
        data[cursor:cursor + cell.size] = cell.read()
        cursor += cell.size
    with memoryview(data) as view:
        CRC.pack_into(data, cursor, zlib.crc32(view[:cursor]))
    return data
