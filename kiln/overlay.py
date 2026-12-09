from dataclasses import dataclass

from .keys import page_number


@dataclass(frozen=True)
class Version:
    sequence: int
    cell: object


def page_cells(pages, versions, number):
    base = pages.get(number)
    result = dict(base.cells) if base is not None else {}
    result.update((key, version.cell) for key, version in versions.items() if page_number(key) == number)
    return result


def range_cells(pages, versions, low, high):
    if low == high:
        return {}
    first = page_number(low)
    last = page_number(high - 1)
    result = {}
    for number, page in pages.items():
        if first <= number <= last:
            result.update((key, cell) for key, cell in page.cells.items() if low <= key < high)
    result.update((key, version.cell) for key, version in versions.items() if low <= key < high)
    return result
