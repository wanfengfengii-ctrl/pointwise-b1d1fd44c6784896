KEY_LIMIT = 1 << 32
SLOTS_PER_PAGE = 64


def check_key(key):
    if type(key) is not int or not 0 <= key < KEY_LIMIT:
        raise ValueError('point key out of range')


def page_number(key):
    return key // SLOTS_PER_PAGE


def check_range(low, high):
    if type(low) is not int or type(high) is not int or not 0 <= low <= high <= KEY_LIMIT:
        raise ValueError('invalid point range')
