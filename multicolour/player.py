"""ROM-free NIRVANA+ picture memory layout and 48K/128K SNA writer."""
import struct

ENGINE_ORIGIN = 56323
ENGINE_SIZE = 9055
VIEWER_ORIGIN = 0x8000
ATTRIBUTES_ORIGIN = 0xA000
STACK = 0xBFF0
ACTIVE_TOP = 8
ATTRIBUTE_SIZE = 32 * 92
TARGETS = ('48k', '128k')


def initial_attributes(attributes):
    if len(attributes) != ATTRIBUTE_SIZE:
        raise ValueError('Expected 2944 active 8x2 attributes')
    # A startup approximation only; the running raster provides all four pairs.
    return bytes(32) + b''.join(attributes[row*128:row*128+32] for row in range(23))


def compose_ram(bitmap, attributes, engine, viewer):
    if len(bitmap) != 6144 or len(engine) != ENGINE_SIZE:
        raise ValueError('Invalid bitmap or engine size')
    if not 0 < len(viewer) <= ATTRIBUTES_ORIGIN-VIEWER_ORIGIN:
        raise ValueError('Viewer overlaps the attribute buffer')
    if any(value & 128 for value in attributes):
        raise ValueError('FLASH is not supported by this multicolour export')
    # The first character row is the engine's reserved anti-flicker region.
    if any(bitmap[((y & 0xC0)<<5) | ((y & 7)<<8) | x]
           for y in range(ACTIVE_TOP) for x in range(32)):
        raise ValueError('The reserved top eight lines must be black')
    ram = bytearray(49152)
    ram[:6144] = bitmap
    ram[6144:6912] = initial_attributes(attributes)
    for origin, data in ((VIEWER_ORIGIN, viewer), (ATTRIBUTES_ORIGIN, attributes),
                         (ENGINE_ORIGIN, engine)):
        ram[origin-0x4000:origin-0x4000+len(data)] = data
    # Tile zero at $BB80 is deliberately blank for the engine's top-border work.
    return ram


def make_snapshot(bitmap, attributes, engine, viewer, target='48k'):
    if target not in TARGETS:
        raise ValueError('Supported multicolour machines: 48k PAL, 128k PAL')
    ram = compose_ram(bitmap, attributes, engine, viewer)
    head = bytearray(27)
    head[23:25] = struct.pack('<H', 0xBFFE if target == '48k' else STACK)
    head[25] = 1  # Startup installs IM2 itself; interrupts initially disabled.
    if target == '48k':
        ram[0xBFFE-0x4000:0xC000-0x4000] = struct.pack('<H', VIEWER_ORIGIN)
        return bytes(head+ram)
    # Fixed slots: bank 5 at $4000, bank 2 at $8000, bank 0 at $C000.
    # The extension carries the PC directly; five remaining banks are blank.
    return bytes(head+ram) + struct.pack('<HBB', VIEWER_ORIGIN, 0x10, 0) + bytes(5*16384)
