"""Spectrum geometry, palette and standard memory/snapshot encoding."""

WIDTH, HEIGHT = 256, 192

DISPLAY_MODES = ('standard', 'multicolour', 'gigascreen')

MULTICOLOUR_TOP = 8

MULTICOLOUR_HEIGHT = 184

PALETTE = [(0, 0, 0), (0, 0, 205), (205, 0, 0), (205, 0, 205),
           (0, 205, 0), (0, 205, 205), (205, 205, 0), (205, 205, 205),
           (0, 0, 0), (0, 0, 255), (255, 0, 0), (255, 0, 255),
           (0, 255, 0), (0, 255, 255), (255, 255, 0), (255, 255, 255)]

def display_size(display_mode):
    if display_mode not in DISPLAY_MODES:
        raise ValueError('Unknown display mode: ' + str(display_mode))
    return (WIDTH, MULTICOLOUR_HEIGHT if display_mode == 'multicolour' else HEIGHT)


def spectrum_offset(xbyte, y):
    return ((y & 0xC0)<<5) | ((y & 0x07)<<8) | ((y & 0x38)<<2) | xbyte


def make_sna(screen):
    """48K snapshot: 27-byte registers followed by RAM at $4000..$FFFF.

    On a 48K SNA, PC must be on the emulated Z80 stack. SP points to it.
    We place JP $8000 at $8000 and push $8000 at $FF00.
    """
    assert len(screen) == 6912
    ram = bytearray(49152)
    ram[:6912] = screen
    ram[0x8000-0x4000:0x8003-0x4000] = b'\xC3\x00\x80'
    ram[0xFF00-0x4000:0xFF02-0x4000] = b'\x00\x80'
    head = bytearray(27)
    # I, HL', DE', BC', AF', HL, DE, BC, IY, IX, IFF2, R, AF, SP, IM, BORDER
    head[19] = 0  # disabled interrupts
    head[23:25] = (0xFF00).to_bytes(2, 'little')
    head[25] = 1  # interrupt mode 1
    head[26] = 0  # black border
    return bytes(head+ram)
