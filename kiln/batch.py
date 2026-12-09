import re

from . import journal
from .counts import check_raw
from .keys import check_key

_NAME = re.compile(r'[A-Za-z0-9_-]{1,40}\Z')


def check_name(name):
    if not isinstance(name, str) or _NAME.fullmatch(name) is None:
        raise ValueError('invalid batch name')


class Batch:
    def __init__(self, files, path):
        self.files = files
        self.path = path
        self.blob = journal.start(files, path)
        self.cells = {}

    def append(self, key, data):
        check_key(key)
        check_raw(data)
        if key in self.cells:
            raise ValueError('duplicate point within batch')
        self.cells[key] = journal.append(self.blob, key, data)

    def confirm(self, sequence, target):
        if not self.cells:
            raise ValueError('empty batch')
        journal.confirm(self.files, self.path, target, self.blob, sequence)
        self.blob.close()
        source = journal.JournalSource(self.files, target)
        cells = {key: cell.with_source(source) for key, cell in self.cells.items()}
        return journal.Journal(sequence, cells)

    def cancel(self):
        self.blob.close()
        self.files.remove(self.path)
