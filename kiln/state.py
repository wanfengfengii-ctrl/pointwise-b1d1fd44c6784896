class State:
    def __init__(self, pages, journals):
        self.pages = pages
        self.journals = journals
        self.sequence = max([0, *journals, *(page.sequence for page in pages.values())])

    def confirmed(self, journal):
        self.journals[journal.sequence] = journal
        self.sequence = journal.sequence

    def retired(self, through):
        return tuple(sequence for sequence in self.journals if sequence <= through)
