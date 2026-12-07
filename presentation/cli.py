"""Command-line presentation."""
import argparse
import glob
import sys


def main(argv=None, api=None):
    if api is None:
        from application import api
    convert, gui = api.convert, api.gui
    PORTRAIT_PRESETS, DISPLAY_MODES, DITHER_MODES = api.PORTRAIT_PRESETS, api.DISPLAY_MODES, api.DITHER_MODES
    parser = argparse.ArgumentParser(description='Offline image to ZX Spectrum standard, raster multicolour or Gigascreen snapshots and developer packs.')
    parser.add_argument('images', nargs='*', help='Input images; omit to start the GUI.')
    parser.add_argument('-o','--output', help='Output folder (default: alongside each input)')
    parser.add_argument('--mode', choices=('both','color','mono','portrait'), default='both')
    parser.add_argument('--portrait-preset', choices=tuple(PORTRAIT_PRESETS), default='photo',
                        help='Portrait colour look (default: photo)')
    parser.add_argument('--fit', choices=('crop','contain','stretch'), default='crop')
    parser.add_argument('--display', '--display-mode', choices=DISPLAY_MODES, default='standard',
                        help='Standard 8x8, raster 8x2, or 128K temporal Gigascreen')
    parser.add_argument('--machine', choices=('48k','128k'), default=None,
                        help='PAL target (default: Gigascreen 128k, otherwise 48k)')
    parser.add_argument('--contrast', type=float, default=1.0)
    parser.add_argument('--no-dither', action='store_true')
    parser.add_argument('--dither', choices=DITHER_MODES, help='Dithering method')
    parser.add_argument('--strength', type=float, default=1.0, help='Dithering strength, 0.0 to 1.5')
    parser.add_argument('--crop-box', nargs=4, type=int, metavar=('LEFT','TOP','RIGHT','BOTTOM'), help='Crop rectangle in source image pixels')
    parser.add_argument('--photo-metric', choices=('lab', 'rgb'))
    parser.add_argument('--photo-no-edge', action='store_true')
    parser.add_argument('--photo-no-denoise', action='store_true')
    parser.add_argument('--photo-detail', type=float)
    parser.add_argument('--photo-no-neighbours', action='store_true')
    parser.add_argument('--photo-linear-light', action='store_true')
    parser.add_argument('--focus-box', nargs=4, type=float, metavar=('LEFT','TOP','RIGHT','BOTTOM'),
                        help='Detail region in 256x192 output coordinates, for the perceptual look')
    parser.add_argument('--gigascreen-flicker', type=float, help='Gigascreen temporal penalty, 0..1 (default .06)')
    args = parser.parse_args(argv)
    gigascreen_options = None
    if args.gigascreen_flicker is not None and args.display != 'gigascreen':
        parser.error('--gigascreen-flicker requires --display gigascreen')
    if args.display == 'gigascreen':
        if args.portrait_preset == 'perceptual' and args.mode == 'portrait':
            parser.error('Perceptual photo currently supports Standard and Raster Multicolour only')
        try:
            gigascreen_options = api.GigascreenOptions(.06 if args.gigascreen_flicker is None else args.gigascreen_flicker)
        except ValueError as exc:
            parser.error(str(exc))
    has_photo_options = (args.photo_metric is not None or args.photo_no_edge or args.photo_no_denoise
                         or args.photo_detail is not None or args.photo_no_neighbours
                         or args.photo_linear_light or args.focus_box is not None)
    perceptual = args.mode == 'portrait' and args.portrait_preset == 'perceptual'
    if has_photo_options and not perceptual:
        parser.error('Photo options require --mode portrait --portrait-preset perceptual')
    photo_options = None
    if perceptual:
        try:
            photo_options = api.PhotoOptions(metric=args.photo_metric or 'lab',
                edge_aware=not args.photo_no_edge, denoise=not args.photo_no_denoise,
                detail=.6 if args.photo_detail is None else args.photo_detail,
                neighbourhood=not args.photo_no_neighbours, linear_light=args.photo_linear_light,
                focus_box=tuple(args.focus_box) if args.focus_box is not None else None)
        except ValueError as exc:
            parser.error(str(exc))
    if not args.images:
        gui()
    else:
        for item in (matched for pattern in args.images for matched in (glob.glob(pattern) or [pattern])):
            try:
                for path in convert(item, args.output, args.mode, args.fit, args.contrast, 'None' if args.no_dither else args.dither, args.strength, args.crop_box, args.portrait_preset, args.display, args.machine, photo_options=photo_options, gigascreen_options=gigascreen_options):
                    print(path)
            except Exception as exc:
                print(f'ERROR: {item}: {exc}', file=sys.stderr)
                return 1
    return 0
