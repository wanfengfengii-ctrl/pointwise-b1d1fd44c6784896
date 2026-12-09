import sys
import unittest

from incident import CASES, run


def main():
    original = unittest.defaultTestLoader.discover('tests')
    passed = unittest.TextTestRunner(verbosity=2).run(original).wasSuccessful()
    failures = int(not passed)
    for case in CASES:
        failures += run(case)
    for case in ('half-page', 'complete', 'cancel', 'resume'):
        failures += run(case, full=True)
    return int(failures != 0)


if __name__ == '__main__':
    sys.exit(main())
