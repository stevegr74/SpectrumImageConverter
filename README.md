# SpectrumImageConverter

An offline desktop image converter for the ZX Spectrum. Convert photographs and
other images into genuine 48K `.SNA` snapshots, `.SCR` screens and PNG previews.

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
3. Choose Crop to fill, Fit whole image, Stretch to fill, or a manual 4:3 crop.
4. Enable Auto update preview, or turn it off to use Update preview / F5.
5. Choose an export folder and export SNA, SCR and PNG files.

The last input and output folders are remembered in the local
`converter_settings.json`. Project-relative locations survive moving or renaming
the project. This settings file is excluded from Git.

Update preview and F5 are disabled while Auto update preview is on. This is
independent of the Automatic portrait look, which can also be previewed manually.

Previews and exports run in the background. Unavailable controls are hidden or
disabled. Ctrl+O opens an image. In Colour + monochrome mode, choose which version
to preview; both versions are exported.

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

## Command line

```powershell
python spectrum_converter.py image.jpg --mode portrait --portrait-preset auto -o Output
python spectrum_converter.py image.jpg --mode portrait --portrait-preset studio --fit contain
python spectrum_converter.py image.jpg --mode portrait --portrait-preset reference
python spectrum_converter.py image.jpg --mode color --dither "Bayer 4x4" --strength 0.8
python spectrum_converter.py image.jpg --mode mono --dither Atkinson
python spectrum_converter.py image.jpg --crop-box 20 10 320 235
python spectrum_converter.py "Input/*.jpg" --mode both -o Output
```

Run `python spectrum_converter.py --help` for all options. CLI modes default to
`both`; the GUI defaults to Portrait with Preserve photo colours. Portrait preset
keys are `auto`, `photo`, `studio`, `balanced`, `mono-detail`, `reference`,
`reference-soft`, `vivid`, and `equalised`. Crop coordinates refer to the
EXIF-oriented source image. Explicit crop coordinates override framing.

## Output and limitations

- SCR: 6,912 bytes with the Spectrum bitmap and attribute layout.
- SNA: 49,179-byte 48K snapshot with the program counter on the emulated stack.
- PNG: a 768 x 576 nearest-neighbour preview.
- One ink colour, one paper colour and one shared BRIGHT bit per 8 x 8 cell.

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

The first planned display modes are **raster multicolour**, then **Gigascreen**.
Stellar mode follows, then bulk folder conversion and staged pre-processing improvements.
Each special display mode is planned to include a developer export pack with image
data, Z80 viewer source, an example and integration instructions alongside its SNA.
These are planned features. See [ROADMAP.md](ROADMAP.md) for the ordered work,
viewer requirements and compatibility checks.
