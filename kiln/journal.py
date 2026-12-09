from dataclasses import dataclass

from .cells import Cell
from .record import CRC, HEADER, ITEM, WAL_MAGIC
from .sealed import checksum, load


@dataclass(frozen=True)
class Journal:
    sequence: int
    cells: dict


@dataclass(frozen=True)
class JournalSource:
    """WAL 格子的惰性只读来源：按路径按需打开，不长期占用句柄。"""

    files: object
    path: object

    def read_at(self, offset, size):
        with self.files.open(self.path) as blob:
            return blob.read_at(offset, size)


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
        journal_source = JournalSource(files, path)
        return Journal(
            sequence,
            {key: cell.with_source(journal_source) for key, cell in cells.items()},
        )
    finally:
        blob.close()
