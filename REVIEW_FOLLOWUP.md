# Spectrum Converter review follow-up

The architecture and photographic-quality review is being completed before new
roadmap display modes. Its proposals are hypotheses to measure, not proven quality
improvements. No scores or compatibility claims from the discussion replace tests.

## Architecture

- [x] Separate GUI, CLI and conversion orchestration.
- [x] Separate processing, Spectrum encoding and snapshot generation.
- [x] Introduce small conversion-strategy and export-provider contracts.
- [x] Separate native asset verification, developer ZIP packaging and exports.
- [x] Preserve the public facade, locations, reference profiles and existing output.
- [x] Freeze conversion baselines and run Windows GUI/CLI regression checks.

The original GUI-only PR failed image opening because `Path` was not imported.
This was corrected before merging. Removing the core import of ImageTk also makes
CLI startup independent of a Tkinter installation.

## Photographic work, after the refactor

1. Establish repeatable synthetic and local-photo comparisons against existing output.
2. Add optional perceptual colour matching, evaluating Lab/Delta E and linear light.
3. Experiment with edge-aware diffusion while retaining existing dither algorithms.
4. Add restrained, configurable noise reduction and adaptive detail enhancement.
5. Offer explicit focus-region weighting; local face detection remains optional research.
6. Evaluate neighbouring attribute choices with protection for strong boundaries.

Compare each component separately and combined, in standard and raster modes.
Record perceptual colour error, tonal/structural error and edge retention as well
as visual comparisons. Do not change defaults solely because a numerical score
improves. Keep private photographs and their generated packs out of Git.

The independent-emulator/physical-hardware validation suggested by the review is
separate from Derby's existing executed-raster checks; those checks alone do not
establish independent or physical-hardware compatibility.
