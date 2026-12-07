# Roadmap

**Raster multicolour 8x2 and 128K PAL Gigascreen are implemented.** Stellar mode
experiments are next, followed by bulk conversion, SNA slideshows and pre-processing.
Both implemented modes include working SNA viewers and developer packs; independent
emulator and physical-hardware validation remain outstanding.

## 1. Implemented: raster multicolour 8x2 snapshot pictures

Reduce attribute clash by changing colour attributes during display. Start with
an established 8x2 approach such as NIRVANA+, respecting its actual active area.

- [x] Add a display-mode and target-machine selection separate from Portrait look.
- [x] Build reusable Z80 viewer-code packaging, memory allocation and snapshot startup.
- [x] Convert images using the engine's actual attribute geometry and active area.
- [x] Embed a running, synchronised viewer in the SNA rather than just a static screen.
- [x] Validate model-specific timing, contention and startup synchronisation.
- [x] Provide a mode-accurate preview and standard SCR/PNG fallback.
- [x] Check engine licensing before bundling or adapting code.
- [ ] Optional follow-up: assess finer 8x1 variants later, documenting their area and timing restrictions.

Research: [NIRVANA+](https://sinclair.wiki.zxnet.co.uk/wiki/NIRVANA%2B_Engine).

Validated with six executed-raster comparisons: PAL 48K/128K, different startup
delays and up to 60 frames, with zero mismatching pixels. Physical hardware has
not been tested. See [examples and validation](samples/multicolour/README.md).

## 2. Implemented: Gigascreen / temporal colour blending

Alternate two prepared screens to create more apparent colours. Reuse the viewer
infrastructure from item 1 and add 128K screen-bank switching.

- [x] Add genuine 128K SNA export with both screens and correct bank/register state.
- [x] Jointly optimise the frames for blended colour, detail and limited flicker.
- [x] Add a synchronised Z80 viewer that alternates screen banks.
- [x] Offer true alternating-frame and blended-estimate previews, clearly labelled.
- [x] Execute consecutive frames, startup delays, long runs, stop and the source loader in Derby PAL 128K.
- [ ] Validate an independent emulator and physical hardware, including actual flicker/appearance.
- [x] Retain a static fallback; a blended PNG does not demonstrate flicker-free playback.

Research: [Gigascreen formats](https://github.com/Bedazzle/SpectraLab/blob/main/ZX_SPECTRUM_GRAPHICS_GUIDE.md).

The sample passed 24 executed-frame checks with zero mismatching pixels, including
byte-identical developer-pack rebuild and an independently assembled loader example.
Five local input pictures also matched both exported frames in the emulator. Individual
frames, an alternating view/GIF and a labelled blend estimate are provided; the latter
does not prove flicker-free playback. Perceptual photo is not supported by this mode.
See [working example and validation](samples/gigascreen/README.md).

## 3. Next: Stellar mode experiments

Explore spatial colour mixing with an effective 64x48 colour grid and up to 64
colour combinations, trading fine detail for colour without alternating whole
frames as Gigascreen does.

- [ ] Prototype the timed 128K viewer using the earlier screen-switching infrastructure.
- [ ] Convert to the actual block geometry and provide a faithful coarse-resolution preview.
- [ ] Compare its colour/detail trade-off against static and Gigascreen results.
- [ ] Validate playback before advertising compatibility or flicker characteristics.

Research: [ZX-image formats](https://github.com/moroz1999/zx-image).

## 4. Bulk folder conversion

- [ ] Add a GUI action to convert an entire input folder.
- [ ] Select the source folder and destination once.
- [ ] Apply the selected mode, portrait look and framing to each supported image.
- [ ] Offer an option to include subfolders.
- [ ] Show per-file progress and a completion/error summary.
- [ ] Allow cancellation and continue past individual unreadable files.
- [ ] Handle duplicate filenames and existing outputs explicitly.

The CLI already accepts multiple files and wildcard patterns. This adds a dedicated
folder workflow to the desktop interface. Track it in [issue #1](https://github.com/stevegr74/SpectrumImageConverter/issues/1).

## 5. Picture slideshow in a single SNA

Build on bulk image selection and the reusable snapshot viewer to package several
converted pictures into one self-contained slideshow snapshot.

- [ ] Select and reorder multiple images, reusing the conversion and framing settings.
- [ ] Export a single runnable `.sna` containing the pictures and slideshow player.
- [ ] Support automatic advance with an adjustable interval and manual next/previous controls.
- [ ] Offer looping and pause/resume, with documented keyboard controls.
- [ ] Calculate the picture capacity for the selected machine, viewer and display mode;
      show memory usage and report when the selection will not fit.
- [ ] Start with standard screens, then assess multicolour and temporal modes against
      their bank, memory and timing requirements; show supported combinations clearly.
- [ ] Include a developer pack with picture data, player source, memory layout,
      controls and reproducible build instructions.
- [ ] Validate ordering, timing, wraparound and every picture by executing the snapshot.

## 6. Shared pre-processing pipeline and preview

Build this foundation before adding individual adjustments, so every control uses
the same path in the preview, export and bulk conversion.

- [ ] Add an optional Pre-processing section with a master enable/bypass control.
- [ ] Offer original, processed and Spectrum preview views for comparison.
- [ ] Add Reset pre-processing and clearly show which adjustments are active.
- [ ] Keep source files unchanged and retain existing output when processing is bypassed.
- [ ] Honour Auto update preview, debounce changes and reject stale renders.
- [ ] Save reusable settings and apply them consistently during bulk conversion.
- [ ] Include all effective processing settings in preview/cache keys.

## 7. Tone, texture and detail controls

These lightweight operations should work without a downloaded model.

- [ ] Add restrained shadow lifting and highlight recovery/compression controls.
- [ ] Add gentle noise reduction and fine-texture smoothing for hair, clothing,
      backgrounds and small JPEGs.
- [ ] Add adjustable detail enhancement at the final 256 x 192 resolution to help
      retain eyes, mouths and outlines without amplifying noise.
- [ ] Provide gentle defaults, individual bypass controls and immediate comparison
      with the unprocessed image.

## 8. Plain-background removal and replacement

Start with the white-background studio photographs before tackling complex scenes.

- [ ] Add deterministic background-colour selection with adjustable tolerance.
- [ ] Support replacing the detected background with a chosen solid colour.
- [ ] Add edge feathering and fringe control, with a visible mask preview.
- [ ] Protect light clothing, skin highlights and subject edges from broad removal.
- [ ] Keep source files untouched and make the operation independently reversible.

## 9. Controlled colour-palette reduction

- [ ] Add optional colour reduction with a configurable number of colours.
- [ ] Compare source-adaptive quantisation with Spectrum-aware palette reduction.
- [ ] Preserve useful tonal separation and facial detail when merging similar shades.
- [ ] Offer a processed preview that exposes posterisation before final conversion.
- [ ] Honour the selected display mode's colour constraints; reducing the global
      palette does not remove standard SCR's two-colours-per-8x8-cell restriction.

## 10. Optimise alignment for the Spectrum attribute grid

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

## 11. Optional local subject segmentation

Extend the existing background-mask workflow to complicated scenes. Palette reduction
and alignment already consume that mask, so they do not depend on installing a model.

- [ ] Offer a separately installed local segmentation backend/model.
- [ ] Explain the initial model download, storage and dependency requirements.
- [ ] Run locally without tokens or image uploads after installation.
- [ ] Preview the mask and provide edge refinement for hair and difficult boundaries.
- [ ] Keep basic conversion usable without the model and provide clear fallback behaviour.
- [ ] Use a reproducible inference configuration and verify the model's distribution terms.

## Developer exports required for each special display mode

Completed for Multicolour 8x2 and 128K PAL Gigascreen. Future modes must meet the same checklist before release.

- [x] Supply a runnable SNA, an appropriate static/animated preview and a developer ZIP.
- [x] Include documented raw bitmap, attribute and frame data appropriate to the mode.
- [x] Include Z80 viewer/initialisation source, a reproducible build command and a minimal example.
- [x] Document memory layout, bank allocation, stack requirements and reserved addresses.
- [x] Explain supported machines, timing assumptions, interrupt handling and start/stop procedures.
- [x] State CPU usage and whether music, input handling or gameplay can run alongside the viewer.
- [x] Include licences and attribution for bundled engines, code and assets.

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
