import os


class Blob:
    def __init__(self, stream, changed):
        self.stream = stream
        self.changed = changed

    def stat(self):
        return os.fstat(self.stream.fileno())

    def read_at(self, start, size):
        data = os.pread(self.stream.fileno(), size, start)
        if len(data) != size:
            raise EOFError('short file read')
        return data

    def write_at(self, start, data):
        with memoryview(data) as remaining:
            position = 0
            while position < len(remaining):
                count = os.pwrite(self.stream.fileno(), remaining[position:], start + position)
                if count <= 0:
                    raise OSError('short file write')
                position += count
                self.changed()

    def truncate(self, size):
        os.ftruncate(self.stream.fileno(), size)
        self.changed()

    def sync(self):
        os.fsync(self.stream.fileno())

    def close(self):
        self.stream.close()

    def __enter__(self):
        return self

    def __exit__(self, *exc):
        self.close()
