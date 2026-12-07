"""Command-line presentation."""
import argparse
import glob
import sys


def main(argv=None, api=None):
    if api is None:
        from application import api
    convert, gui = api.convert, api.gui
    PORTRAIT_PRESETS, DISPLAY_MODES, DITHER_MODES = api.PORTRAIT_PRESETS, api.DISPLAY_MODES, api.DITHER_MODES
    parser = argparse.ArgumentParser(description='Offline image to ZX Spectrum standard or multicolour snapshots and developer packs.')
    parser.add_argument('images', nargs='*', help='Input images; omit to start the GUI.')
    parser.add_argument('-o','--output', help='Output folder (default: alongside each input)')
    parser.add_argument('--mode', choices=('both','color','mono','portrait'), default='both')
    parser.add_argument('--portrait-preset', choices=tuple(PORTRAIT_PRESETS), default='photo',
                        help='Portrait colour look (default: photo)')
    parser.add_argument('--fit', choices=('crop','contain','stretch'), default='crop')
    parser.add_argument('--display', '--display-mode', choices=DISPLAY_MODES, default='standard',
                        help='Standard 8x8 or NIRVANA+ 8x2 multicolour display')
    parser.add_argument('--machine', choices=('48k','128k'), default='48k',
                        help='PAL multicolour target (standard snapshots are always 48k)')
    parser.add_argument('--contrast', type=float, default=1.0)
    parser.add_argument('--no-dither', action='store_true')
    parser.add_argument('--dither', choices=DITHER_MODES, help='Dithering method')
    parser.add_argument('--strength', type=float, default=1.0, help='Dithering strength, 0.0 to 1.5')
    parser.add_argument('--crop-box', nargs=4, type=int, metavar=('LEFT','TOP','RIGHT','BOTTOM'), help='Crop rectangle in source image pixels')
    args = parser.parse_args(argv)
    if not args.images:
        gui()
    else:
        for item in (matched for pattern in args.images for matched in (glob.glob(pattern) or [pattern])):
            try:
                for path in convert(item, args.output, args.mode, args.fit, args.contrast, 'None' if args.no_dither else args.dither, args.strength, args.crop_box, args.portrait_preset, args.display, args.machine):
                    print(path)
            except Exception as exc:
                print(f'ERROR: {item}: {exc}', file=sys.stderr)
                return 1
    return 0
