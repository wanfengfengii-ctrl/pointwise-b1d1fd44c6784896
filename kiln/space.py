def logical_bytes(files):
    observed = {}
    for path in files.root.rglob('*'):
        try:
            if path.is_file():
                info = path.stat()
                observed[info.st_dev, info.st_ino] = info.st_size
        except FileNotFoundError:
            continue
    for handle in files.handles():
        if handle.stream.closed:
            continue
        try:
            info = handle.stat()
        except ValueError:
            continue
        observed[info.st_dev, info.st_ino] = info.st_size
    return sum(observed.values())


class SpaceWatch:
    def __init__(self, files):
        self.files = files
        self.peak = logical_bytes(files)
        files.observer = self.observe

    def observe(self):
        self.peak = max(self.peak, logical_bytes(self.files))

    def stop(self):
        self.observe()
        self.files.observer = None
