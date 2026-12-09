from struct import Struct

HEADER = Struct('<4sQ')
ITEM = Struct('<II')
CRC = Struct('<I')
PAGE_MAGIC = b'KPG1'
WAL_MAGIC = b'KWL1'
IO_CHUNK = 64 * 1024
