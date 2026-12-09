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
            written[number] = rewrite(
                store.files,
                store.layout,
                path,
                number,
                cut,
                cells,
                store.after_prefix,
                store.state.library,
            )
        store.files.sync_directory()
        with store.lock:
            state.pages.update(written)
            store.ingest.advance(cut)
            # 只有同时满足以下条件的 WAL 才能回收：
            # 1) 序号不晚于本次整理切点；
            # 2) 它涉及的每个页都已在本次整理中写出（页内已含其全部格子）；
            # 3) 内存版本里已不存在该 WAL 的任何格子。
            # 尚未被任何页吸收的 WAL（例如整理期间未确认、放行后才确认的批）
            # 必须原样保留，避免页副本与 WAL 双份并存推高空间峰值。
            live_sequences = {version.sequence for version in store.ingest.versions.values()}
            written_pages = set(written)
            for sequence in state.retired(cut):
                entry = state.journals[sequence]
                touched = {page_number(key) for key in entry.cells}
                if sequence in live_sequences or not touched <= written_pages:
                    continue
                store.files.remove(store.layout.wal(sequence))
                del state.journals[sequence]
            store.files.sync_directory()
