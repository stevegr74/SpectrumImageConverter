# SpectrumImageConverter

An offline desktop image converter for the ZX Spectrum. Convert photographs and
other images into standard screens, running **8x2 multicolour** pictures or
**128K Gigascreen** frame pairs, with
48K/128K `.SNA` snapshots, previews and documented developer export packs.

## Run

Requires Python 3.11 or newer and Pillow 13.

```powershell
python -m pip install -r requirements.txt
python spectrum_converter.py
```

On Windows, double-click `Start_Converter.bat`. It checks Python and installs Pillow
if required. Conversion is entirely local once dependencies are installed.

## Desktop workflow

1. Open an image. The application remembers your input folder.
2. Choose Portrait, Colour, Monochrome, or Colour + monochrome.
   Under **Conversion**, choose an **Output mode**: **Standard (8x8)** or
   **Raster Multicolour (8x2)** or **Gigascreen (128K)**. Raster Multicolour asks for the matching
   **48K PAL** or **128K PAL** target. Gigascreen requires 128K PAL.
3. Choose Crop to fill, Fit whole image, Stretch to fill, or a manual crop matching
   the selected display area.
4. Enable Auto update preview, or turn it off to use Update preview / F5.
5. Choose an export folder and export the picture files and, for multicolour, its developer pack.

The last input and output folders are remembered in the local
`converter_settings.json`. Project-relative locations survive moving or renaming
the project. This settings file is excluded from Git.

Update preview and F5 are disabled while Auto update preview is on. This is
independent of the Automatic portrait look, which can also be previewed manually.

Previews and exports run in the background. Unavailable controls are hidden or
disabled. Ctrl+O opens an image. In Colour + monochrome mode, choose which version
to preview; both versions are exported. The Machine setting applies only to
Raster Multicolour, Portrait look only to Portrait, and dithering strength is
disabled when dithering is None. Manual crop disables the automatic framing selector.
The controls panel scrolls on smaller windows; the export action stays visible.

## Experimental photographic conversion

The separate **Perceptual photo (experimental)** portrait look adds Lab colour
matching, edge-aware diffusion, noise/detail controls, manual feature weighting
and neighbouring-cell optimisation. Existing looks and Automatic remain unchanged.
See [controls and local benchmarking](PHOTOGRAPHIC.md).

## Multicolour display mode

Powered by **NIRVANA+ by Einar Saukas**. A timed Z80 viewer changes attribute values
while the screen is drawn, giving two colours per **8x2 region** instead of 8x8.
The picture area is **256x184**; the top eight lines of the 256x192 screen are
reserved and black. Crop/contain/stretch and manual crop use the active picture's
aspect ratio so the image is not squeezed to make room for the reserved lines.

The Portrait look controls colour processing independently of Output mode.
Automatic compares the eight looks using the selected mode's actual rendering.
Raster portrait conversion compares continuous error diffusion with ordered
dithering and deterministically chooses the closer rendering. Diffusion crosses
8x2 cell boundaries while each pixel still uses its cell's legal colour pair.
Standard mode retains its original output and always writes 48K SNA files.

Multicolour exports for each version are:

- `_multicolour_48k.sna` or `_multicolour_128k.sna`: a runnable, model-specific picture.
- `.ifl`: 9216-byte interchange data (bitmap plus 8x2 attributes).
- `_preview.png`: the intended 8x2 raster display.
- `_fallback.scr` and `_fallback_preview.png`: a separately converted standard screen.
- `_developer.zip`: picture data, viewer/engine binaries and assembly source,
  a minimal example, build helpers, memory/API manifest, licences and instructions.

The developer pack rebuilds with Python and PASMO, without the converter, Pillow,
ROM images or the original photograph. Read [the integration guide](multicolour/DEVELOPER.md)
for memory ownership, interrupt handling, CPU budget, start/stop APIs and limitations.
The viewer runs until reset/reload; stopping it from a host program requires restoring
the host's interrupt state and drawing a static fallback if needed.

Select the machine matching the snapshot. PAL 48K and PAL 128K are tested in the
Derby emulator by executing the viewer and comparing every pixel; physical hardware
has not been tested by this project. Other models, NTSC and Pentagon are not claimed.
These are normal Spectrum palette colours, not enhanced-hardware colour modes.

[Downloadable synthetic examples and developer packs](samples/multicolour/README.md)
are included; no private photographs are bundled.

## Portrait looks

| Look | Purpose |
| --- | --- |
| Automatic (most accurate) | Compares the eight available rendered looks against the framed source and displays its choice. |
| Preserve photo colours | Default: original colour balance and exposure, with light sharpening. |
| Natural / studio tones | Reduces false blue in warm tones, cleans near-white backgrounds and softens small-image noise. |
| Balanced indoor colours | Restrained neutral-area white balance and tonal correction. |
| Detailed monochrome | Automatic tonal correction, shadow lift and Atkinson dithering. |
| Reference - detailed | Bundled reference-calibrated global colour grading with a detail boost. |
| Reference - soft | The same colour grading with softer shading. |
| Vivid (original) | Stronger saturation, contrast and sharpening. |
| Equalised (experimental) | Histogram equalisation with a deliberately stylised result. |

