from .keys import page_number
from .overlay import page_cells
from .page import rewrite


def run(store):
    with store.compaction_lock:
        with store.lock:
            state = store.state
            versions = store.ingest.versions
            cut = state.sequence
            dirty = sorted({page_number(key) for key in versions})
            inputs = [(number, page_cells(state.pages, versions, number)) for number in dirty]
        written = {}
        for number, cells in inputs:
            path = store.layout.page(number)
            written[number] = rewrite(store.files, path, number, cut, cells, store.after_prefix)
        store.files.sync_directory()
        with store.lock:
            state.pages.update(written)
            store.ingest.advance(cut)
            for sequence in state.retired(cut):
                store.files.remove(store.layout.wal(sequence))
                del state.journals[sequence]
            store.files.sync_directory()
