from threading import Lock, RLock

from . import checkpoint
from .files import Files
from .ingest import Ingest
from .keys import KEY_LIMIT, check_range
from .layout import Layout
from .overlay import range_cells
from .recovery import open_state
from .snapshot import Snapshot


class Store:
    def __init__(self, root, after_prefix=None):
        self.files = Files(root)
        self.layout = Layout(self.files.root)
        self.lock = RLock()
        self.compaction_lock = Lock()
        self.after_prefix = after_prefix
        self.state, versions = open_state(self.files, self.layout)
        self.ingest = Ingest(self.files, self.layout, self.state, versions)

    def begin(self, name):
        with self.lock:
            self.ingest.begin(name)

    def append(self, name, key, data):
        with self.lock:
            self.ingest.batch(name).append(key, data)

    def confirm(self, name):
        with self.lock:
            return self.ingest.confirm(name)

    def cancel(self, name):
        with self.lock:
            self.ingest.cancel(name)

    def snapshot(self, low=0, high=KEY_LIMIT):
        check_range(low, high)
        with self.lock:
            # 冻结开点时的覆盖版本：后续确认/整理不改变本读点所见。
            versions = dict(self.ingest.versions)
            entries = range_cells(self.state.pages, versions, low, high)
            return Snapshot(entries, versions, self.state.library)

    def compact(self):
        checkpoint.run(self)

    def close(self):
        with self.compaction_lock, self.lock:
            self.ingest.close()
            self.state.journals.clear()
            self.state.pages.clear()
            self.state.library.clear()

    def __enter__(self):
        return self

    def __exit__(self, *exc):
        self.close()
