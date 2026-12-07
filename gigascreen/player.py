"""Pure-stdlib 128K PAL Gigascreen memory layout and SNA writer."""
import struct

ENTRY = 0x8000
STACK = 0xBDF0
VECTOR = 0xBE00
SCREEN_SIZE = 6912


def validate_screen(screen):
    if len(screen) != SCREEN_SIZE or any(a & 128 for a in screen[6144:]):
        raise ValueError('Each Gigascreen frame must be a 6912-byte SCR with FLASH disabled')


def make_snapshot(frame_a, frame_b, viewer):
    validate_screen(frame_a)
    validate_screen(frame_b)
    if not viewer or len(viewer) > STACK-256-ENTRY:
        raise ValueError('Gigascreen viewer overlaps the reserved stack/IM2 area')
    banks = [bytearray(16384) for _ in range(8)]
    banks[5][:SCREEN_SIZE] = frame_a
    banks[7][:SCREEN_SIZE] = frame_b
    banks[2][:len(viewer)] = viewer
    head = bytearray(27)
    head[23:25] = struct.pack('<H', STACK)
    head[25] = 1
    # Initial slots bank 5 / 2 / 0; extension stores PC, 7FFD, TR-DOS flag.
    # Remaining physical banks in ascending order: 1,3,4,6,7.
    return (bytes(head)+bytes(banks[5])+bytes(banks[2])+bytes(banks[0])
            +struct.pack('<HBB', ENTRY, 0x10, 0)
            +b''.join(bytes(banks[i]) for i in (1,3,4,6,7)))
