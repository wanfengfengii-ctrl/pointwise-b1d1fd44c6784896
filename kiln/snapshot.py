class Snapshot:
    """区间读点。

    开点时只固化格子的位置规格与当时的 WAL 版本；页文件句柄在首次读到
    对应页时才获取并由本读点强引用，因此：
      * 读到的始终是开点时的字节（旧页 inode 被本读点保活）；
      * 未读过的页不会被本读点钉住，整理换页后其旧 inode 立即可回收；
      * 同一读点可从头再读，关闭后不能再读。
    """

    def __init__(self, entries, versions, library):
        self._rows = sorted(entries.items())
        self._versions = dict(versions)
        self._library = library
        self._held = {}

    def _materialize(self, entry):
        source = entry.source
        if entry.page:
            blob = self._held.get((source.number, source.sequence))
            if blob is None:
                blob = self._library.acquire(source.number, source.sequence)
                if blob is None:
                    raise ValueError('page generation no longer available')
                self._held[(source.number, source.sequence)] = blob
            return blob.read_at(entry.offset, entry.size)
        return source.read_at(entry.offset, entry.size)

    def rows(self):
        if self._rows is None:
            raise ValueError('read point closed')
        for key, entry in self._rows:
            yield key, self._materialize(entry)

    def close(self):
        self._rows = None
        self._versions = None
        self._held.clear()

    def __enter__(self):
        return self

    def __exit__(self, *exc):
        self.close()
