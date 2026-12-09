from pathlib import Path
from struct import pack
from tempfile import TemporaryDirectory
import unittest
import zlib

from kiln import Store
from kiln.inspection import review


def confirm(store, name, rows):
    store.begin(name)
    for key, raw in rows:
        store.append(name, key, raw)
    return store.confirm(name)


class OriginalRegression(unittest.TestCase):
    def setUp(self):
        self.directory = TemporaryDirectory()
        self.addCleanup(self.directory.cleanup)
        self.root = Path(self.directory.name)

    def test_pending_cancel_and_batch_validation(self):
        with Store(self.root) as store:
            store.begin('pending')
            with self.assertRaises(ValueError):
                store.confirm('pending')
            with self.assertRaises(ValueError):
                store.begin('pending')
            with self.assertRaises(ValueError):
                store.append('pending', 4, b'x')
            store.append('pending', 4, b'\x07\x00')
            with self.assertRaises(ValueError):
                store.append('pending', 4, b'')
            with store.snapshot() as point:
                self.assertEqual(list(point.rows()), [])
            store.cancel('pending')
            self.assertEqual(confirm(store, 'pending', [(4, b'')]), 1)
        with Store(self.root) as reopened, reopened.snapshot() as point:
            self.assertEqual(list(point.rows()), [(4, b'')])

    def test_snapshot_sorting_and_inspection_during_ordinary_writes(self):
        low = pack('<hhh', -4, 0, 20)
        with Store(self.root) as store:
            confirm(store, 'start', [(9, b''), (2, low), (0, b'\x01\x00')])
            with store.snapshot(2, 10) as old:
                confirm(store, 'adjust', [(2, b'\x15\x00'), (3, b'\xff\xff')])
                self.assertEqual(list(old.rows()), [(2, low), (9, b'')])
                self.assertEqual(list(review(old, 0, 20)), [(2, 1), (9, 0)])
                with store.snapshot(2, 10) as current:
                    self.assertEqual(list(review(current, 0, 20)), [(2, 1), (3, 1), (9, 0)])
            with store.snapshot(3, 3) as empty:
                self.assertEqual(list(empty.rows()), [])

    def test_checkpoint_then_replay_and_continue(self):
        with Store(self.root) as store:
            confirm(store, 'first', [(1, b'\x08\x00'), (71, b'\x09\x00')])
            store.compact()
            self.assertEqual(list(self.root.glob('wal-*.bin')), [])
            confirm(store, 'second', [(1, b''), (72, b'\x02\x00')])
        with Store(self.root) as reopened:
            with reopened.snapshot() as point:
                self.assertEqual(list(point.rows()), [(1, b''), (71, b'\x09\x00'), (72, b'\x02\x00')])
            self.assertEqual(confirm(reopened, 'third', [(71, b'\x03\x00')]), 3)
            reopened.compact()
        with Store(self.root) as reopened, reopened.snapshot() as point:
            self.assertEqual(list(point.rows()), [(1, b''), (71, b'\x03\x00'), (72, b'\x02\x00')])

    def test_legacy_page_with_independent_bytes(self):
        body = pack('<4sQIIh', b'KPG1', 7, 5, 2, -2)
        (self.root / 'page-00000000.bin').write_bytes(body + pack('<I', zlib.crc32(body)))
        with Store(self.root) as store:
            with store.snapshot() as point:
                self.assertEqual(list(point.rows()), [(5, b'\xfe\xff')])
            self.assertEqual(confirm(store, 'extra', [(5, b'\x06\x00')]), 8)
            store.compact()
        with Store(self.root) as store, store.snapshot() as point:
            self.assertEqual(list(point.rows()), [(5, b'\x06\x00')])
