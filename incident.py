import argparse
import json
from pathlib import Path
from queue import Empty, Queue
import signal
import subprocess
import sys
from tempfile import TemporaryDirectory
from threading import Event, Thread
import tracemalloc

from kiln import Store
from kiln.space import SpaceWatch, logical_bytes
from shift_fixture import MIB, check_bulk, expected_pair, pair, sample, seed, single, stage_a

MARKER = 'KILN_CONFIRMED_VIEW_MISMATCH'
CRASH_CASES = ('half-page', 'complete')
CASES = (*CRASH_CASES, 'resume', 'cancel')


class PageGate:
    def __init__(self):
        self.arrived = Event()
        self.release = Event()
        self.finished = Event()
        self.prefix = 0
        self.error = None

    def hit(self, page, written):
        if not self.arrived.is_set():
            if page != 0 or written <= 0:
                raise RuntimeError('expected a real page-zero prefix')
            self.prefix = written
            self.arrived.set()
            if not self.release.wait(90):
                raise TimeoutError('page write gate was not released')

    def compact(self, store):
        try:
            store.compact()
        except Exception as exc:
            self.error = exc
            self.arrived.set()
        finally:
            self.finished.set()

    def start(self, store):
        Thread(target=self.compact, args=(store,), daemon=True).start()
        if not self.arrived.wait(45):
            raise TimeoutError('no synced page prefix')
        if self.error is not None:
            raise self.error
        if not self.prefix:
            raise RuntimeError('no page prefix observed')

    def finish(self):
        self.release.set()
        if not self.finished.wait(45):
            raise TimeoutError('compaction did not return')
        if self.error is not None:
            raise self.error


def ready_and_wait(result):
    print(json.dumps(result, sort_keys=True), flush=True)
    Event().wait()


def exercise(root, case, full):
    seed(root, full)
    gate = PageGate()
    measured = full and case in ('cancel', 'resume')
    if measured:
        tracemalloc.start()
    try:
        with Store(root, after_prefix=gate.hit) as store:
            if measured:
                watch = SpaceWatch(store.files)
                tracemalloc.reset_peak()
                baseline = tracemalloc.get_traced_memory()[0]
            with store.snapshot() as old:
                result = {'old_before': pair(old)}
                stage_a(store, full)
                first = single(store, 'B', 1, sample(21))
                with store.snapshot(0, 2) as first_view:
                    result['before_gate'] = pair(first_view)
                gate.start(store)
                if gate.finished.is_set():
                    raise RuntimeError('compaction returned before release')
                try:
                    second = single(store, 'C', 1, sample(22))
                    result['receipt_order'] = first < second
                    result['prefix'] = gate.prefix
                    result['old_at_gate'] = pair(old)
                    with store.snapshot(0, 2) as now:
                        result['new_at_gate'] = pair(now)
                    result['unconfirmed_bulk'] = check_bulk(store, full, applied=False)
                    if case == 'half-page':
                        ready_and_wait(result)
                finally:
                    gate.finish()
                result['old_after_compact'] = pair(old)
                if case == 'complete':
                    ready_and_wait(result)
                if case == 'resume':
                    store.confirm('A')
                else:
                    store.cancel('A')
                with store.snapshot(0, 2) as after:
                    result['after_a'] = pair(after)
                result['bulk_after_a'] = check_bulk(store, full, applied=case == 'resume')
                result['old_after_a'] = pair(old)
            if case in ('cancel', 'resume'):
                store.after_prefix = None
                store.compact()
                with store.snapshot(0, 2) as after:
                    result['after_cleanup'] = pair(after)
                if measured:
                    watch.stop()
                    result['disk_peak_bytes'] = watch.peak
                    result['disk_final_bytes'] = logical_bytes(store.files)
                    result['heap_growth_bytes'] = tracemalloc.get_traced_memory()[1] - baseline
            return result
    finally:
        if measured:
            tracemalloc.stop()


def first_line(stream, queue):
    try:
        queue.put(stream.readline())
    except Exception as exc:
        queue.put(exc)


