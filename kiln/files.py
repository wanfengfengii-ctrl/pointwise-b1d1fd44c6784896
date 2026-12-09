import os
from pathlib import Path
from threading import RLock
from weakref import WeakSet, ref

from .blob import Blob


class Files:
    def __init__(self, root):
        self.root = Path(root)
        self.root.mkdir(parents=True, exist_ok=True)
        self._handles = WeakSet()
        self._lock = RLock()
        self.observer = None

    def changed(self):
        if self.observer is not None:
            self.observer()

    def open(self, path, mode='rb'):
        owner = ref(self)

        def changed():
            files = owner()
            if files is not None:
                files.changed()

        with self._lock:
            blob = Blob(path.open(mode, buffering=0), changed)
            self._handles.add(blob)
        if mode != 'rb':
            self.changed()
        return blob

    def update(self, path):
        try:
            return self.open(path, 'r+b')
        except FileNotFoundError:
            return self.open(path, 'x+b')

    def move(self, source, target):
        os.replace(source, target)
        self.changed()

    def remove(self, path):
        path.unlink(missing_ok=True)
        self.changed()

    def sync_directory(self):
        fd = os.open(self.root, os.O_RDONLY)
        try:
            os.fsync(fd)
        finally:
            os.close(fd)

    def handles(self):
        with self._lock:
            return tuple(self._handles)
