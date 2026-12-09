import re

_PAGE = re.compile(r'page-(\d{8})\.bin\Z')
_WAL = re.compile(r'wal-(\d{20})\.bin\Z')


class Layout:
    def __init__(self, root):
        self.root = root

    def page(self, number):
        return self.root / f'page-{number:08d}.bin'

    def wal(self, sequence):
        return self.root / f'wal-{sequence:020d}.bin'

    def incoming(self, name):
        return self.root / f'incoming-{name}.bin'

    def pages(self):
        return self._numbered(_PAGE)

    def journals(self):
        return self._numbered(_WAL)

    def unfinished(self):
        return tuple(self.root.glob('incoming-*.bin'))

    def _numbered(self, pattern):
        result = []
        for path in self.root.iterdir():
            match = pattern.fullmatch(path.name)
            if match:
                result.append((int(match[1]), path))
        return sorted(result)
