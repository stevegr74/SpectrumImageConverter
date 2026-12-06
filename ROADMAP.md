# Roadmap

Bulk folder conversion remains next. Then build the shared processing framework,
lightweight adjustments and background masks before palette reduction and alignment.
Local-model segmentation is a later, optional extension of the same mask workflow.
These are planned changes, not currently implemented features.

## 1. Next: bulk folder conversion

- [ ] Add a GUI action to convert an entire input folder.
- [ ] Select the source folder and destination once.
- [ ] Apply the selected mode, portrait look and framing to each supported image.
- [ ] Offer an option to include subfolders.
- [ ] Show per-file progress and a completion/error summary.
- [ ] Allow cancellation and continue past individual unreadable files.
- [ ] Handle duplicate filenames and existing outputs explicitly.

The CLI already accepts multiple files and wildcard patterns. This adds a dedicated
folder workflow to the desktop interface. Track it in [issue #1](https://github.com/stevegr74/SpectrumImageConverter/issues/1).

## 2. Shared pre-processing pipeline and preview

Build this foundation before adding individual adjustments, so every control uses
the same path in the preview, export and bulk conversion.

- [ ] Add an optional Pre-processing section with a master enable/bypass control.
- [ ] Offer original, processed and Spectrum preview views for comparison.
- [ ] Add Reset pre-processing and clearly show which adjustments are active.
- [ ] Keep source files unchanged and retain existing output when processing is bypassed.
- [ ] Honour Auto update preview, debounce changes and reject stale renders.
- [ ] Save reusable settings and apply them consistently during bulk conversion.
- [ ] Include all effective processing settings in preview/cache keys.

## 3. Tone, texture and detail controls

These lightweight operations should work without a downloaded model.

- [ ] Add restrained shadow lifting and highlight recovery/compression controls.
- [ ] Add gentle noise reduction and fine-texture smoothing for hair, clothing,
      backgrounds and small JPEGs.
- [ ] Add adjustable detail enhancement at the final 256 x 192 resolution to help
      retain eyes, mouths and outlines without amplifying noise.
- [ ] Provide gentle defaults, individual bypass controls and immediate comparison
      with the unprocessed image.

## 4. Plain-background removal and replacement

Start with the white-background studio photographs before tackling complex scenes.

- [ ] Add deterministic background-colour selection with adjustable tolerance.
- [ ] Support replacing the detected background with a chosen solid colour.
- [ ] Add edge feathering and fringe control, with a visible mask preview.
- [ ] Protect light clothing, skin highlights and subject edges from broad removal.
- [ ] Keep source files untouched and make the operation independently reversible.

## 5. Controlled colour-palette reduction

- [ ] Add optional colour reduction with a configurable number of colours.
- [ ] Compare source-adaptive quantisation with Spectrum-aware palette reduction.
- [ ] Preserve useful tonal separation and facial detail when merging similar shades.
- [ ] Offer a processed preview that exposes posterisation before final conversion.
- [ ] Keep the final Spectrum ink/paper/BRIGHT selection authoritative: reducing the
      global palette does not remove the two-colours-per-8x8-cell restriction.

## 6. Optimise alignment for the Spectrum attribute grid

Add alignment after pre-processing can produce a stable target image. Search for
small framing changes that reduce colour clash while retaining the intended picture.

- [ ] Add an optional Optimise alignment control with a strict movement limit.
- [ ] Evaluate the 64 horizontal/vertical phases of the 8 x 8 colour grid using a
      fast estimate of how well cells fit two colours.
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

## 7. Optional local subject segmentation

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
For each permitted framing/alignment candidate, resize to 256 x 192, enhance detail,
apply optional palette reduction and perform Spectrum conversion. Score actual
candidate renders and keep the best permitted framing. Transform the image and
mask together; avoid shifting an already converted Spectrum screen.

Background detection/segmentation should use sufficient source resolution and the
original colours. All correctness checks below apply during each stage, rather
than being postponed until the last feature.

- [ ] Keep GUI previews, CLI exports, Automatic look selection and bulk exports consistent.
- [ ] Score alignment against the intended processed target while allowing comparison
      with the original photo; avoid rewarding detail loss or excessive smoothing.
- [ ] Use the same prepared target when Automatic compares available portrait looks.
- [ ] Verify determinism, cancellation, unchanged source files and valid SNA/SCR output.
- [ ] Test low-resolution JPEGs, white backgrounds, busy backgrounds, warm lighting,
      monochrome images and fine facial detail.
- [ ] Use synthetic or explicitly shareable fixtures in repository tests; exclude
      private input images, generated output and local settings from Git.
