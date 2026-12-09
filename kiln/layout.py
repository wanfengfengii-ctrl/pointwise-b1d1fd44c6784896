import re

_PAGE = re.compile(r'page-(\d{8})\.bin\Z')
_WAL = re.compile(r'wal-(\d{20})\.bin\Z')


class Layout:
    def __init__(self, root):
        self.root = root

    def page(self, number):
        return self.root / f'page-{number:08d}.bin'

    def staging(self, number, tag):
        return self.root / f'staging-page-{number:08d}-{tag}.bin'

    def wal(self, sequence):
        return self.root / f'wal-{sequence:020d}.bin'

    def incoming(self, name):
        return self.root / f'incoming-{name}.bin'

    def pages(self):
        return self._numbered(_PAGE)

    def journals(self):
        return self._numbered(_WAL)

    def unfinished(self):
        # 未确认收件与整理中途残留的暂存页都不能在重开后生效。
        names = ('incoming-', 'staging-page-')
        return tuple(
            path
            for path in self.root.iterdir()
            if path.is_file() and path.name.startswith(names)
        )

    def _numbered(self, pattern):
        result = []
        for path in self.root.iterdir():
            match = pattern.fullmatch(path.name)
            if match:
                result.append((int(match[1]), path))
        return sorted(result)
