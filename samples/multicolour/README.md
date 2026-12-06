# Working multicolour examples

These original, synthetic colour test cards demonstrate two colours per 8x2 region,
including different colour pairs and BRIGHT values in every column. No private
images, calibration photos or ROMs are included.

| Target | Working picture | Developer pack |
| --- | --- | --- |
| 48K PAL | [48K SNA](colour_test_color_multicolour_48k.sna) | [48K developer ZIP](colour_test_color_multicolour_48k_developer.zip) |
| 128K PAL | [128K SNA](colour_test_color_multicolour_128k.sna) | [128K developer ZIP](colour_test_color_multicolour_128k_developer.zip) |

Open the SNA using its matching model. The picture runs until reset/reload.
Powered by **NIRVANA+ by Einar Saukas**; attribution/licensing is included in each pack.

![Intended multicolour picture](colour_test_color_multicolour_48k_preview.png)

![Ordinary 8x8 fallback](colour_test_color_multicolour_48k_fallback_preview.png)

The intended picture is reproduced exactly by the 8x2 conversion. The static 8x8
fallback necessarily loses colours inside its larger attribute cells.

Regenerate all examples with `python samples/multicolour/generate.py`. Every pack
contains `build.py` and instructions for rebuilding the snapshot with PASMO 0.5.3+;
both target packs have been rebuilt and compared byte-for-byte with their exports.

`validation.json` records six executed-raster checks in the Derby manual harness:
48K and 128K, short and long runs, and different initial delays executed by Z80 code.
All 49,152 pixels matched the expected palette index and BRIGHT state in each run.
The comparison normalises the emulator's normal-channel intensity of 215 to the
converter's 205. This is an analogue palette choice, not a timing difference.
Physical hardware has not been tested by this project.

To repeat with an external Derby build and legally obtained ROMs:

```text
python tools/validate_multicolour.py --harness /path/to/Derby.ManualHarness.exe
```
