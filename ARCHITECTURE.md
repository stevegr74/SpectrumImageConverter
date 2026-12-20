# Architecture

The existing `spectrum_converter.py` remains the compatibility facade and script
entry point. The refactor preserves conversion results and file naming.

## Responsibilities

| Module | Responsibility |
| --- | --- |
| `presentation/gui.py` | Tk widgets, interaction, crop state and background scheduling |
| `presentation/cli.py` | Argument parsing and terminal output |
| `application/conversion.py` | Shared preparation/rendering and the strategy registry |
| `application/service.py` | Conversion orchestration and filesystem writes |
| `application/automatic.py` | Shared automatic crop/settings selection, pixel-matched profiles and bounded render cache |
| `application/settings.py` | Portable input/output folder preferences |
| `processing/` | Framing, portrait grading, scoring, colour matching and dither kernels |
| `processing/subject.py` | Local close-portrait detection and conservative subject bounds |
| `processing/assessment.py` | Content-only colour, structure and edge assessment shared with benchmarking tools |
| `strategies/` | Colour, monochrome and portrait conversion implementations |
| `spectrum/encoding.py` | Palette, geometry, bitmap addressing and standard SNA encoding |
| `exporters/providers.py` | Payload providers selected independently from conversion strategies |
| `multicolour/assets.py` | Bundled engine/viewer verification |
| `multicolour/developer_pack.py` | Deterministic ZIPs and manifests |
| `multicolour/player.py` | Native RAM layout and 48K/128K snapshots |
| `gigascreen/` | Joint frame conversion, 128K viewer, snapshot and developer pack |
| `multicolour/exports.py` | Multicolour payload collection |

## Dependencies and extension

Presentation calls the application API. Strategies call processing and Spectrum
encoding. Export providers receive completed renders and return filename suffixes
and bytes; only the application service writes output files. Processing and encoding
do not import the GUI, CLI or application orchestration.

A conversion strategy is an explicit preparation/rendering pair. Register one in
`STRATEGIES` rather than expanding presentation conditionals. Export providers live
in `EXPORTERS`; the service requests a standard fallback when a provider needs one.
There is no dependency injection container or inheritance hierarchy. Simple hardware
formulae and image filters remain functions.

The GUI accepts an application API explicitly, allowing tests and callers to supply
substitutes. Both GUI and CLI load lazily. Importing the converter or using the CLI
does not import Tkinter or `PIL.ImageTk`.

## Compatibility and verification

Public conversion functions, constants, cached operations, launch script, output
names and formats remain available through `spectrum_converter.py`. Folder settings
and the reference profile still resolve relative to the project root.

`tests/fixtures/conversion_hashes.json` freezes 48 manual-look cases from main commit e488131:
all retained portrait looks, both output geometries, all dithering methods, colour,
monochrome and framing. Tests compare raw screen and preview SHA-256 hashes. The
suite also executes Windows GUI preview/export, swaps strategies/exporters, and
checks CLI startup with Tkinter unavailable. Fixtures are original generated art.

Algorithm changes must be separate from structural changes and retain the existing
algorithms as baselines. See [review follow-up](REVIEW_FOLLOWUP.md).

The legacy Automatic portrait preset was removed at the user's request and stays
excluded from the original manual-look baseline. The subsequent automatic image
workflow lives in the application layer instead: raster multicolour/128K is the
default, framing precedes a bounded settings comparison, and GUI/CLI/export use
the same selection. Manual-look hashes remain unchanged. Auto update preview is
independent of automatic image settings.

Normal GUI, CLI, service and selector calls never load saved profiles. Explicit
Python opt-in remains available and matches by oriented source pixels.
`--no-profiles` is a compatibility flag; the profile-free audit executes the
real export path and compares actual Derby CPU/ULA captures. The cropper uses
OpenCV's bundled face cascade for close portraits and conservative context for
other scenes. It does not identify people, apply facial landmark weights, or send
photos to a service. Only local reports under ignored Output contain user images.
