"""Tkinter presentation layer for Spectrum Image Converter.

The GUI owns widgets, interaction state and preview scheduling. Conversion and
file-generation behaviour remains in the application/core modules.
"""

def gui(api=None):
    # Import at invocation time to keep the presentation layer out of the
    # command-line startup path and avoid an import cycle with the compatibility
    # facade in spectrum_converter.py.
    import tkinter as tk
    from tkinter import filedialog, messagebox, ttk
    from concurrent.futures import ThreadPoolExecutor
    from queue import Queue,Empty
    from PIL import Image, ImageOps, ImageTk

    from pathlib import Path
    if api is None:
        from application import api
    DITHER_MODES, HEIGHT, WIDTH = api.DITHER_MODES, api.HEIGHT, api.WIDTH
    PORTRAIT_PRESETS = api.PORTRAIT_PRESETS
    convert, display_size = api.convert, api.display_size
    load_folder_locations, save_folder_locations = api.load_folder_locations, api.save_folder_locations
    prepare_source_image, render_prepared = api.prepare_source_image, api.render_prepared

    root = tk.Tk()
    root.title('Spectrum Image Converter')
    root.geometry(f'{min(1360, root.winfo_screenwidth()-60)}x{min(850, root.winfo_screenheight()-80)}')
    root.minsize(1060, 700)
    root.configure(bg='#f3f5f8')
    style = ttk.Style(root)
    if 'clam' in style.theme_names():
        style.theme_use('clam')
    style.configure('.', font=('Segoe UI', 10))
    style.configure('TFrame', background='#f3f5f8')
    style.configure('TLabel', background='#f3f5f8', foreground='#243247')
    style.configure('Card.TFrame', background='white')
    style.configure('Card.TLabel', background='white')
    style.configure('Disabled.TLabel', foreground='#8b96a6', background='white')
    style.map('TCombobox', foreground=[('disabled', '#8b96a6')],
              fieldbackground=[('disabled', '#edf0f4'), ('readonly', 'white')])
    style.configure('Muted.TLabel', foreground='#65748b', background='white', font=('Segoe UI', 9))
    style.configure('Title.TLabel', font=('Segoe UI', 20, 'bold'))
    style.configure('Section.TLabel', font=('Segoe UI', 11, 'bold'), background='white')
    style.configure('TCheckbutton', background='white')
    style.configure('TButton', padding=(12, 7))
    style.configure('Primary.TButton', foreground='white', background='#2159a8', padding=(18, 9))
    style.map('Primary.TButton', background=[('disabled', '#b5c1d1'), ('active', '#184783')])

    modes = {'Portrait': 'portrait', 'Colour': 'color',
             'Monochrome': 'mono', 'Colour + monochrome': 'both'}
    display_labels = {'Standard (8x8)': 'standard', 'Raster Multicolour (8x2)': 'multicolour', 'Gigascreen (128K)': 'gigascreen'}
    machine_labels = {'48K PAL': '48k', '128K PAL': '128k'}
    display = tk.StringVar(value='Raster Multicolour (8x2)')
    machine_target = tk.StringVar(value='128K PAL')
    automatic_settings = tk.BooleanVar(value=True)
    automatic_crop = None
    automatic_hint = tk.StringVar(value='Crop and image settings will be chosen automatically.')
    photo_metric = tk.StringVar(value='Lab / Delta E 2000')
    photo_algorithm_labels = {'Existing': 'existing', 'Sub-cell (experimental)': 'subcell'}
    photo_algorithm = tk.StringVar(value='Existing')
    photo_edge = tk.BooleanVar(value=True)
    photo_denoise = tk.BooleanVar(value=True)
    photo_detail = tk.DoubleVar(value=.6)
    photo_detail_text = tk.StringVar()
    photo_neighbours = tk.BooleanVar(value=True)
    photo_linear = tk.BooleanVar(value=False)
    mark_focus = tk.BooleanVar(value=False)
    focus_hint = tk.StringVar(value='No detail region selected.')
    photo_focus = None
    focus_drag = None
    giga_tradeoff = tk.StringVar(value='Balanced')
    giga_view = tk.StringVar(value='Blended estimate')
    giga_levels = {'More colours':0.0, 'Balanced':.06,
        'Reduced flicker (0.12)':.12, 'Reduced flicker (0.15)':.15,
        'Reduced flicker (0.18)':.18, 'Reduced flicker (0.20)':.2,
        'Reduced flicker (0.22)':.22, 'Reduced flicker (0.24)':.24,
        'Less flicker':.3}
    giga_phase = 0
    display_hint = tk.StringVar()
    fits = {'Crop to fill': 'crop', 'Fit whole image': 'contain', 'Stretch to fill': 'stretch'}
    mode = tk.StringVar(value='Portrait')
    preset_labels = {label: key for key, (label, hint) in PORTRAIT_PRESETS.items()}
    portrait_preset = tk.StringVar(value=PORTRAIT_PRESETS['photo'][0])
    fit = tk.StringVar(value='Fit whole image')
    dither = tk.StringVar(value='Floyd-Steinberg')
    strength = tk.DoubleVar(value=100)
    contrast = tk.DoubleVar(value=1.0)
    manual = tk.BooleanVar(value=False)
    auto = tk.BooleanVar(value=True)
    preview_style = tk.StringVar(value='Colour')
    filename = tk.StringVar(value='Choose a photo to get started')
    locations = load_folder_locations()
    input_path = locations['input_dir']
    destination = tk.StringVar(value=str(locations['output_dir']))
    status = tk.StringVar(value='Open an image to begin.')
    preview_status = tk.StringVar(value='No image loaded')
    mode_hint = tk.StringVar()
    frame_hint = tk.StringVar()
    strength_text = tk.StringVar()
    contrast_text = tk.StringVar()
    image = None
    source_path = None
    output_path = locations['output_dir']
    crop = None
    drag = None
    scale = 1.0
    offset = (0, 0)
    source_photo = None
    preview_photo = None
    preview_image = None
    revision = 0
    rendered_revision = -1
    debounce = None
    pending = None
    future = None
    future_revision = None
    closed = False
    exporting = False
    export_future = None
    progress_updates = Queue()
    executor = ThreadPoolExecutor(max_workers=1, thread_name_prefix='spectrum-preview')

    def active_size():
        return display_size(display_labels[display.get()])

    def crop_box():
        return tuple(round(v) for v in crop) if manual.get() and crop else None

    def photo_settings():
        if automatic_settings.get() or display_labels[display.get()] == 'gigascreen' or modes[mode.get()] != 'portrait' or preset_labels[portrait_preset.get()] != 'perceptual':
            return None
        return api.PhotoOptions(metric='lab' if photo_metric.get().startswith('Lab') else 'rgb',
            edge_aware=photo_edge.get(), denoise=photo_denoise.get(), detail=photo_detail.get(),
            neighbourhood=photo_neighbours.get(), linear_light=photo_linear.get(), focus_box=photo_focus,
            palette_algorithm=photo_algorithm_labels[photo_algorithm.get()])

    def giga_settings():
        return api.GigascreenOptions(giga_levels[giga_tradeoff.get()]) if display_labels[display.get()] == 'gigascreen' else None

    def settings():
        return (modes[mode.get()], fits[fit.get()], contrast.get(), dither.get(),
                strength.get()/100, crop_box(), preview_style.get(), preset_labels[portrait_preset.get()], display_labels[display.get()], photo_settings(), giga_settings(), automatic_settings.get())

    def render(im, values, render_revision):
        variant, framing, adjustment, method, amount, box, which, look, screen_mode, photo_options, giga_options, automatic = values
        if automatic:
            return api.select_automatic(im,screen_mode,box,
                progress=lambda update:progress_updates.put((render_revision,update))).preview
        prepared = prepare_source_image(im, variant, framing, adjustment, box, look, screen_mode, photo_options, giga_options)
        selected = ('mono' if which == 'Monochrome' else 'color') if variant == 'both' else variant
        return render_prepared(prepared, selected, method, amount, look, screen_mode, giga_options)[1]

    def set_enabled(widget, enabled, readonly=False):
        widget.configure(state=('readonly' if readonly else 'normal') if enabled else 'disabled')

    def update_controls():
        automatic = automatic_settings.get()
        native = display_labels[display.get()] == 'multicolour'
        giga = display_labels[display.get()] == 'gigascreen'
        target_frame.grid() if native or giga else target_frame.grid_remove()
        machine_picker.grid() if native else machine_picker.grid_remove()
        giga_machine_label.grid() if giga else giga_machine_label.grid_remove()
        set_enabled(machine_picker, native, True)
        giga_controls.grid() if giga else giga_controls.grid_remove()
        set_enabled(giga_tradeoff_picker, giga and not automatic, True)
        giga_preview_picker.grid() if giga else giga_preview_picker.grid_remove()
        set_enabled(giga_preview_picker, giga, True)
        preset_picker.configure(values=tuple(label for label,key in preset_labels.items()
                                             if not (giga and key == 'perceptual')))
        display_hint.set('128K PAL | 256 x 192 | Alternating frames can visibly flicker.' if giga
                         else 'Powered by NIRVANA+ | 256 x 184; top 8 lines reserved.' if native
                         else '256 x 192; two colours per 8 x 8 cell.')
        export_button.configure(text='Export SNA + developer pack' if native or giga else 'Export .SNA + .SCR + PNG')
        portrait = automatic or modes[mode.get()] == 'portrait'
        set_enabled(mode_picker,not automatic,True)
        photo_detail_text.set(f'Detail enhancement: {photo_detail.get():.2f}')
        perceptual = not automatic and not giga and portrait and preset_labels[portrait_preset.get()] == 'perceptual'
        photo_frame.grid() if perceptual else photo_frame.grid_remove()
        for widget in photo_widgets:
            set_enabled(widget, perceptual, widget.winfo_class() == 'TCombobox')
        set_enabled(clear_focus_button, perceptual and photo_focus is not None)
        set_enabled(focus_check, perceptual and image is not None)
        set_enabled(preset_picker, portrait and not automatic, True)
        if portrait and not automatic:
            preset_frame.grid()
        else:
            preset_frame.grid_remove()
        for widget in adjustment_widgets:
            widget.grid_remove() if portrait else widget.grid()
        set_enabled(dither_picker, not portrait, True)
        set_enabled(strength_slider, not portrait and dither.get() != 'None')
        set_enabled(contrast_slider, not portrait)
        dither_label.configure(style='Disabled.TLabel' if portrait else 'Card.TLabel')
        strength_label.configure(style='Disabled.TLabel' if portrait or dither.get() == 'None' else 'Card.TLabel')
        contrast_label.configure(style='Disabled.TLabel' if portrait else 'Card.TLabel')
        strength_text.set('Preset-defined' if portrait else 'Off' if dither.get() == 'None' else f'{strength.get():.0f}%')
        contrast_text.set('Preset-defined' if portrait else f'{contrast.get():.2f} x')
        set_enabled(fit_picker, not manual.get() and not automatic, True)
        set_enabled(manual_check, image is not None)
        set_enabled(reset_button, image is not None and manual.get())
        set_enabled(update_button, image is not None and not exporting and
                    (not auto.get() or preview_status.get()=='Preview failed'))
        set_enabled(export_button, image is not None and not exporting)
        set_enabled(preview_picker, not automatic and modes[mode.get()] == 'both', True)
        if not automatic and modes[mode.get()] == 'both':
            preview_picker.grid()
        else:
            preview_picker.grid_remove()
        mode_hint.set(automatic_hint.get() if automatic else PORTRAIT_PRESETS[preset_labels[portrait_preset.get()]][1] if portrait
                      else 'Adjust dithering and contrast below. Both versions are exported.' if modes[mode.get()] == 'both'
                      else 'Adjust dithering and contrast below.')
        frame_hint.set(('Drag to frame the subject; Shift-drag draws a new crop. Reset keeps the whole image.' if automatic else
                        'Drag inside the green rectangle to move it; Shift-drag draws a new crop matching the display.') if manual.get()
                       else 'Chooses a subject crop and preserves its proportions. Uncertain scenes keep the whole image.' if automatic
                       else {'crop': 'Fills the screen without stretching; trims the edges.',
                             'contain': 'Keeps the complete photo and its shape; adds black bars.',
                             'stretch': 'Keeps the complete photo; changes its shape to fill the screen.'}[fits[fit.get()]])

    def draw_source(event=None):
        nonlocal source_photo, scale, offset
        source_canvas.delete('all')
        width, height = source_canvas.winfo_width(), source_canvas.winfo_height()
        if image is None:
            source_canvas.create_text(width/2, height/2, text='Open an image\nto see the source',
                                      fill='#91a0b6', font=('Segoe UI', 13), justify='center')
            return
        scale = min(max(1, width-24)/image.width, max(1, height-24)/image.height)
        sw, sh = max(1, round(image.width*scale)), max(1, round(image.height*scale))
        offset = ((width-sw)/2, (height-sh)/2)
        source_photo = ImageTk.PhotoImage(image.resize((sw, sh), Image.Resampling.LANCZOS))
        source_canvas.create_image(*offset, image=source_photo, anchor='nw')
        box = crop if manual.get() else automatic_crop if automatic_settings.get() else None
        if box is None and not automatic_settings.get() and fits[fit.get()] == 'crop':
            w, h = image.size
            ratio = active_size()[0]/active_size()[1]
            cw, ch = min(w, h*ratio), min(h, w/ratio)
            bias = .38 if modes[mode.get()] == 'portrait' else .5
            box = ((w-cw)/2, (h-ch)*bias, (w+cw)/2, (h-ch)*bias+ch)
        if box:
            x0, y0, x1, y1 = box
            color = '#47ee9d' if manual.get() else '#74b9ff'
            source_canvas.create_rectangle(offset[0]+x0*scale, offset[1]+y0*scale,
                offset[0]+x1*scale, offset[1]+y1*scale, outline=color, width=2, dash=(7, 4))

    def draw_preview(event=None):
        nonlocal preview_photo
        preview_canvas.delete('all')
        w, h = preview_canvas.winfo_width(), preview_canvas.winfo_height()
        if preview_image is None:
            text=preview_status.get() if image is not None else 'Your Spectrum preview\nwill appear here'
            preview_canvas.create_text(w/2, h/2, text=text,width=max(1,w-32),
                                       fill='#91a0b6', font=('Segoe UI', 13), justify='center')
            return
        factor = max(0.1, min(4, max(1,w-20)/WIDTH, max(1,h-20)/HEIGHT))
        shown = preview_image
        frames = preview_image.info.get('_gigascreen_frames')
        if display_labels[display.get()] == 'gigascreen' and frames:
            if giga_view.get() == 'Frame A':
                shown = frames[0]
            elif giga_view.get() == 'Frame B':
                shown = frames[1]
            elif giga_view.get() == 'Alternating frames':
                shown = frames[giga_phase]
        preview_photo = ImageTk.PhotoImage(shown.resize(
            (max(1,round(WIDTH*factor)), max(1,round(HEIGHT*factor))), Image.Resampling.NEAREST))
        preview_canvas.create_image(w/2, h/2, image=preview_photo)
        if photo_focus and photo_settings() is not None:
            left, top, right, bottom = photo_focus
            ox, oy = (w-WIDTH*factor)/2, (h-HEIGHT*factor)/2
            preview_canvas.create_rectangle(ox+left*factor, oy+top*factor,
                ox+right*factor, oy+bottom*factor, outline='#47ee9d', width=2)

    def animate_gigascreen():
        nonlocal giga_phase
        if closed:
            return
        if (display_labels[display.get()] == 'gigascreen' and giga_view.get() == 'Alternating frames'
            and preview_image is not None and '_gigascreen_frames' in preview_image.info):
            giga_phase ^= 1
            draw_preview()
        root.after(20, animate_gigascreen)

    def focus_position(event):
        if not mark_focus.get() or photo_settings() is None or preview_image is None:
            return None
        w, h = preview_canvas.winfo_width(), preview_canvas.winfo_height()
        factor = max(.1, min(4, max(1,w-20)/WIDTH, max(1,h-20)/HEIGHT))
        x, y = (event.x-(w-WIDTH*factor)/2)/factor, (event.y-(h-HEIGHT*factor)/2)/factor
        return max(0,min(256,x)), max(8 if display_labels[display.get()] == 'multicolour' else 0,min(192,y))

    def focus_down(event):
        nonlocal focus_drag
        focus_drag = focus_position(event)

    def focus_up(event):
        nonlocal photo_focus, focus_drag
        end = focus_position(event)
        if focus_drag is not None and end is not None:
            left, right = sorted((focus_drag[0], end[0]))
            top, bottom = sorted((focus_drag[1], end[1]))
            if right-left >= 2 and bottom-top >= 2:
                photo_focus = tuple(round(v, 1) for v in (left, top, right, bottom))
                focus_hint.set('Detail region: '+', '.join(str(round(v)) for v in photo_focus))
                settings_changed()
                draw_preview()
        focus_drag = None

    def clear_focus():
        nonlocal photo_focus
        photo_focus = None
        focus_hint.set('No detail region selected.')
        settings_changed()
        draw_preview()

    def start_pending():
        nonlocal future, future_revision, pending
        if closed or exporting or future is not None or pending is None:
            return
        future_revision, im, values = pending
        pending = None
        future = executor.submit(render, im, values, future_revision)
        preview_status.set('Choosing crop and image settings...' if automatic_settings.get() else 'Rendering selected look...')
        status.set('Analysing and comparing settings locally...' if automatic_settings.get() else 'Rendering locally. You can keep adjusting the controls.')
        preview_progress.stop()
        preview_progress.configure(mode='indeterminate')
        preview_progress.grid()
        preview_progress.start(75)
        update_controls()
        draw_preview()

    def request_preview():
        nonlocal debounce, pending
        debounce = None
        if image is None or closed:
            return
        pending = (revision, image.copy(), settings())
        start_pending()

    def cancel_debounce():
        nonlocal debounce
        if debounce is not None:
            root.after_cancel(debounce)
            debounce = None

    def settings_changed(*args, immediate=False):
        nonlocal revision, pending, debounce, automatic_crop
        automatic_crop = None
        revision += 1
        pending = None
        cancel_debounce()
        if image is not None:
            preview_status.set('Preview out of date')
        update_controls()
        draw_source()
        if image is not None:
            if auto.get():
                if immediate:
                    request_preview()
                else:
                    debounce = root.after(400, request_preview)
                    status.set('Preview will update when you finish adjusting.')
            else:
                status.set('Settings changed. Click Update preview to see the result.')

    def display_changed(*args):
        nonlocal crop
        if display_labels[display.get()] == 'gigascreen' and preset_labels[portrait_preset.get()] == 'perceptual':
            portrait_preset.set(PORTRAIT_PRESETS['photo'][0])
        if image is not None and crop is not None and not automatic_settings.get():
            x0,y0,x1,y1 = crop
            ratio = active_size()[0]/active_size()[1]
            width = min(x1-x0, (y1-y0)*ratio)
            height = width/ratio
            cx,cy = (x0+x1)/2,(y0+y1)/2
            crop = clamp_box((cx-width/2,cy-height/2,cx+width/2,cy+height/2))
        settings_changed()

    def auto_changed():
        nonlocal pending
        update_controls()
        cancel_debounce()
        if auto.get() and image is not None and rendered_revision != revision:
            request_preview()
        elif not auto.get():
            pending = None
            if rendered_revision != revision and image is not None:
                preview_status.set('Preview out of date')
                status.set('Auto update is off. Click Update preview after making changes.')

    def mode_changed(*args):
        settings_changed()
        controls_canvas.yview_moveto(0)
        root.after_idle(lambda: controls_canvas.yview_moveto(0) if not closed else None)

    def manual_update():
        if (auto.get() and preview_status.get()!='Preview failed') or image is None or exporting:
            return
        cancel_debounce()
        request_preview()

    def poll():
        nonlocal future, rendered_revision, preview_image, exporting, export_future, automatic_crop
        if closed:
            return
        while True:
            try:
                progress_revision,update=progress_updates.get_nowait()
            except Empty:
                break
            if progress_revision!=revision or rendered_revision==revision:
                continue
            if update['stage']=='render':
                done,total=update['completed'],update['total']
                preview_progress.stop()
                preview_progress.configure(mode='determinate',maximum=total,value=done)
                preview_status.set(f'Comparing settings ({done}/{total}) — provisional preview')
                progress_crop=update.get('crop_box')
                if progress_crop!=automatic_crop:
                    automatic_crop=progress_crop
                    draw_source()
                if update.get('preview') is not None:
                    preview_image=update['preview']
                draw_preview()
                if not exporting:
                    status.set(f'Choosing the best settings: {done} of {total} compared. Final preview will update automatically.')
        if future is not None and future.done():
            completed, completed_revision = future, future_revision
            future = None
            preview_progress.stop()
            preview_progress.grid_remove()
            try:
                result = completed.result()
                if completed_revision == revision:
                    preview_image = result
                    rendered_revision = completed_revision
                    choice=result.info.get('_automatic_selection')
                    if choice:
                        automatic_crop=choice['crop_box']
                        extra=('; detail '+str(choice['photo_options']['detail']) if choice.get('photo_options') else '')
                        if choice.get('gigascreen_flicker') is not None:
                            extra+='; flicker penalty '+str(choice['gigascreen_flicker'])
                        reason=choice['framing'].replace('whole-image','whole image kept').replace('background-separated subject','subject crop')
                        automatic_hint.set('Automatic: '+PORTRAIT_PRESETS[choice['preset']][0]+extra+'; '+reason+'.')
                        update_controls()
                        draw_source()
                    draw_preview()
                    preview_status.set('Preview up to date')
                    if not exporting:
                        status.set(('Ready to export 128K Gigascreen SNA, both frames and developer pack.'
                                      if display_labels[display.get()] == 'gigascreen'
                                      else 'Ready to export multicolour SNA, IFL, previews and developer pack.'
                                      if display_labels[display.get()] == 'multicolour'
                                      else 'Ready to export .SNA, .SCR and PNG files.'))
                    update_controls()
            except Exception as exc:
                if completed_revision == revision:
                    preview_status.set('Preview failed')
                    status.set(f'Preview failed: {exc}. Click Update preview to retry.')
                    draw_preview()
                    update_controls()
            start_pending()
        if export_future is not None and export_future.done():
            completed_export = export_future
            export_future = None
            exporting = False
            update_controls()
            try:
                paths = completed_export.result()
                status.set(f'Exported {len(paths)} files to {paths[0].parent}')
                messagebox.showinfo('Export complete', 'Saved to:\n'+str(paths[0].parent)+'\n\n'+
                                    '\n'.join(p.name for p in paths), parent=root)
            except Exception as exc:
                status.set('Export failed.')
                messagebox.showerror('Export failed', str(exc), parent=root)
            if auto.get() and rendered_revision != revision:
                request_preview()
        root.after(60, poll)

    def reset_crop(notify=True):
        nonlocal crop
        if image is None:
            return
        w, h = image.size
        if automatic_settings.get():
            crop=(0,0,w,h)
            if notify:
                settings_changed()
            else:
                draw_source()
            return
        ratio = active_size()[0]/active_size()[1]
        cw, ch = min(w, h*ratio), min(h, w/ratio)
        crop = ((w-cw)/2, (h-ch)/2, (w+cw)/2, (h+ch)/2)
        if notify:
            settings_changed()
        else:
            draw_source()

    def position(event):
        return (max(0, min(image.width, (event.x-offset[0])/scale)),
                max(0, min(image.height, (event.y-offset[1])/scale)))

    def clamp_box(box):
        x0, y0, x1, y1 = box
        w, h = min(image.width, x1-x0), min(image.height, y1-y0)
        x0, y0 = max(0, min(image.width-w, x0)), max(0, min(image.height-h, y0))
        return (x0, y0, x0+w, y0+h)

    def crop_down(event):
        nonlocal drag
        if image is None or not manual.get():
            return
        x, y = position(event)
        whole=automatic_settings.get() and crop and tuple(crop)==(0,0,image.width,image.height)
        redraw=whole or bool(event.state & 1)
        kind = 'move' if crop and not redraw and crop[0] <= x <= crop[2] and crop[1] <= y <= crop[3] else 'new'
        drag = (kind, x, y, crop)

    def crop_move(event):
        nonlocal crop
        if drag is None or image is None or not manual.get():
            return
        kind, sx, sy, old = drag
        x, y = position(event)
        if kind == 'move':
            dx, dy = x-sx, y-sy
            crop = clamp_box((old[0]+dx, old[1]+dy, old[2]+dx, old[3]+dy))
        else:
            if automatic_settings.get():
                if abs(x-sx)<2 or abs(y-sy)<2:
                    return
                crop=clamp_box((min(x,sx),min(y,sy),max(x,sx),max(y,sy)))
                settings_changed()
                return
            ratio = active_size()[0]/active_size()[1]
            width = min(abs(x-sx), abs(y-sy)*ratio)
            if width < 2:
                return
            height = width/ratio
            x0, y0 = sx if x >= sx else sx-width, sy if y >= sy else sy-height
            crop = clamp_box((x0, y0, x0+width, y0+height))
        settings_changed()

    def crop_up(event):
        nonlocal drag
        drag = None

    def open_image():
        nonlocal image, source_path, preview_image, drag, input_path, photo_focus, focus_drag, automatic_crop
        path = filedialog.askopenfilename(title='Open an image', initialdir=str(input_path), filetypes=[
            ('Images', '*.jpg *.jpeg *.png *.bmp *.webp *.gif'), ('All files', '*.*')])
        if not path:
            return
        try:
            with Image.open(path) as original:
                loaded = ImageOps.exif_transpose(original).convert('RGB')
            image, source_path, drag = loaded, Path(path), None
            automatic_crop = None
            automatic_hint.set('Crop and image settings will be chosen automatically.')
            photo_focus, focus_drag = None, None
            focus_hint.set('No detail region selected.')
            filename.set(f'{source_path.name}  |  {image.width} x {image.height}')
            preview_image = None
            draw_preview()
            reset_crop(False)
            settings_changed(immediate=True)
            input_path = source_path.parent
            remember_locations()
        except Exception as exc:
            messagebox.showerror('Cannot open image', str(exc), parent=root)

    def remember_locations():
        try:
            save_folder_locations(input_path, output_path)
        except OSError as exc:
            status.set(f'Folders could not be remembered: {exc}')

    def choose_output():
        nonlocal output_path
        path = filedialog.askdirectory(title='Choose export folder', initialdir=str(output_path))
        if path:
            output_path = Path(path)
            destination.set(str(output_path))
            remember_locations()

    def export():
        nonlocal exporting, pending, export_future
        if image is None or exporting:
            return
        exporting = True
        cancel_debounce()
        pending = None
        update_controls()
        status.set('Exporting picture files in the background...')
        target=('128k' if display_labels[display.get()] == 'gigascreen' else
                machine_labels[machine_target.get()] if display_labels[display.get()] == 'multicolour' else '48k')
        if automatic_settings.get():
            export_future=executor.submit(convert,source_path,output_path,crop_box=crop_box(),
                display_mode=display_labels[display.get()],machine=target,automatic=True)
        else:
            export_future = executor.submit(convert, source_path, output_path,
                modes[mode.get()], fits[fit.get()], contrast.get(), dither.get(),
                strength.get()/100, crop_box(), portrait_preset=preset_labels[portrait_preset.get()],
                display_mode=display_labels[display.get()],machine=target,
                photo_options=photo_settings(), gigascreen_options=giga_settings(),automatic=False)

    def close():
        nonlocal closed, pending
        closed = True
        pending = None
        cancel_debounce()
        preview_progress.stop()
        executor.shutdown(wait=False, cancel_futures=True)
        for timer in root.tk.call('after','info'):
            root.after_cancel(timer)
        root.destroy()

    root.columnconfigure(0, weight=1)
    root.rowconfigure(1, weight=1)
    header = ttk.Frame(root, padding=(20, 16, 20, 12))
    header.grid(row=0, column=0, sticky='ew')
    header.columnconfigure(0, weight=1)
    ttk.Label(header, text='Spectrum Image Converter', style='Title.TLabel').grid(row=0, column=0, sticky='w')
    ttk.Button(header, text='Open image...', command=open_image).grid(row=0, column=1, rowspan=2, padx=(12,0))
    ttk.Label(header, textvariable=filename).grid(row=1, column=0, sticky='w', pady=(5,0))
    body = ttk.Frame(root, padding=(20,0,20,0))
    body.grid(row=1, column=0, sticky='nsew')
    body.columnconfigure(1, weight=1)
    body.rowconfigure(0, weight=1)
    controls_panel = ttk.Frame(body, style='Card.TFrame')
    controls_panel.grid(row=0, column=0, sticky='ns', padx=(0,14))
    controls_panel.rowconfigure(0, weight=1)
    controls_canvas = tk.Canvas(controls_panel, bg='white', highlightthickness=0, width=300)
    controls_canvas.grid(row=0, column=0, sticky='ns')
    controls_scrollbar = ttk.Scrollbar(controls_panel, orient='vertical', command=controls_canvas.yview)
    controls_scrollbar.grid(row=0, column=1, sticky='ns')
    controls_canvas.configure(yscrollcommand=controls_scrollbar.set)
    sidebar = ttk.Frame(controls_canvas, style='Card.TFrame', padding=16)
    sidebar_window = controls_canvas.create_window(0, 0, window=sidebar, anchor='nw')
    def resize_controls(event=None):
        controls_canvas.itemconfigure(sidebar_window, width=controls_canvas.winfo_width())
        controls_canvas.configure(scrollregion=controls_canvas.bbox('all'))
        if sidebar.winfo_reqheight() > controls_canvas.winfo_height():
            controls_scrollbar.grid()
        else:
            controls_scrollbar.grid_remove()
            controls_canvas.yview_moveto(0)
    sidebar.bind('<Configure>', resize_controls)
    controls_canvas.bind('<Configure>', resize_controls)

    def scroll_controls(event):
        widget = event.widget
        while widget is not None:
            if widget == controls_panel:
                if sidebar.winfo_reqheight() > controls_canvas.winfo_height():
                    controls_canvas.yview_scroll(-int(event.delta/120), 'units')
                return 'break'
            widget = getattr(widget, 'master', None)
    root.bind('<MouseWheel>', scroll_controls)
    sidebar.columnconfigure(0, weight=1)
    ttk.Label(sidebar, text='Conversion', style='Section.TLabel').grid(row=0, column=0, sticky='w')
    conversion_pickers = ttk.Frame(sidebar, style='Card.TFrame')
    conversion_pickers.grid(row=1, column=0, sticky='ew', pady=(9,6))
    conversion_pickers.columnconfigure(0, weight=1)
    automatic_frame=ttk.Frame(conversion_pickers,style='Card.TFrame')
    automatic_frame.grid(row=1,column=0,sticky='ew',pady=(10,0))
    ttk.Checkbutton(automatic_frame,text='Automatic image settings',variable=automatic_settings).grid(row=0,column=0,sticky='w')
    mode_picker = ttk.Combobox(conversion_pickers, textvariable=mode, values=tuple(modes), state='readonly', width=26)
    mode_picker.grid(row=3, column=0, sticky='ew')
    ttk.Label(conversion_pickers, text='Conversion style', style='Card.TLabel').grid(row=2, column=0, sticky='w', pady=(10,4))
    preset_frame = ttk.Frame(conversion_pickers, style='Card.TFrame')
    preset_frame.grid(row=4, column=0, sticky='ew', pady=(10,0))
    preset_frame.columnconfigure(0, weight=1)
    ttk.Label(preset_frame, text='Portrait look', style='Card.TLabel').grid(row=0, column=0, sticky='w', pady=(0,4))
    preset_picker = ttk.Combobox(preset_frame, textvariable=portrait_preset, values=tuple(preset_labels), state='readonly', width=26)
    preset_picker.grid(row=1, column=0, sticky='ew')
    photo_frame = ttk.Frame(preset_frame, style='Card.TFrame')
    photo_frame.grid(row=2, column=0, sticky='ew', pady=(10,0))
    photo_frame.columnconfigure(0, weight=1)
    ttk.Label(photo_frame, text='Palette algorithm', style='Card.TLabel').grid(row=0, column=0, sticky='w')
    photo_algorithm_picker = ttk.Combobox(photo_frame, textvariable=photo_algorithm,
        values=tuple(photo_algorithm_labels), state='readonly', width=26)
    photo_algorithm_picker.grid(row=1, column=0, sticky='ew', pady=(4,6))
    ttk.Label(photo_frame, text='Colour matching', style='Card.TLabel').grid(row=2, column=0, sticky='w')
    photo_metric_picker = ttk.Combobox(photo_frame, textvariable=photo_metric,
        values=('Lab / Delta E 2000', 'Weighted RGB'), state='readonly', width=26)
    photo_metric_picker.grid(row=3, column=0, sticky='ew', pady=(4,6))
    photo_widgets = [photo_algorithm_picker, photo_metric_picker]
    for row, (label, variable) in enumerate((('Protect strong edges', photo_edge),
            ('Reduce fine noise', photo_denoise), ('Smooth palette transitions', photo_neighbours),
            ('Linear-light mixing', photo_linear)), 4):
        control = ttk.Checkbutton(photo_frame, text=label, variable=variable)
        control.grid(row=row, column=0, sticky='w')
        photo_widgets.append(control)
    ttk.Label(photo_frame, textvariable=photo_detail_text, style='Card.TLabel').grid(row=8, column=0, sticky='w', pady=(6,0))
    detail_slider = ttk.Scale(photo_frame, variable=photo_detail, from_=0, to=2)
    detail_slider.grid(row=9, column=0, sticky='ew')
    photo_widgets.append(detail_slider)
    focus_check = ttk.Checkbutton(photo_frame, text='Mark detail region on preview', variable=mark_focus)
    focus_check.grid(row=10, column=0, sticky='w', pady=(6,0))
    clear_focus_button = ttk.Button(photo_frame, text='Clear detail region', command=clear_focus)
    clear_focus_button.grid(row=11, column=0, sticky='w', pady=(4,0))
    photo_widgets.extend((focus_check, clear_focus_button))
    ttk.Label(photo_frame, textvariable=focus_hint, style='Muted.TLabel', wraplength=240).grid(row=12, column=0, sticky='w', pady=(4,0))
    ttk.Label(sidebar, textvariable=mode_hint, style='Muted.TLabel', wraplength=240).grid(row=2, column=0, sticky='w')
    ttk.Separator(sidebar).grid(row=3, column=0, sticky='ew', pady=10)
    ttk.Label(sidebar, text='Framing', style='Section.TLabel').grid(row=4, column=0, sticky='w')
    fit_picker = ttk.Combobox(sidebar, textvariable=fit, values=tuple(fits), state='readonly')
    fit_picker.grid(row=5, column=0, sticky='ew', pady=(9,8))
    crop_actions = ttk.Frame(sidebar, style='Card.TFrame')
    crop_actions.grid(row=6, column=0, sticky='ew', pady=(0,8))
    manual_check = ttk.Checkbutton(crop_actions, text='Manual crop', variable=manual)
    manual_check.pack(side='left')
    reset_button = ttk.Button(crop_actions, text='Reset', command=reset_crop)
    reset_button.pack(side='right')
    ttk.Label(sidebar, textvariable=frame_hint, style='Muted.TLabel', wraplength=240).grid(row=8, column=0, sticky='w')
    ttk.Separator(sidebar).grid(row=9, column=0, sticky='ew', pady=10)
    ttk.Label(sidebar, text='Adjustments', style='Section.TLabel').grid(row=10, column=0, sticky='w')
    dither_label = ttk.Label(sidebar, text='Dithering', style='Card.TLabel')
    dither_label.grid(row=11, column=0, sticky='w', pady=(10,4))
    dither_picker = ttk.Combobox(sidebar, textvariable=dither, values=DITHER_MODES, state='readonly')
    dither_picker.grid(row=12, column=0, sticky='ew')
    strength_row = ttk.Frame(sidebar, style='Card.TFrame')
    strength_row.grid(row=13, column=0, sticky='ew', pady=(10,0))
    strength_label = ttk.Label(strength_row, text='Strength', style='Card.TLabel')
    strength_label.pack(side='left')
    ttk.Label(strength_row, textvariable=strength_text, style='Muted.TLabel').pack(side='right')
    strength_slider = ttk.Scale(sidebar, variable=strength, from_=0, to=150)
    strength_slider.grid(row=14, column=0, sticky='ew', pady=(3,6))
    contrast_row = ttk.Frame(sidebar, style='Card.TFrame')
    contrast_row.grid(row=15, column=0, sticky='ew')
    contrast_label = ttk.Label(contrast_row, text='Contrast', style='Card.TLabel')
    contrast_label.pack(side='left')
    ttk.Label(contrast_row, textvariable=contrast_text, style='Muted.TLabel').pack(side='right')
    contrast_slider = ttk.Scale(sidebar, variable=contrast, from_=0.5, to=2)
    contrast_slider.grid(row=16, column=0, sticky='ew', pady=(3,0))

    adjustment_widgets = [widget for widget in sidebar.winfo_children()
                          if widget.grid_info() and int(widget.grid_info()['row']) >= 9]

    images = ttk.Frame(body)
    images.grid(row=0, column=1, sticky='nsew')
    images.columnconfigure((0,1), weight=1, uniform='images')
    images.rowconfigure(1, weight=1)
    output_frame = ttk.Frame(conversion_pickers, style='Card.TFrame')
    output_frame.grid(row=0, column=0, sticky='ew')
    output_frame.columnconfigure(0, weight=1)
    ttk.Label(output_frame, text='Output mode', style='Card.TLabel').grid(row=0, column=0, sticky='w', pady=(0,4))
    display_picker = ttk.Combobox(output_frame, textvariable=display, values=tuple(display_labels), state='readonly', width=26)
    display_picker.grid(row=1, column=0, sticky='ew')
    target_frame = ttk.Frame(output_frame, style='Card.TFrame')
    target_frame.grid(row=2, column=0, sticky='ew', pady=(8,0))
    machine_label = ttk.Label(target_frame, text='Machine', style='Card.TLabel')
    machine_label.grid(row=0, column=0, sticky='w', padx=(0,8))
    machine_picker = ttk.Combobox(target_frame, textvariable=machine_target, values=tuple(machine_labels), state='readonly', width=12)
    machine_picker.grid(row=0, column=1, sticky='w')
    giga_machine_label = ttk.Label(target_frame, text='128K PAL (required)', style='Card.TLabel')
    giga_machine_label.grid(row=0, column=1, sticky='w')
    ttk.Label(output_frame, textvariable=display_hint, style='Muted.TLabel', wraplength=240).grid(row=3, column=0, sticky='w', pady=(6,0))
    giga_controls = ttk.Frame(output_frame, style='Card.TFrame')
    giga_controls.grid(row=4, column=0, sticky='ew', pady=(8,0))
    ttk.Label(giga_controls, text='Colour / flicker trade-off', style='Card.TLabel').grid(row=0, column=0, sticky='w')
    giga_tradeoff_picker = ttk.Combobox(giga_controls, textvariable=giga_tradeoff,
        values=tuple(giga_levels), state='readonly', width=26)
    giga_tradeoff_picker.grid(row=1, column=0, sticky='ew', pady=(4,0))
    source_panel = ttk.Frame(images, style='Card.TFrame', padding=12)
    source_panel.grid(row=1, column=0, sticky='nsew', padx=(0,7))
    source_panel.columnconfigure(0, weight=1)
    source_panel.rowconfigure(1, weight=1)
    ttk.Label(source_panel, text='Original photo', style='Section.TLabel').grid(row=0, column=0, sticky='w', pady=(0,10))
    source_canvas = tk.Canvas(source_panel, bg='#172235', highlightthickness=0, width=300, height=350)
    source_canvas.grid(row=1, column=0, sticky='nsew')
    ttk.Label(source_panel, text='Blue outline: automatic crop. Green: manual crop.', style='Muted.TLabel').grid(row=2, column=0, sticky='w', pady=(8,0))
    preview_panel = ttk.Frame(images, style='Card.TFrame', padding=12)
    preview_panel.grid(row=1, column=1, sticky='nsew', padx=(7,0))
    preview_panel.columnconfigure(0, weight=1)
    preview_panel.rowconfigure(1, weight=1)
    preview_header = ttk.Frame(preview_panel, style='Card.TFrame')
    preview_header.grid(row=0, column=0, sticky='ew', pady=(0,10))
    preview_header.columnconfigure(0, weight=1)
    ttk.Label(preview_header, text='Spectrum preview', style='Section.TLabel').grid(row=0, column=0, sticky='w')
    preview_picker = ttk.Combobox(preview_header, textvariable=preview_style, values=('Colour','Monochrome'), state='readonly', width=12)
    preview_picker.grid(row=0, column=1, padx=(8,0))
    giga_preview_picker = ttk.Combobox(preview_header, textvariable=giga_view,
        values=('Blended estimate','Alternating frames','Frame A','Frame B'), state='readonly', width=23)
    giga_preview_picker.grid(row=1, column=0, columnspan=2, sticky='ew', pady=(6,0))
    preview_progress=ttk.Progressbar(preview_header,mode='determinate',maximum=6)
    preview_progress.grid(row=2,column=0,columnspan=2,sticky='ew',pady=(6,0))
    preview_progress.grid_remove()
    preview_canvas = tk.Canvas(preview_panel, bg='#172235', highlightthickness=0, width=300, height=350)
    preview_canvas.grid(row=1, column=0, sticky='nsew')
    ttk.Label(preview_panel, textvariable=preview_status, style='Muted.TLabel').grid(row=2, column=0, sticky='w', pady=(8,0))
    preview_actions = ttk.Frame(images, style='Card.TFrame', padding=(12,10))
    preview_actions.grid(row=2, column=0, columnspan=2, sticky='ew', pady=(12,0))
    ttk.Checkbutton(preview_actions, text='Auto update preview', variable=auto, command=auto_changed).pack(side='left')
    update_button = ttk.Button(preview_actions, text='Update preview', command=manual_update)
    update_button.pack(side='right')

    footer = ttk.Frame(root, padding=(20,14,20,16))
    footer.grid(row=2, column=0, sticky='ew')
    footer.columnconfigure(1, weight=1)
    ttk.Button(footer, text='Export folder...', command=choose_output).grid(row=0, column=0, padx=(0,12))
    ttk.Label(footer, textvariable=destination, wraplength=650).grid(row=0, column=1, sticky='w')
    export_button = ttk.Button(footer, text='Export .SNA + .SCR + PNG', style='Primary.TButton', command=export)
    export_button.grid(row=0, column=2, padx=(12,0))
    ttk.Label(footer, textvariable=status, wraplength=1000).grid(row=1, column=0, columnspan=3, sticky='w', pady=(10,0))
    source_canvas.bind('<Configure>', draw_source)
    source_canvas.bind('<ButtonPress-1>', crop_down)
    source_canvas.bind('<B1-Motion>', crop_move)
    source_canvas.bind('<ButtonRelease-1>', crop_up)
    preview_canvas.bind('<Configure>', draw_preview)
    preview_canvas.bind('<ButtonPress-1>', focus_down)
    preview_canvas.bind('<ButtonRelease-1>', focus_up)
    for variable in (fit, dither, strength, contrast, manual, preview_style, portrait_preset,
                     photo_metric, photo_algorithm, photo_edge, photo_denoise, photo_detail, photo_neighbours, photo_linear, giga_tradeoff, automatic_settings):
        variable.trace_add('write', settings_changed)
    for picker in (display_picker, machine_picker, mode_picker, preset_picker, fit_picker, dither_picker, photo_algorithm_picker, photo_metric_picker, giga_tradeoff_picker):
        picker.bind('<MouseWheel>', scroll_controls)
    giga_view.trace_add('write', lambda *args: draw_preview())
    display.trace_add('write', display_changed)
    mode.trace_add('write', mode_changed)
    machine_target.trace_add('write', lambda *args: update_controls())
    root.bind('<Control-o>', lambda event: open_image())
    root.bind('<F5>', lambda event: manual_update())
    root.protocol('WM_DELETE_WINDOW', close)
    update_controls()
    root.after(60, poll)
    root.after(20, animate_gigascreen)
    root.mainloop()
