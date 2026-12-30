# Experimental photographic conversion

Untick **Automatic image settings**, then select **Portrait > Perceptual photo (experimental)**
to adjust the photographic pipeline manually. Automatic mode compares this pipeline
at three detail strengths alongside established colour looks.
It supports both Standard and Raster Multicolour. Gigascreen uses its own paired-frame
converter, so this experimental look and its controls are unavailable in that mode.
Existing manual looks retain their original output. Auto update preview controls
refreshing in both automatic and manual modes.
No image uploads, separate model downloads, GPU or dependencies beyond the normal
converter requirements are needed.

## Controls

- **Palette algorithm**: **Existing** retains the established renderer and is the
  default. **Sub-cell (experimental)** ranks its shortlisted legal colour pairs
  against 2x2 patch means within each attribute cell, then uses the same palette
  smoothing and error diffusion. Both algorithms support Standard and Raster
  Multicolour; this control is unavailable for other looks and Gigascreen.
  To reproduce the local experiment, use Lab matching and detail enhancement 0;
  keep edge protection, noise reduction and palette smoothing enabled, with
  linear-light mixing off. The experiment is optional and can trade structure
  for colour accuracy; it does not promise better results on every photograph.
  Experimental exports add `_subcell` to their filenames so they can sit beside
  existing-algorithm exports without overwriting them. Developer manifests record
  the selected algorithm with the other photo settings. Automatic image selection
  continues to use the existing algorithm.
- **Lab / Delta E 2000**: shortlist legal colour pairs with CIELAB/D65, then rank
  their achievable mixtures using CIEDE2000. Weighted RGB is available for comparison.
- **Protect strong edges**: restrict and redistribute Floyd-Steinberg error along
  similar-toned regions. Pixels always use the two colours allowed by their cell.
- **Reduce fine noise**: restrained median blending in smooth, low-deviation areas.
- **Detail enhancement**: bounded luminance enhancement at the selected output size;
  zero bypasses sharpening. Existing algorithms are available through the other looks.
- **Smooth palette transitions**: deterministic forward/backward optimisation among
  candidate pairs. Strong source boundaries reduce the neighbour penalty.
- **Linear-light mixing**: optional sRGB transfer-function experiment, disabled by
  default. It changes mixture predictions and error diffusion, not the hardware palette.
- **Mark detail region on preview**: drag over important features such as eyes and
  mouth. This weights local extrema and detail more strongly. Clear the region to
  remove the weighting. It is a manual focus tool, not automatic face recognition.

The photo controls appear only for the experimental look. Other portrait looks
continue to manage dithering automatically. Input images remain unchanged. A newly
opened image clears its detail region. Regions use the 256x192 output coordinates;
reselect them if framing changes move the subject. The eight reserved raster lines
remain black.

All photo settings travel through the same preparation and rendering path in GUI,
CLI and exports. Raster developer manifests include the effective settings and region.
The displayed outline is an editor overlay and is not burned into exported pictures.
The baseline portrait looks and raw conversion functions remain public and unchanged.

## CLI

```text
python spectrum_converter.py photo.jpg --mode portrait --portrait-preset perceptual --display multicolour --machine 128k -o Output
python spectrum_converter.py photo.jpg --mode portrait --portrait-preset perceptual --photo-algorithm subcell --photo-detail 0 --fit contain --display multicolour -o Output
python spectrum_converter.py photo.jpg --mode portrait --portrait-preset perceptual --photo-detail 0.8 --focus-box 70 40 190 150 -o Output
```

Independent switches: `--photo-algorithm existing|subcell`, `--photo-metric lab|rgb`, `--photo-no-edge`,
`--photo-no-denoise`, `--photo-detail 0..2`, `--photo-no-neighbours`,
`--photo-linear-light` and `--focus-box LEFT TOP RIGHT BOTTOM`.
The CLI rejects these switches when the selected look cannot use them.

## Repeatable local benchmark

```text
python tools/benchmark_photos.py --input Input --output Output/photo_benchmark
python tools/benchmark_photos.py --synthetic --ablations --focus-box 70 40 190 150 --output Output/photo_ablations
```

Each report contains equal-framing side-by-side pictures, settings, raw-screen
SHA-256 hashes, runtime, mean CIEDE2000 colour error, local 8x8 SSIM, edge error and
the established accuracy score. Colour/structure assessment integrates dithering
with a small blur; SSIM here is the documented local luminance metric, not a claim
of compatibility with every external SSIM implementation. Timing is diagnostic;
settings, rendered pixels and exported payloads are deterministic.

Ablations disable one component at a time, compare RGB matching and linear light,
and compare a manually supplied region with no region. Generated subject, gradient
and fine-edge fixtures complement the user's photographs. They do not replace a
broader benchmark of group portraits, landscapes, low-light scenes and architecture.
Numerical improvements alone do not establish a visual preference or facial recognition.
Keep all private benchmark outputs under ignored `Output/`; do not upload them.

The new pipeline is deliberately optional. It may produce colour/detail trade-offs,
including coarser contours and texture. Compare the actual pictures and retain an
established look when it is preferable. Automatic framing now uses local face
detection for close portraits, but does not identify people or apply automatic
landmark weights to the photographic renderer.

## Local five-picture check

The combined pipeline was compared with Preserve photo colours at identical
framing on five locally supplied pictures. Mean results were:

| Output | Delta E baseline / experiment | Local SSIM baseline / experiment | Edge error baseline / experiment |
| --- | ---: | ---: | ---: |
| Standard | 7.896 / 7.128 | 0.741 / 0.804 | 10.237 / 8.862 |
| Raster Multicolour | 8.326 / 6.889 | 0.800 / 0.805 | 9.799 / 8.869 |

All five improved colour error in both modes, but individual structural results
were mixed. The small sample is not an independent or comprehensive photographic
benchmark. Comparison pictures and per-image settings remain local under `Output/`.
All ten experimental raster snapshots (five pictures, PAL 48K and 128K) were run
for 60 frames in Derby; their captured pixels matched the exported previews after
normalising the emulator's normal palette intensity from 215 to 205.

## Colour references and tests

sRGB decoding and XYZ conversion follow the [ICC sRGB specification](https://registry.color.org/rgb-registry/files/sRGB.pdf).
CIELAB uses a D65 white point consistently. CIEDE2000 is checked against all 34
[published Sharma/Wu/Dalal reference pairs](https://hajim.rochester.edu/ece/sites/gsharma/ciede2000/dataNprograms/ciede2000testdata.txt),
including zero chroma and hue-wrap cases. See their
[implementation notes](https://hajim.rochester.edu/ece/sites/gsharma/ciede2000/ciede2000noteCRNA.pdf).

Further tests verify preprocessing bypass/masks, all component settings, legal
bitmap/attribute decoding, repeatable pixels, preview/export agreement, developer
settings and Windows GUI region selection. The pre-existing 48-case manual conversion
baseline continues to protect all established algorithms. Emulator checks exercise
actual snapshots; independent-emulator and physical-hardware validation remain separate.
