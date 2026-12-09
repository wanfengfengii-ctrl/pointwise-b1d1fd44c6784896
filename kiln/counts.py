import struct

MAX_RAW = 64 * 1024


def check_raw(data):
    if not isinstance(data, bytes) or len(data) > MAX_RAW or len(data) % 2:
        raise ValueError('invalid temperature counts')


def outside(data, low, high):
    check_raw(data)
    if type(low) is not int or type(high) is not int or not -32768 <= low <= high <= 32767:
        raise ValueError('invalid inspection limits')
    return sum(not low <= value <= high for (value,) in struct.iter_unpack('<h', data))
