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
    parser.add_argument('-o','--output', help='Output folder (default: remembered export folder)')
    automation=parser.add_mutually_exclusive_group()
    automation.add_argument('--automatic',dest='automatic',action='store_true',help='Choose subject crop and image settings (default when no manual settings are supplied)')
    automation.add_argument('--manual',dest='automatic',action='store_false',help='Use manual framing and conversion controls')
    parser.set_defaults(automatic=None)
    parser.add_argument('--no-profiles',action='store_true',help='Analyse without saved crops/settings (already the default; retained for compatibility)')
    parser.add_argument('--mode', choices=('both','color','mono','portrait'))
    parser.add_argument('--portrait-preset', choices=tuple(PORTRAIT_PRESETS),
                        help='Select a manual portrait look')
    parser.add_argument('--fit', choices=('crop','contain','stretch'))
    parser.add_argument('--display', '--display-mode', choices=DISPLAY_MODES, default='multicolour',
                        help='Output mode (default: raster multicolour)')
    parser.add_argument('--machine', choices=('48k','128k'), default=None,
                        help='PAL target (default: 128k for raster/Gigascreen; standard 48k)')
    parser.add_argument('--contrast', type=float)
    parser.add_argument('--no-dither', action='store_true')
    parser.add_argument('--dither', choices=DITHER_MODES, help='Dithering method')
    parser.add_argument('--strength', type=float, help='Dithering strength, 0.0 to 1.5')
    parser.add_argument('--crop-box', nargs=4, type=int, metavar=('LEFT','TOP','RIGHT','BOTTOM'), help='Crop rectangle in source image pixels')
    parser.add_argument('--photo-metric', choices=('lab', 'rgb'))
    parser.add_argument('--photo-algorithm', choices=('existing', 'subcell'),
                        help='Perceptual palette selection (default: existing; subcell is experimental)')
    parser.add_argument('--photo-no-edge', action='store_true')
    parser.add_argument('--photo-no-denoise', action='store_true')
    parser.add_argument('--photo-detail', type=float)
    parser.add_argument('--photo-no-neighbours', action='store_true')
    parser.add_argument('--photo-linear-light', action='store_true')
    parser.add_argument('--focus-box', nargs=4, type=float, metavar=('LEFT','TOP','RIGHT','BOTTOM'),
                        help='Detail region in 256x192 output coordinates, for the perceptual look')
    parser.add_argument('--gigascreen-flicker', type=float, help='Gigascreen temporal penalty, 0..1 (default .06)')
    args = parser.parse_args(argv)
    manual_settings=any(value is not None for value in (args.mode,args.portrait_preset,args.fit,args.contrast,args.dither,args.strength,args.photo_metric,args.photo_algorithm,args.photo_detail,args.focus_box,args.gigascreen_flicker)) or any((args.no_dither,args.photo_no_edge,args.photo_no_denoise,args.photo_no_neighbours,args.photo_linear_light))
    automatic=not manual_settings if args.automatic is None else args.automatic
    if automatic and manual_settings:
        parser.error('--automatic chooses the look and adjustments; use --manual for explicit settings')
    if args.no_profiles and not automatic:
        parser.error('--no-profiles applies to automatic conversion')
    chosen_mode=args.mode or 'portrait'
    chosen_look=args.portrait_preset or 'photo'
    gigascreen_options = None
    if args.gigascreen_flicker is not None and args.display != 'gigascreen':
        parser.error('--gigascreen-flicker requires --display gigascreen')
    if args.display == 'gigascreen':
        if chosen_look == 'perceptual' and chosen_mode == 'portrait':
            parser.error('Perceptual photo currently supports Standard and Raster Multicolour only')
        try:
            if not automatic:
                gigascreen_options = api.GigascreenOptions(.06 if args.gigascreen_flicker is None else args.gigascreen_flicker)
        except ValueError as exc:
            parser.error(str(exc))
    has_photo_options = (args.photo_metric is not None or args.photo_algorithm is not None or args.photo_no_edge or args.photo_no_denoise
                         or args.photo_detail is not None or args.photo_no_neighbours
                         or args.photo_linear_light or args.focus_box is not None)
    perceptual = chosen_mode == 'portrait' and chosen_look == 'perceptual'
    if has_photo_options and not perceptual:
        parser.error('Photo options require --mode portrait --portrait-preset perceptual')
    photo_options = None
    if perceptual:
        try:
            photo_options = api.PhotoOptions(metric=args.photo_metric or 'lab',
                edge_aware=not args.photo_no_edge, denoise=not args.photo_no_denoise,
                detail=.6 if args.photo_detail is None else args.photo_detail,
                neighbourhood=not args.photo_no_neighbours, linear_light=args.photo_linear_light,
                focus_box=tuple(args.focus_box) if args.focus_box is not None else None,
                palette_algorithm=args.photo_algorithm or 'existing')
        except ValueError as exc:
            parser.error(str(exc))
    if not args.images:
        gui()
    else:
        for item in (matched for pattern in args.images for matched in (glob.glob(pattern) or [pattern])):
            try:
                for path in convert(item, args.output, args.mode, args.fit, 1. if args.contrast is None else args.contrast,
                                    'None' if args.no_dither else args.dither, 1. if args.strength is None else args.strength,
                                    args.crop_box, args.portrait_preset, args.display, args.machine,
                                    photo_options=photo_options, gigascreen_options=gigascreen_options,automatic=automatic,
                                    use_profiles=False):
                    print(path)
            except Exception as exc:
                print(f'ERROR: {item}: {exc}', file=sys.stderr)
                return 1
    return 0
