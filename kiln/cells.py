from dataclasses import dataclass


@dataclass(frozen=True)
class Cell:
    source: object
    offset: int
    size: int

    def read(self):
        return self.source.read_at(self.offset, self.size)

    def with_source(self, source):
        return Cell(source, self.offset, self.size)
