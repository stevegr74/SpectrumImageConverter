# Multicolour developer export

Powered by **NIRVANA+**, designed and implemented by Einar Saukas. This is a
standalone still-picture player, not an ordinary SCR with extra attribute bytes.
Read `LICENSE.md` and `NIRVANA_UPSTREAM_README.txt` before redistributing it.

## Run the supplied picture

Open `picture.sna` in a compatible emulator. `manifest.json` identifies the exact
target: **48K PAL** or **128K PAL**. Select that model; do not run a 48K-timed player
on 128K timing or vice versa. NTSC, Pentagon and other clones are not supported by
this export. The standalone example runs until the machine is reset or reloaded.

The physical canvas is 256x192. The top eight lines are reserved and black. The
actual picture is **256x184 at x=0, y=8**, using two colours and one shared BRIGHT
bit per **8x2** region. FLASH is disabled. The colours are the normal Spectrum
palette: this does not need ULAplus or other enhanced graphics hardware.

`preview.png` shows the intended raster result. `fallback.scr` is a separately
converted, valid 8x8-attribute screen, not a truncated copy of the multicolour data.
It loses some colour detail but is usable in an ordinary SCR loader.

## Files and data format

| File | Contents |
| --- | --- |
| `bitmap.bin` | 6144-byte standard Spectrum bitmap layout; top eight lines are zero. |
| `attributes.bin` | 2944 bytes: 92 rows x 32 columns, row-major, two pixel lines per row. Row 0 belongs at screen y=8. |
| `initial_attributes.bin` | 768-byte startup approximation for $5800. The viewer supplies the real 8x2 attributes. |
| `image.ifl` | 9216 bytes: bitmap followed by 96x32 attributes; the first four attribute rows are reserved/zero. |
| `engine.bin` | 9055-byte adapted NIRVANA+ engine, loaded at $DC03 (56323). |
| `viewer.bin` | The selected target's wrapper, loaded at $8000. |
| `viewer.asm` | Wrapper source with start, upload, enable and stop APIs. |
| `nirvana_engine.asm` | Engine source; the ROM interrupt tail is replaced with EI/RETI. |
| `example.asm` | Minimal standalone RAM layout with INCBIN assets. |
| `build.py`, `player.py` | Reproducible build and SNA packaging helpers. |
| `manifest.json` | Target, API addresses, format, conversion settings and file SHA-256 hashes. |

Attribute bits follow the standard layout: bits 0..2 INK, bits 3..5 PAPER,
bit 6 BRIGHT; bit 7 must be zero. These bytes are uploaded into immediate operands
in the engine's self-modifying raster code. Do not load `attributes.bin` at $5800.

## Build from source

Install **PASMO 0.5.3 or compatible** from <https://pasmo.speccy.org/> and Python
3.11+. The helpers use only Python's standard library; Pillow is not required to
rebuild the exported picture.

```text
python build.py --pasmo /path/to/pasmo --target 48k --output build
python build.py --pasmo /path/to/pasmo --target 128k --output build128
```

On Windows, the assembler argument can be the full path to `pasmo.exe`. Omitting
`--target` uses the target in `manifest.json`. The helper rebuilds the engine and
wrapper, assembles `example.asm` to verify its memory layout, and writes
`picture.sna`, `picture.ram`, engine and viewer binaries into the output directory.
The snapshot contains no ROM image. Rebuilding with the same sources, target and
assembler produces the same snapshot bytes.

## Memory contract

| Range/address | Use |
| --- | --- |
| $4000..$57FF | Bitmap. |
| $5800..$5AFF | Live attributes; overwritten by the raster interrupt. |
| $8000 onwards | Viewer wrapper; exact size/API addresses are in the manifest. |
| $A000..$AB7F | Raw 2944-byte attributes for `viewer_start`. |
| $BB80..$BBAF | Blank tile zero for the engine's top-border work; keep zero. |
| $BFF0 | Standalone stack top; keep at least 256 bytes below it free. |
| $DC03..$FF61 | Engine, self-modifying attribute operands, lookup tables and IM2 vectors. |

For 128K, banks 5, 2 and 0 must remain mapped at $4000, $8000 and $C000 respectively;
screen bank 5 is displayed. Do not page away the engine or switch screen banks while
it runs. 48K has the same visible address layout. Keep code/data and the stack clear
of the screen/engine regions. Timing depends on the uncontented upper-memory layout.

## Start, update and stop in another program

Read exact entry-point addresses from `manifest.json` or rebuild-generated symbols.
The `entry` routine is only the standalone example: it resets SP, sets a black
border and never returns. A host program calls the APIs instead:

1. Save the host's interrupt configuration and any registers it needs preserved.
2. Disable interrupts. Load bitmap, startup attributes, engine and matching viewer
   at the addresses above. Zero the dummy tile and put attributes at $A000.
3. Ensure sufficient safe stack space, then `CALL viewer_start`. It uploads the
   picture attributes and enables IM2 with I=$FE. It returns with interrupts enabled.
4. Use your main loop during the remaining border time. The player does not call
   ROM routines or rely on BASIC system variables.
5. To stop, `CALL viewer_stop`. It disables interrupts, selects IM1 and I=$3F, and
   returns with interrupts **still disabled**. Restore your host's interrupt state
   before enabling interrupts. Draw `fallback.scr` if a static picture is needed.

`viewer_start`/`viewer_load_attributes` clobber AF, BC, DE, HL and IX.
`viewer_enable`/`viewer_stop` clobber AF and change I/IM/IFF. The raster handler
preserves AF/BC/DE/HL, alternate registers, IX and IY. It owns the IM2 vector table.
For a different raw attribute source, pass its address in HL to
`viewer_load_attributes` with interrupts disabled, then call `viewer_enable`.

## Timing, music and gameplay limitations

At 23 multicolour character rows, NIRVANA+ uses most of each frame. Its upstream
documentation estimates about **12.5K T-states per frame** remain for host work.
This export fixes `TOTAL_ROWS=23` and the blank tile at 48000; reducing engine rows
requires corresponding changes to the image format, upload loop and memory contract.
The supplied rebuild helper rejects those incompatible engine configurations.
Do not assume a complete game or music player can run unchanged alongside it.
Finish host work within the available budget and idle with HALT before the next
interrupt; do not let arbitrary long instructions/work overrun the raster schedule.
The normal ROM interrupt routine is not called. The upstream post-raster hook can
be adapted for music only after measuring its execution budget; it is not wired
to a player by this export.

Uploading all 2944 attributes takes multiple scanlines/frames and is a startup
operation, not a per-frame animation API. Disable interrupts for a complete upload;
the picture may visibly pause during updates. For animation, use the engine's
documented synchronised tile/attribute routines and budget them appropriately.
Do not patch the raster code, interrupt handler or paging mid-frame while enabled.

PAL 48K and PAL 128K profiles are validated using executed snapshots and per-pixel
raster comparisons in the Derby emulator harness. Physical hardware has not been
tested by this project. Other emulator timing implementations may need verification.
