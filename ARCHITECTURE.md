# Architecture

The application is being separated incrementally, with compatibility retained
through the existing `spectrum_converter.py` entry point.

## Current boundaries

- `presentation/gui.py`: Tkinter widgets, interaction state, crop interaction,
  preview scheduling and user notifications.
- `spectrum_converter.py`: existing conversion API, CLI entry point and
  application orchestration. It remains the compatibility facade for callers
  and tests that import the established functions.
- `multicolour/`: Spectrum multicolour engine integration, memory layout,
  snapshot construction and developer-pack generation.

## Dependency direction

The presentation layer calls the existing application API. Core conversion
code does not import Tkinter or depend on GUI widgets. The GUI is imported only
when `gui()` is invoked, so CLI use remains independent of Tkinter startup.

## Refactoring rules

1. Preserve the public functions currently exposed by `spectrum_converter.py`.
2. Keep conversion output byte-for-byte stable unless a deliberate algorithm
   change is separately reviewed.
3. Extract cohesive responsibilities rather than creating one class per
   function.
4. Keep Spectrum memory formats and hardware constraints independent of the
   presentation layer.
5. Add regression tests around each extracted boundary before changing
   conversion algorithms.
