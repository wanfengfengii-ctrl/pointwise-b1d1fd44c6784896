from dataclasses import dataclass

from .keys import page_number
from .record import PAGE_MAGIC
from .sealed import load, packet


@dataclass(frozen=True)
class Page:
    sequence: int
    cells: dict


@dataclass(frozen=True)
class PagePath:
    files: object
    path: object

    def read_at(self, offset, size):
        with self.files.open(self.path) as blob:
            return blob.read_at(offset, size)


def open_page(files, path, number):
    with files.open(path) as blob:
        sequence, cells = load(blob, PAGE_MAGIC)
    if any(page_number(key) != number for key in cells):
        raise ValueError('cell outside its page')
    source = PagePath(files, path)
    return Page(sequence, {key: cell.with_source(source) for key, cell in cells.items()})


def rewrite(files, path, number, sequence, cells, after_prefix):
    data = packet(PAGE_MAGIC, sequence, cells)
    midpoint = len(data) // 2
    with files.update(path) as blob, memoryview(data) as raw:
        blob.write_at(0, raw[:midpoint])
        blob.sync()
        if after_prefix is not None:
            after_prefix(number, midpoint)
        blob.write_at(midpoint, raw[midpoint:])
        blob.truncate(len(raw))
        blob.sync()
    return open_page(files, path, number)
