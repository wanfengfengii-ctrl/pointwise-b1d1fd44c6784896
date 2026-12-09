from .batch import Batch, check_name
from .overlay import Version


class Ingest:
    def __init__(self, files, layout, state, versions):
        self.files = files
        self.layout = layout
        self.state = state
        self.versions = versions
        self.incoming = {}

    def begin(self, name):
        check_name(name)
        if name in self.incoming:
            raise ValueError('batch already open')
        self.incoming[name] = Batch(self.files, self.layout.incoming(name))

    def batch(self, name):
        check_name(name)
        try:
            return self.incoming[name]
        except KeyError as exc:
            raise ValueError('unknown batch') from exc

    def confirm(self, name):
        batch = self.batch(name)
        sequence = self.state.sequence + 1
        entry = batch.confirm(sequence, self.layout.wal(sequence))
        self.state.confirmed(entry)
        # 只发布本批已确认的格子；其他仍待确认的收件绝不能提前可见。
        self.versions.update(
            (key, Version(sequence, cell)) for key, cell in entry.cells.items()
        )
        del self.incoming[name]
        return sequence

    def cancel(self, name):
        batch = self.batch(name)
        batch.cancel()
        del self.incoming[name]

    def advance(self, sequence):
        self.versions = {key: value for key, value in self.versions.items() if value.sequence > sequence}

    def close(self):
        for name in tuple(self.incoming):
            self.cancel(name)
        self.versions.clear()
