# SpectrumImageConverter

An offline desktop image converter for the ZX Spectrum. Convert photographs and
other images into standard screens, running **8x2 multicolour** pictures or
**128K Gigascreen** frame pairs, with
48K/128K `.SNA` snapshots, previews and documented developer export packs.

## Run

Requires Python 3.11 or newer, Pillow 13 and OpenCV headless 4.12 or newer.

```powershell
python -m pip install -r requirements.txt
python spectrum_converter.py
```

On Windows, double-click `Start_Converter.bat`. It checks Python and installs the
required packages when missing. Conversion is entirely local once dependencies are installed.

## Desktop workflow

1. Open an image. **Raster Multicolour (8x2), 128K PAL and Automatic image settings**
   are selected by default.
2. The first completed rendering appears while background analysis continues.
   A progress counter shows how many settings have been compared; this initial
   preview is provisional until **Preview up to date** appears. The blue outline
   shows the chosen source crop. Cropped subjects keep their proportions, with
   black bars where needed. New images start automatically without toggling Auto
   update preview.
3. Export to the remembered output folder. Automatic exports include a settings JSON
   and the selected crop/settings in their developer manifest. Sources are unchanged.

Enable **Manual crop** to override just the crop while retaining automatic image
settings. Untick **Automatic image settings** for full control over conversion style,
portrait look, framing and adjustments. Standard and Gigascreen remain available,
as does the raster 48K PAL target. Auto update preview controls when previews refresh;
it is independent of automatic image selection.

Automatic conversion first chooses framing, then compares Preserve photo colours,
Studio, Balanced and three Perceptual detail strengths against the ungraded crop.
Colour, local structure and edges are assessed only within the image content, so
black bars cannot improve a candidate's score. Preview and export share the same
cached selection. This is a finite comparison rather than a universal optimum.
Automatic Gigascreen instead compares its three established colour looks at
penalties .18, .22, .24 and .3, balancing relative fidelity loss and luminance
change. Normal conversion analyses every image without consulting saved profiles.

For new images, OpenCV's bundled local face detector frames close portraits with
hair and shoulder context. Small faces and group scenes do not trigger a tight
headshot. Background separation retains generous context around other subjects;
busy or ambiguous scenes keep the complete photo. This detects faces, not
identities. Inspect the visible crop and override it if needed. There are no
photo uploads or separate model downloads; the detector ships with OpenCV.

Saved profiles are ignored by default in the GUI, CLI and Python API, including
for previously reviewed photographs. Cropping and rendering settings come from
pixel analysis. A legacy `image_profiles.json` may remain locally, but is never
loaded by normal conversion. Explicit Python callers can still opt in using
`convert(..., use_profiles=True)` or supply a profile dictionary to the selector.

The last input and output folders are remembered in the local
`converter_settings.json`. Project-relative locations survive moving or renaming
the project. This settings file is excluded from Git.

Update preview and F5 are normally disabled while Auto update preview is on;
after a preview failure they become available to retry without switching it off.
Analyses run in the background, and recently completed selections are reused during export.
With automatic image settings off, Preserve photo colours is the initial manual look.

Previews and exports run in the background. Unavailable controls are hidden or
disabled. Ctrl+O opens an image. In Colour + monochrome mode, choose which version
to preview; both versions are exported. The Machine setting applies only to
Raster Multicolour, Portrait look only to Portrait, and dithering strength is
disabled when dithering is None. Manual crop disables the automatic framing selector.
The controls panel scrolls on smaller windows; the export action stays visible.

## Experimental photographic conversion

The separate **Perceptual photo (experimental)** portrait look adds Lab colour
matching, edge-aware diffusion, noise/detail controls, manual feature weighting
and neighbouring-cell optimisation. Existing manual looks retain their output.
See [controls and local benchmarking](PHOTOGRAPHIC.md).

For the optional sub-cell palette experiment, untick **Automatic image settings**,
choose **Portrait > Perceptual photo (experimental)**, then set **Palette algorithm**
to **Sub-cell (experimental)**. **Existing** remains the default and is available
in the same selector. Both choices work with Standard and Raster Multicolour;
preview and export use the selected algorithm. Auto update preview is unchanged.

## Multicolour display mode

Powered by **NIRVANA+ by Einar Saukas**. A timed Z80 viewer changes attribute values
while the screen is drawn, giving two colours per **8x2 region** instead of 8x8.
The picture area is **256x184**; the top eight lines of the 256x192 screen are
reserved and black. Crop/contain/stretch and manual crop use the active picture's
aspect ratio so the image is not squeezed to make room for the reserved lines.

The Portrait look controls colour processing independently of Output mode.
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
| Preserve photo colours | Default: original colour balance and exposure, with light sharpening. |
| Natural / studio tones | Reduces false blue in warm tones, cleans near-white backgrounds and softens small-image noise. |
| Balanced indoor colours | Restrained neutral-area white balance and tonal correction. |
| Detailed monochrome | Automatic tonal correction, shadow lift and Atkinson dithering. |
| Reference - detailed | Bundled reference-calibrated global colour grading with a detail boost. |
| Reference - soft | The same colour grading with softer shading. |
| Vivid (original) | Stronger saturation, contrast and sharpening. |
| Equalised (experimental) | Histogram equalisation with a deliberately stylised result. |

