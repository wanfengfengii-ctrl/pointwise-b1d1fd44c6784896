from . import journal
from .keys import page_number
from .overlay import Version
from .page import open_page
from .state import State


def open_state(files, layout):
    for path in layout.unfinished():
        files.remove(path)
    pages = {}
    for number, path in layout.pages():
        try:
            pages[number] = open_page(files, path, number)
        except (ValueError, EOFError):
            continue
    journals = {}
    versions = {}
    for sequence, path in layout.journals():
        entry = journal.read(files, path, sequence)
        journals[sequence] = entry
        for key, cell in entry.cells.items():
            page = pages.get(page_number(key))
            if page is None or page.sequence < sequence:
                versions[key] = Version(sequence, cell)
    return State(pages, journals), versions
