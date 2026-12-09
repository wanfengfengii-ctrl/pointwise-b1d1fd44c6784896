import os
from dataclasses import dataclass

from .keys import page_number
from .record import PAGE_MAGIC
from .sealed import load, packet


@dataclass(frozen=True)
class Page:
    sequence: int
    cells: dict


@dataclass(frozen=True)
class PageSource:
    """页格子的惰性来源：只记录页号与页序号，读取时才向句柄库取句柄。

    读点首次读到某页时获取句柄并自行强引用，从而保证同一读点可从头再读、
    且字节始终为该页序号对应的内容；未读过的页不会被读点钉住，
    整理换页后旧 inode 可立即回收。
    """

    library: object
    number: int
    sequence: int

    def read_at(self, offset, size):
        blob = self.library.acquire(self.number, self.sequence)
        if blob is None:
            raise ValueError('page generation no longer available')
        return blob.read_at(offset, size)


def open_page(files, library, path, number):
    blob = files.open(path)
    sequence, cells = load(blob, PAGE_MAGIC)
    if any(page_number(key) != number for key in cells):
        blob.close()
        raise ValueError('cell outside its page')
    library.add(number, sequence, blob)
    source = PageSource(library, number, sequence)
    return Page(sequence, {key: cell.with_source(source) for key, cell in cells.items()})


def rewrite(files, layout, path, number, sequence, cells, after_prefix, library):
    """把整页写到暂存文件，同步后再原子替换正式页。

    任何阶段强停都不会在正式页路径上留下半写数据：暂存文件由
    下一次开库时的恢复流程清理，正式页始终保持上一次完整状态。
    """
    tag = f'{os.getpid()}-{id(cells)}'
    staging = layout.staging(number, tag)
    data = packet(PAGE_MAGIC, sequence, cells)
    midpoint = len(data) // 2
    with files.open(staging, 'x+b') as blob, memoryview(data) as raw:
        blob.write_at(0, raw[:midpoint])
        blob.sync()
        if after_prefix is not None:
            after_prefix(number, midpoint)
        blob.write_at(midpoint, raw[midpoint:])
        blob.truncate(len(raw))
        blob.sync()
        files.move(staging, path)
    new_page = open_page(files, library, path, number)
    # 旧页句柄移入弱留存区：仍被既有读点强引用的可继续读，其余立即可回收。
    library.replace(number, sequence, library.live[number][1])
    return new_page
