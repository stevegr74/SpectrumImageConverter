# Working 128K PAL Gigascreen example

An original, generated colour card/illustration; no private photographs or ROMs.

- [Working 128K SNA](colour_card_color_gigascreen_128k.sna)
- [Developer ZIP with source and instructions](colour_card_color_gigascreen_128k_developer.zip)
- [True alternating-frame GIF](colour_card_color_gigascreen_128k_alternating.gif)
- [Frame A](colour_card_color_gigascreen_128k_frame_a.png) / [Frame B](colour_card_color_gigascreen_128k_frame_b.png)
- [Static fallback](colour_card_color_gigascreen_128k_fallback_preview.png)

**Blended estimate only; actual playback can visibly flicker:**

![50/50 blend estimate](colour_card_color_gigascreen_128k_blended_estimate.png)

The SNA runs the full 256x192 picture on a normal unlocked **128K PAL** machine,
using a short IM2 handler to alternate the physical screen banks. No enhanced
palette hardware is required. Inspect the individual frames and GIF rather than
judging flicker from the blended PNG. GIF and GUI playback depend on host refresh;
the real snapshot switches once per Spectrum frame interrupt.

`validation.json` records 24 executed ULA frame comparisons in Derby: consecutive
frames, startup delays executed by Z80 code, short/60-frame runs, the stop API,
and the developer pack's assembled loader example. Every one of 49,152 compared
pixels matched its exported SCR. Capture comparison normalises Derby's normal
palette intensity of 215 to the converter's 205, preserving palette/BRIGHT indices.
The pack rebuilt `picture.sna` byte-identically; the loader example started with
bank 7 blank and had to populate both screen banks itself.

Regenerate the example with `python samples/gigascreen/generate.py`. To rebuild and
repeat the emulator/loader checks with an external Derby build and legal ROMs:

```text
python tools/validate_gigascreen.py --harness /path/to/Derby.ManualHarness.exe --pasmo /path/to/pasmo --output validation.json
```

See [developer integration](../../gigascreen/DEVELOPER.md) for data formats, memory,
IRQ ownership, start/stop, build and licence details. Independent emulators and
physical hardware remain untested by this project. No flicker-free claim is made.
