class Snapshot:
    def __init__(self, cells):
        self._rows = sorted(cells.items())

    def rows(self):
        if self._rows is None:
            raise ValueError('read point closed')
        for key, cell in self._rows:
            yield key, cell.read()

    def close(self):
        self._rows = None

    def __enter__(self):
        return self

    def __exit__(self, *exc):
        self.close()
