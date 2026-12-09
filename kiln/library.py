from weakref import WeakValueDictionary


class PageLibrary:
    """管理页文件只读句柄的取用与换页留存。

    活页句柄在库中强引用；被整理替换的旧页句柄移入弱引用留存区。
    只有已经读过该旧页、自身持有强引用的读点才能让旧 inode 继续存活；
    没有任何读点读过的旧页在换页后即可回收，其已删 inode 不再计入
    文件逻辑长度。
    """

    def __init__(self):
        self.live = {}
        self._active = {}
        self.retained = WeakValueDictionary()

    def add(self, number, sequence, blob):
        self.live[number] = (sequence, blob)
        self._active[number] = blob

    def replace(self, number, sequence, blob):
        previous = self.live.pop(number, None)
        self._active.pop(number, None)
        if previous is not None:
            old_sequence, old_blob = previous
            self.retained[(number, old_sequence)] = old_blob
        self.live[number] = (sequence, blob)
        self._active[number] = blob

    def acquire(self, number, sequence):
        entry = self.live.get(number)
        if entry is not None and entry[0] == sequence:
            return entry[1]
        return self.retained.get((number, sequence))

    def clear(self):
        for blob in self._active.values():
            blob.close()
        self.live.clear()
        self._active.clear()
        self.retained.clear()
