from dataclasses import dataclass

from .cells import Cell
from .record import CRC, HEADER, ITEM, WAL_MAGIC
from .sealed import checksum, load


@dataclass(frozen=True)
class Journal:
    sequence: int
    cells: dict


def start(files, name):
    blob = files.open(name, 'x+b')
    blob.write_at(0, HEADER.pack(WAL_MAGIC, 0))
    return blob


def append(blob, key, data):
    position = blob.stat().st_size
    blob.write_at(position, ITEM.pack(key, len(data)))
    offset = position + ITEM.size
    blob.write_at(offset, data)
    return Cell(blob, offset, len(data))


def confirm(files, source, target, blob, sequence):
    end = blob.stat().st_size
    blob.write_at(0, HEADER.pack(WAL_MAGIC, sequence))
    blob.write_at(end, CRC.pack(checksum(blob, end)))
    blob.sync()
    files.move(source, target)
    files.sync_directory()


def read(files, path, sequence):
    blob = files.open(path)
    try:
        actual, cells = load(blob, WAL_MAGIC)
        if actual != sequence or not cells:
            raise ValueError('invalid confirmed journal')
        return Journal(sequence, cells)
    except BaseException:
        blob.close()
        raise
