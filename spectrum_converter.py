#!/usr/bin/env python3
"""Compatibility facade and script entry point for Spectrum Image Converter."""
import sys
try:
    from application.api import *
except ModuleNotFoundError as exc:
    if exc.name == 'PIL':
        sys.exit('Pillow is required. Install with: py -m pip install Pillow')
    raise


def gui():
    from presentation.gui import gui as run_gui
    return run_gui(api=sys.modules[__name__])


def main(argv=None):
    from presentation.cli import main as run_cli
    return run_cli(argv, api=sys.modules[__name__])


if __name__ == '__main__':
    sys.exit(main())