With automatic image settings off, portrait looks are selected manually. Automatic
mode compares a bounded selection of looks and detail strengths. The independent
Auto update preview checkbox controls refreshing in both modes.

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
The desktop picker also offers intermediate penalties from .12 through .24 for
finer adjustment. In the current squared-error optimizer, penalties above .25
favor static endpoints; the .3 option produced identical frames in the local photo
checks. Compare both actual frames, rather than judging only the blended PNG.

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
The selected look and flicker setting are used for preview and export. **Perceptual photo (experimental)** is currently limited to Standard
and Raster Multicolour: it is unavailable for Gigascreen rather than exposing
photo controls that the paired-frame converter cannot honour. Folder preferences
and existing Standard/Raster outputs are retained.

```text
python spectrum_converter.py image.jpg --mode portrait --display gigascreen -o Output
python spectrum_converter.py image.jpg --mode portrait --display gigascreen --gigascreen-flicker .3 -o Output
```

## Command line

```powershell
python spectrum_converter.py image.jpg
python spectrum_converter.py image.jpg --no-profiles
python spectrum_converter.py "Input/*.jpg" -o Output
python spectrum_converter.py image.jpg --crop-box 20 10 320 235
python spectrum_converter.py image.jpg --manual --display standard --mode portrait
python spectrum_converter.py image.jpg --mode portrait --portrait-preset photo -o Output
python spectrum_converter.py image.jpg --mode portrait --portrait-preset studio --fit contain
python spectrum_converter.py image.jpg --mode portrait --portrait-preset reference
python spectrum_converter.py image.jpg --mode portrait --display multicolour --machine 48k -o Output
python spectrum_converter.py image.jpg --mode portrait --portrait-preset photo --display multicolour --machine 128k -o Output
python spectrum_converter.py image.jpg --mode color --dither "Bayer 4x4" --strength 0.8
python spectrum_converter.py image.jpg --mode mono --dither Atkinson
python spectrum_converter.py image.jpg --crop-box 20 10 320 235
python spectrum_converter.py "Input/*.jpg" --mode both -o Output
```

Run `python spectrum_converter.py --help` for all options. CLI and GUI default to
automatic 128K raster multicolour and the remembered output folder. Explicit manual
look/style/adjustment flags select manual mode; `--automatic` and `--manual` make
the choice explicit. `--crop-box` alone overrides automatic cropping without
disabling automatic settings. Portrait preset
keys are `photo`, `studio`, `balanced`, `mono-detail`, `reference`,
`reference-soft`, `vivid`, `equalised`, and `perceptual` (Standard/Raster only). Crop coordinates refer to the
EXIF-oriented source image. Explicit crop coordinates override framing.

Profile-free analysis is the default; `--no-profiles` remains accepted for existing
scripts but is no longer necessary to bypass saved crops/settings.
To audit every input and capture the results in the local Derby emulator:

```powershell
python tools/validate_automatic_photos.py --harness C:/path/to/Derby.ManualHarness.dll
```

The audit exports every supported image using ordinary profile-free defaults, checks
that six rendering settings were compared, and verifies completed Derby frames
60 and 61 pixel-for-pixel after palette normalization. Crop overlays, results and
actual emulator captures stay under ignored `Output/profile_free/`.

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
filenames. Use separate
output folders to retain different framing versions.

## Tests

To compare Gigascreen colour, detail and temporal contrast in the local Derby
emulator, run:

```powershell
python tools/tune_gigascreen_flicker.py --harness C:/path/to/Derby.ManualHarness.dll
```

This uses `Output/recipes.json`, compares eight penalties and three colour looks,
and executes every candidate in Derby at frames 60 and 61. A resumable report in
`Output/flicker_study/index.html` shows actual frame captures and a documented
per-image compromise between fidelity loss and remaining temporal contrast.
Letterboxing is excluded from measurement. This is a heuristic shortlist, not a
validated model of perceived flicker. Browser alternation is available on request
in the report; its timing is separate from Derby playback. Existing exports are
retained until the selections are reviewed and exported.

After reviewing the per-image recommendations, export them with
`python tools/export_flicker_selections.py`. This updates the main Output gallery
and snapshots, and preserves the preceding batch under
`Output/flicker_study/before_flicker_tuning/`.

For reproducible local photo tuning, create a JSON object mapping input filenames
to recipes with an optional `crop_box: [left, top, right, bottom]` (EXIF-oriented
pixels) and `note`. Run:

```powershell
python tools/tune_photos.py --recipes Output/recipes.json --input Input --output Output
```

The batch tool crops each subject, then contains it without stretching. It compares
three established looks and two perceptual preprocessing settings for 8x2 raster,
plus three established Gigascreen looks. It ranks colour error, structure and edges
against the ungraded crop, exports the winner in each mode for 128K PAL, and writes
comparison sheets, source-crop thumbnails, `settings.json` and `candidates.json`.
Gigascreen uses the default balanced flicker penalty (.06). Its blended estimate
is scored; inspect alternating playback separately. Ranking is a useful shortlist,
not a universal visual optimum. Recipes and all private images stay under ignored
`Output/`. The chosen folders are also saved for the desktop application.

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
