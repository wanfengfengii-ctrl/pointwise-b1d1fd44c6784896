from .counts import outside


def review(point, low, high):
    for key, raw in point.rows():
        yield key, outside(raw, low, high)
