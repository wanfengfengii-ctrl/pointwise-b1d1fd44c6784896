from dataclasses import dataclass

from .keys import page_number


@dataclass(frozen=True)
class Version:
    sequence: int
    cell: object


@dataclass(frozen=True)
class ViewEntry:
    """读点开点时固化的格子位置规格，不持有页文件句柄。"""

    source: object
    offset: int
    size: int
    page: bool = False


def page_cells(pages, versions, number):
    base = pages.get(number)
    result = dict(base.cells) if base is not None else {}
    result.update((key, version.cell) for key, version in versions.items() if page_number(key) == number)
    return result


def range_cells(pages, versions, low, high):
    """生成区间读点的惰性视图。

    页格子只记录 (页源, 偏移, 长度)，句柄在真正读取该页时才获取；
    WAL 格子直接沿用开点时冻结的版本单元格。
    """
    if low == high:
        return {}
    first = page_number(low)
    last = page_number(high - 1)
    result = {}
    for number, page in pages.items():
        if first <= number <= last:
            result.update(
                (key, ViewEntry(cell.source, cell.offset, cell.size, page=True))
                for key, cell in page.cells.items()
                if low <= key < high
            )
    result.update(
        (key, ViewEntry(version.cell.source, version.cell.offset, version.cell.size))
        for key, version in versions.items()
        if low <= key < high
    )
    return result