Automatic scores smoothed colour (65%), tone (20%) and luminance edges (15%). It
selects the lowest-scoring rendering among the available looks; this is an image
similarity measure, rather than a guarantee of aesthetic preference. The first
comparison can take several seconds. Recent selections and palette-cell searches
are cached with bounded memory.

Portrait processing settings are set by the look. Other conversion modes expose
dithering, strength and contrast controls.

Keep `portrait_colour_profile.json` alongside the Python script for the two
Reference looks. It contains a global colour lookup table, with no spatial image
data. No calibration photographs or snapshots are included or required at runtime.

## Gigascreen output mode

Gigascreen jointly converts two ordinary 8x8-attribute screens and alternates the
128K's display banks once per PAL frame. It uses the full **256x192** area and
requires **128K PAL**; selecting 48K is rejected. The two frames have independent
bitmap/attribute data. Colour / flicker trade-off offers **More colours** (penalty 0),
**Balanced** (.06) or **Less flicker** (.3). Increasing the penalty sacrifices some
blended colour accuracy to reduce temporal contrast; it does not promise no flicker.

The preview selector offers **Blended estimate**, **Frame A**, **Frame B** and
**Alternating frames**. The estimate is a 50/50 encoded-RGB average, not the actual
appearance of every display. The alternating view and GIF target 20 ms per frame;
host scheduling and display refresh can change playback. Actual SNA playback is
synchronised by the Spectrum's vertical interrupt. Visible flicker is possible.

Gigascreen exports a working `_gigascreen_128k.sna`, both `_frame_a.scr` and
`_frame_b.scr`, combined `_frames.bin`, per-frame PNGs, `_blended_estimate.png`,
`_alternating.gif`, `_difference.png`, a static fallback SCR/preview and a developer
ZIP. [Working synthetic example and pack](samples/gigascreen/README.md) and
[developer instructions](gigascreen/DEVELOPER.md) include a source loader, build
commands, start/stop APIs and memory/interrupt requirements.

Colour, monochrome, combined output and established portrait looks are supported.
Automatic compares actual Gigascreen renders and includes the flicker setting in
its cache. **Perceptual photo (experimental)** is currently limited to Standard
and Raster Multicolour: it is unavailable for Gigascreen rather than exposing
photo controls that the paired-frame converter cannot honour. Folder preferences
and existing Standard/Raster outputs are retained.

```text
python spectrum_converter.py image.jpg --mode portrait --display gigascreen -o Output
python spectrum_converter.py image.jpg --mode portrait --display gigascreen --gigascreen-flicker .3 -o Output
```

## Command line

```powershell
python spectrum_converter.py image.jpg --mode portrait --portrait-preset auto -o Output
python spectrum_converter.py image.jpg --mode portrait --portrait-preset studio --fit contain
python spectrum_converter.py image.jpg --mode portrait --portrait-preset reference
python spectrum_converter.py image.jpg --mode portrait --display multicolour --machine 48k -o Output
python spectrum_converter.py image.jpg --mode portrait --portrait-preset auto --display multicolour --machine 128k -o Output
python spectrum_converter.py image.jpg --mode color --dither "Bayer 4x4" --strength 0.8
python spectrum_converter.py image.jpg --mode mono --dither Atkinson
python spectrum_converter.py image.jpg --crop-box 20 10 320 235
python spectrum_converter.py "Input/*.jpg" --mode both -o Output
```

Run `python spectrum_converter.py --help` for all options. CLI modes default to
`both`; the GUI defaults to Portrait with Preserve photo colours. Portrait preset
keys are `auto`, `photo`, `studio`, `balanced`, `mono-detail`, `reference`,
`reference-soft`, `vivid`, `equalised`, and `perceptual` (Standard/Raster only). Crop coordinates refer to the
EXIF-oriented source image. Explicit crop coordinates override framing.

## Output and limitations

- SCR: 6,912 bytes with the Spectrum bitmap and attribute layout.
- SNA: 49,179-byte 48K snapshot with the program counter on the emulated stack.
- PNG: a 768 x 576 nearest-neighbour preview.
- Standard: one ink colour, one paper colour and one shared BRIGHT bit per 8 x 8 cell.
- Multicolour: the same palette/BRIGHT rules per 8 x 2 active region, driven by viewer code.
- Multicolour 128K SNA: 131,103 bytes; 48K SNA: 49,179 bytes.
- Gigascreen: two 6,912-byte SCRs and a 131,103-byte 128K SNA.

The palette and attribute limits affect subtle colours, especially skin tones.
Source images are unchanged. Different portrait looks use distinct output
filenames; Automatic filenames also include the selected look. Use separate
output folders to retain different framing versions.

## Tests

```powershell
python -m unittest discover -s tests -v
```

Tests use generated pixels and temporary settings directories, with no private
photographs or saved image fixtures.

## Roadmap

**Raster multicolour and Gigascreen are implemented.** Stellar experiments are next,
then bulk folder conversion and staged pre-processing improvements. Each special
mode includes, or will include, a developer export pack alongside its SNA.
See [ROADMAP.md](ROADMAP.md) for the ordered work and remaining validation.