def crash(root, case, full):
    argv = [sys.executable, '-B', str(Path(__file__).resolve()), '--worker', str(root), '--case', case]
    if full:
        argv.append('--full')
    with subprocess.Popen(argv, stdout=subprocess.PIPE, text=True) as child:
        queue = Queue(maxsize=1)
        Thread(target=first_line, args=(child.stdout, queue), daemon=True).start()
        try:
            try:
                line = queue.get(timeout=120)
            except Empty as exc:
                raise RuntimeError('worker did not reach the requested crash boundary') from exc
            if isinstance(line, Exception):
                raise line
            if not line:
                raise RuntimeError(f'worker stopped before crash boundary: {child.poll()}')
            result = json.loads(line)
            if not result.get('prefix') or child.poll() is not None:
                raise RuntimeError('worker not at live crash boundary')
            child.kill()
            code = child.wait(timeout=20)
            if code != -signal.SIGKILL:
                raise RuntimeError(f'worker did not terminate by SIGKILL: {code}')
            result['termination'] = code
        finally:
            if child.poll() is None:
                child.kill()
                child.wait(timeout=20)
    with Store(root) as store:
        with store.snapshot(0, 2) as point:
            result['reopened'] = pair(point)
        result['reopened_bulk'] = check_bulk(store, full, applied=False)
        single(store, 'next-shift', 3, sample(-3))
        store.compact()
        with store.snapshot(3, 4) as new_shift:
            result['continued'] = list(new_shift.rows()) == [(3, sample(-3))]
    return result


def mismatches(result, case, full):
    expected = {
        'old_before': expected_pair(10, 20),
        'before_gate': expected_pair(10, 21),
        'receipt_order': True,
        'old_at_gate': expected_pair(10, 20),
        'new_at_gate': expected_pair(10, 22),
        'unconfirmed_bulk': True,
    }
    if case != 'half-page':
        expected['old_after_compact'] = expected_pair(10, 20)
    if case in CRASH_CASES:
        expected.update(reopened=expected_pair(10, 22), reopened_bulk=True, continued=True)
    else:
        expected.update(
            after_a=expected_pair(90 if case == 'resume' else 10, 22),
            bulk_after_a=True,
            old_after_a=expected_pair(10, 20),
        )
    if case in ('cancel', 'resume'):
        expected['after_cleanup'] = expected_pair(90 if case == 'resume' else 10, 22)
    failures = {
        field: {'expected': value, 'observed': result[field]}
        for field, value in expected.items() if result[field] != value
    }
    if full and case in ('cancel', 'resume'):
        limits = [('disk_peak_bytes', 196 * MIB), ('heap_growth_bytes', 8 * MIB)]
        if case == 'cancel':
            limits.append(('disk_final_bytes', 132 * MIB))
        for field, limit in limits:
            if result[field] > limit:
                failures[field] = {'maximum': limit, 'observed': result[field]}
    return failures


def run(case, full=False, demo=False):
    with TemporaryDirectory(prefix='kiln-shift-') as directory:
        root = Path(directory)
        result = crash(root, case, full) if case in CRASH_CASES else exercise(root, case, full)
    failures = mismatches(result, case, full)
    print(json.dumps({'case': case, 'full': full, 'observed': result}, sort_keys=True), flush=True)
    if failures:
        print(MARKER, json.dumps(failures, sort_keys=True), flush=True)
    return 0 if demo or not failures else 1


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--case', choices=CASES, default='half-page')
    parser.add_argument('--full', action='store_true')
    parser.add_argument('--demo', action='store_true')
    parser.add_argument('--worker', type=Path, help=argparse.SUPPRESS)
    arguments = parser.parse_args()
    if arguments.worker is not None:
        exercise(arguments.worker, arguments.case, arguments.full)
        raise RuntimeError('crash worker returned without being stopped')
    return run(arguments.case, arguments.full, arguments.demo)


if __name__ == '__main__':
    sys.exit(main())
