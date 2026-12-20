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

## Photographic work

- [x] Repeatable synthetic/local-photo benchmark with colour, structure and edge metrics.
- [x] Optional Lab/CIEDE2000 pair matching and linear-light mixing experiment.
- [x] Optional edge-aware error diffusion, with established algorithms retained.
- [x] Restrained noise reduction and adjustable adaptive detail enhancement.
- [x] Manual focus-region weighting for important features.
- [x] Neighbouring-cell palette optimisation with strong-boundary protection.
- [x] Component ablations, visual comparisons and GUI/CLI/export integration.

These are experimental controls under **Perceptual photo**, not replacements for
the established looks or proof of universally better photographs. The expensive
Automatic look search was subsequently removed at the user's request; preview
auto-updating remains independent and available. See [usage, mathematics and benchmark](PHOTOGRAPHIC.md).
The subsequent automatic image workflow adds local close-portrait face detection
for framing and a broader profile-free photo check in Derby. Automatic landmark
weighting remains research; the renderer's manually weighted regions do not claim
to recognise faces or identify people.

The independent-emulator/physical-hardware validation suggested by the review is
separate from Derby's existing executed-raster checks; those checks alone do not
establish independent or physical-hardware compatibility.
