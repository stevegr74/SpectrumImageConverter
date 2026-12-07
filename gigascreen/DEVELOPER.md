# Gigascreen developer export

This is a standalone **128K PAL** viewer alternating two genuine SCR images via
bit 3 of port `$7FFD`, once per vertical interrupt. It is not a 48K snapshot or
a raster multicolour player. Each frame has its own bitmap, attributes and BRIGHT
bits, with the ordinary two-colours-per-8x8-cell restriction. FLASH is disabled.
The full 256x192 picture is active; no top lines are reserved.

## Run and inspect

Load `picture.sna` in a compatible emulator with **128K PAL** timing. Frames A/B
repeat at approximately 50 frame changes per second, a 25 Hz two-frame cycle.
Visible flicker depends on the image, display and emulator. A blended PNG is only
a 50/50 encoded-RGB estimate, not evidence of flicker-free playback or a simulation
of a CRT's transfer function, phosphor persistence or a modern display.

Compare `frame_a.png`, `frame_b.png`, `alternating.gif` and `difference.png`.
GIF timing is a 20 ms-per-frame target and playback software may clamp it. The
application's animation has the same host-refresh/scheduling limitation. When
the visible frames are identical, the GIF may store one static frame instead.
`fallback.scr` is independently converted for an ordinary static-screen loader.

## Contents

| File | Format |
| --- | --- |
| `frame_a.scr`, `frame_b.scr` | Each 6912 bytes: Spectrum bitmap then 768 attributes |
| `frames.bin` | Frame A SCR followed by frame B SCR, exactly 13824 bytes |
| `picture.sna` | 131103-byte 128K SNA, direct PC extension, no ROM included |
| `viewer.asm`, `viewer.bin` | Complete standalone player and start/stop routines |
| `example.asm` | Minimal loader that copies both SCRs into their physical banks |
| `build.py`, `player.py` | Reproducible stdlib-only rebuild and snapshot writer |
| `manifest.json` | Conversion settings, diagnostics, API addresses and file SHA-256s |

`frames.bin` is an explicitly documented pair of SCRs; no compatibility with an
unrelated program's `.img` container/header or byte order is claimed.

## Memory and startup

- Bank **5**: frame A at `$4000..$5AFF`.
- Bank **7**: frame B at bank offset 0 (`$C000..$DAFF` when bank 7 is paged in).
- Fixed bank **2**, `$8000..$8183`: player code/data. Consult the manifest for symbols.
- `$8181..$8183`: jump from the uniform IM2 vector to the interrupt handler at `$8100`.
- `$BE00..$BF00`: 257-byte IM2 table, filled with `$81`. `I=$BE`.
- Standalone `SP=$BDF0`; keep at least `$BCF0..$BDEF` free for its stack.
- Initial `$7FFD=$10`: RAM bank 0 paged, ROM 1, screen bank 5, paging unlocked.

The SNA initially has interrupts disabled and starts at `$8000`. Code fills the
IM2 table itself, selects IM2 and enables interrupts. It never calls a ROM routine.
The ROM choice is retained only as machine state; ROM bytes are not distributed.
Unused RAM banks are zero. The remaining five SNA banks are stored in standard
ascending order 1,3,4,6,7, so frame B is in the final physical bank block.

## Integrate the viewer

1. Keep player code in fixed bank 2. Copy A to bank 5 and B to bank 7; preserve
   your code/source data while paging `$C000`. `example.asm` demonstrates this.
2. Reserve the IM2 table and a safe stack in fixed RAM. Paging must be unlocked.
3. Load A with your software's current `$7FFD` shadow, then CALL `viewer_start`
   at its manifest address. The routine preserves bits 0..2 and 4, clears screen
   selection and lock/high bits, outputs that value and enables IM2 interrupts.
4. Execute foreground work, then HALT with interrupts enabled. The ISR only XORs
   bit 3 in its private shadow and outputs it. It preserves AF and BC; other
   general registers are untouched. The handler is nominally 134 T-states including
   IM2 entry in the uncontended vertical blank, under 0.2% of a 70908-T-state frame.

`viewer_start` clobbers AF, BC, DE, HL, I and IM. It does not set the host stack;
only the standalone entry does so. Do not call start repeatedly from every frame.
Do not write `$7FFD` independently while the viewer is active: its shadow would
be stale, possibly changing your paged bank or ROM on the next interrupt. Do not
page bank 2 out through special paging modes. Do not lock paging with bit 5.

The player owns interrupts. Music/input/game code requires a deliberately integrated
interrupt handler with compatible register preservation, stack and timing. Keeping
interrupts disabled across a frame can miss a switch. The standalone loop runs
until reset/reload and provides no keyboard exit.

CALL `viewer_stop` to disable interrupts, select screen A while retaining the
shadow's RAM/ROM selection, restore `I=$3F` and IM1, and return with DI. It clobbers
AF and BC. Restore the host's own paging/interrupt/vector state and, if desired,
load the static fallback before re-enabling host interrupts.

## Rebuild without the original photograph

Requires Python 3.11+ and **PASMO 0.5.3+** on PATH; Pillow is not needed:

```text
python build.py --pasmo /path/to/pasmo --output rebuilt
```

This assembles `viewer.asm`, writes `viewer.bin` and recreates `picture.sna` from
the two SCRs. It also assembles `example.asm` into `loader_example.bin` (load at
`$4000`, enter at `$9000`) and a runnable `loader_example.sna` showing that loader.
The rebuilt main snapshot should be byte-identical to the supplied snapshot.
The loader example occupies `$4000..$BAFF` while loading: source A is embedded
at `$6000..$7AFF`, source B at `$A000..$BAFF`, and loader code starts at `$9000`.
These staging areas can be reclaimed after copying; reserve them until startup
finishes. The ordinary `picture.sna` already has both screen banks populated.
Change the frames and rebuild to reuse the player; changing player origins also
requires updating the snapshot writer and memory reservations.

The supplied source is original, with the included MIT licence for the player
and build/export helpers. Photograph/image rights are separate.

## Compatibility limits

The implementation is validated by executing snapshots in Derby's PAL 128K core
and comparing consecutive captured ULA frames with the exact exported SCRs.
48K, NTSC, Pentagon, special +2A/+3 paging and enhanced graphics hardware are not
advertised targets. Physical hardware and an independent emulator are not validated
by this project. Port semantics reference:
[128K technical information](https://worldofspectrum.net/faq/reference/128kreference.htm).
