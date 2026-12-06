# Roadmap

The first priorities are **raster multicolour**, then **Gigascreen**. Other display
techniques follow before bulk conversion and pre-processing. Enhanced-hardware
modes are separate optional targets, not capabilities of a stock Spectrum.
These are planned changes; current exports remain standard 48K SNA/SCR.

## 1. Next: raster multicolour snapshot pictures

Reduce attribute clash by changing colour attributes during display. Start with
an established 8x2 approach such as NIRVANA+, respecting its actual active area.

- [ ] Add a display-mode and target-machine selection separate from Portrait look.
- [ ] Build reusable Z80 viewer-code packaging, memory allocation and snapshot startup.
- [ ] Convert images using the engine's actual attribute geometry and active area.
- [ ] Embed a running, synchronised viewer in the SNA rather than just a static screen.
- [ ] Validate model-specific timing, contention and startup synchronisation.
- [ ] Provide a mode-accurate preview and standard SCR/PNG fallback.
- [ ] Check engine licensing before bundling or adapting code.
- [ ] Assess finer 8x1 variants later, documenting their area and timing restrictions.

Research: [NIRVANA+](https://sinclair.wiki.zxnet.co.uk/wiki/NIRVANA%2B_Engine).

## 2. Gigascreen / temporal colour blending

Alternate two prepared screens to create more apparent colours. Reuse the viewer
infrastructure from item 1 and add 128K screen-bank switching.

- [ ] Add genuine 128K SNA export with both screens and correct bank/register state.
- [ ] Jointly optimise the frames for blended colour, detail and limited flicker.
- [ ] Add a synchronised Z80 viewer that alternates screen banks.
- [ ] Offer true alternating-frame and blended-estimate previews, clearly labelled.
- [ ] Test playback timing and appearance on real hardware and compatible emulators.
- [ ] Retain a static fallback; a blended PNG does not demonstrate flicker-free playback.

Research: [Gigascreen formats](https://github.com/Bedazzle/SpectraLab/blob/main/ZX_SPECTRUM_GRAPHICS_GUIDE.md).

## 3. Stellar mode experiments

Explore spatial colour mixing with an effective 64x48 colour grid and up to 64
colour combinations, trading fine detail for colour without alternating whole
frames as Gigascreen does.

- [ ] Prototype the timed 128K viewer using the earlier screen-switching infrastructure.
- [ ] Convert to the actual block geometry and provide a faithful coarse-resolution preview.
- [ ] Compare its colour/detail trade-off against static and Gigascreen results.
- [ ] Validate playback before advertising compatibility or flicker characteristics.

Research: [ZX-image formats](https://github.com/moroz1999/zx-image).

## 4. Border pictures

Extend backgrounds or decorative artwork into the border using timed colour writes.

- [ ] Reuse the viewer timing framework for border-colour events.
- [ ] Define supported visible area and achievable colour-change granularity.
- [ ] Preview the border and expose the required machine/timing profile.
- [ ] Package border playback in the SNA and test it alongside main-screen rendering.
- [ ] Explain the border's coarse detail limits rather than treating it as extra bitmap pixels.

Research: [border formats and constraints](https://github.com/Bedazzle/SpectraLab/blob/main/ZX_SPECTRUM_GRAPHICS_GUIDE.md).

## 5. Optional enhanced-hardware targets: ULAplus / HAM256

A snapshot alone cannot add enhanced ULA capabilities to an ordinary Spectrum.

- [ ] Define supported enhanced hardware/emulators and confirm their capabilities.
- [ ] Add ULAplus palette-aware conversion and preview before attempting HAM256.
- [ ] Initialise palette/mode registers in viewer code after snapshot restore.
- [ ] Account for snapshot-format limitations when saving enhanced device state.
- [ ] Investigate HAM256 raster palette changes once ULAplus playback is reliable.
- [ ] Keep standard outputs available and label enhanced requirements clearly.

Research: [ULAplus specification](https://zxdesign.itch.io/ulaplus),
[Image2ULAPlus / HAM256](https://worldofspectrum.net/zx-modules/83/index.html).

## 6. Bulk folder conversion

- [ ] Add a GUI action to convert an entire input folder.
- [ ] Select the source folder and destination once.
- [ ] Apply the selected mode, portrait look and framing to each supported image.
- [ ] Offer an option to include subfolders.
- [ ] Show per-file progress and a completion/error summary.
- [ ] Allow cancellation and continue past individual unreadable files.
- [ ] Handle duplicate filenames and existing outputs explicitly.

The CLI already accepts multiple files and wildcard patterns. This adds a dedicated
folder workflow to the desktop interface. Track it in [issue #1](https://github.com/stevegr74/SpectrumImageConverter/issues/1).

## 7. Shared pre-processing pipeline and preview

Build this foundation before adding individual adjustments, so every control uses
the same path in the preview, export and bulk conversion.

- [ ] Add an optional Pre-processing section with a master enable/bypass control.
- [ ] Offer original, processed and Spectrum preview views for comparison.
- [ ] Add Reset pre-processing and clearly show which adjustments are active.
- [ ] Keep source files unchanged and retain existing output when processing is bypassed.
- [ ] Honour Auto update preview, debounce changes and reject stale renders.
- [ ] Save reusable settings and apply them consistently during bulk conversion.
- [ ] Include all effective processing settings in preview/cache keys.

## 8. Tone, texture and detail controls

These lightweight operations should work without a downloaded model.

- [ ] Add restrained shadow lifting and highlight recovery/compression controls.
- [ ] Add gentle noise reduction and fine-texture smoothing for hair, clothing,
      backgrounds and small JPEGs.
- [ ] Add adjustable detail enhancement at the final 256 x 192 resolution to help
      retain eyes, mouths and outlines without amplifying noise.
- [ ] Provide gentle defaults, individual bypass controls and immediate comparison
      with the unprocessed image.

## 9. Plain-background removal and replacement

Start with the white-background studio photographs before tackling complex scenes.

- [ ] Add deterministic background-colour selection with adjustable tolerance.
- [ ] Support replacing the detected background with a chosen solid colour.
- [ ] Add edge feathering and fringe control, with a visible mask preview.
- [ ] Protect light clothing, skin highlights and subject edges from broad removal.
- [ ] Keep source files untouched and make the operation independently reversible.

## 10. Controlled colour-palette reduction

- [ ] Add optional colour reduction with a configurable number of colours.
- [ ] Compare source-adaptive quantisation with Spectrum-aware palette reduction.
- [ ] Preserve useful tonal separation and facial detail when merging similar shades.
- [ ] Offer a processed preview that exposes posterisation before final conversion.
- [ ] Honour the selected display mode's colour constraints; reducing the global
      palette does not remove standard SCR's two-colours-per-8x8-cell restriction.

## 11. Optimise alignment for the Spectrum attribute grid

Add alignment after pre-processing can produce a stable target image. Search for
small framing changes that reduce colour clash while retaining the intended picture.

- [ ] Add an optional Optimise alignment control with a strict movement limit.
- [ ] Evaluate the selected mode's grid phases using a fast colour-fit estimate:
      64 phases for standard 8x8 cells, with the corresponding vertical period
      and engine coverage for multicolour modes.
- [ ] Fully convert the strongest candidates and compare actual colour, tone and
      detail fidelity before choosing an offset; retain the original if none improves it.
- [ ] For Crop to fill, adjust the crop slightly within the available source margins.
- [ ] For Fit whole image, use available padding while retaining the full image.
- [ ] For Stretch, define an explicit padding or trimming policy; avoid wrapping
      pixels or silently discarding image edges.
- [ ] Respect manual crop boundaries and show the selected offset with a reset option.
- [ ] Cache results, run searches in the background and use deterministic tie-breaking.

Curved and diagonal edges will still cross attribute cells. Alignment should reduce
avoidable clashes, rather than promise to eliminate them.

## 12. Optional local subject segmentation

Extend the existing background-mask workflow to complicated scenes. Palette reduction
and alignment already consume that mask, so they do not depend on installing a model.

- [ ] Offer a separately installed local segmentation backend/model.
- [ ] Explain the initial model download, storage and dependency requirements.
- [ ] Run locally without tokens or image uploads after installation.
- [ ] Preview the mask and provide edge refinement for hair and difficult boundaries.
- [ ] Keep basic conversion usable without the model and provide clear fallback behaviour.
- [ ] Use a reproducible inference configuration and verify the model's distribution terms.

## Pipeline integration and acceptance checks

Delivery order describes implementation dependencies. At runtime, retain the original
pixels for mask detection, then correct tone/noise and composite the background.
For each framing/alignment candidate, use the selected mode's working resolution
and active area (256 x 192 for standard SCR), enhance detail,
apply optional palette reduction and perform Spectrum conversion. Score actual
candidate renders and keep the best permitted framing. Transform the image and
mask together; avoid shifting an already converted Spectrum screen.

Background detection/segmentation should use sufficient source resolution and the
original colours. All correctness checks below apply during each stage, rather
than being postponed until the last feature.

- [ ] Keep GUI previews, CLI exports, Automatic look selection and bulk exports consistent.
- [ ] Keep Automatic portrait-look selection independent of the hardware/display
      target; do not silently enable flicker or require enhanced hardware.
- [ ] Validate timed modes by executing the viewer, not just inspecting saved RAM.
- [ ] Assess temporal modes using individual frames, blended colour and flicker.
- [ ] Score alignment against the intended processed target while allowing comparison
      with the original photo; avoid rewarding detail loss or excessive smoothing.
- [ ] Use the same prepared target when Automatic compares available portrait looks.
- [ ] Verify determinism, cancellation, unchanged source files and valid SNA/SCR output.
- [ ] Test low-resolution JPEGs, white backgrounds, busy backgrounds, warm lighting,
      monochrome images and fine facial detail.
- [ ] Use synthetic or explicitly shareable fixtures in repository tests; exclude
      private input images, generated output and local settings from Git.
