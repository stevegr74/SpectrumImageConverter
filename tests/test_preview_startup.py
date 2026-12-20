"""First-open preview behaviour under a running Tk event loop."""
import os
from pathlib import Path
import tempfile
from threading import Event
import time
from types import SimpleNamespace
import unittest
from unittest.mock import patch
from PIL import Image
import spectrum_converter as converter


@unittest.skipUnless(os.name=='nt','Requires Windows Tk desktop')
class PreviewStartupTests(unittest.TestCase):
    def exercise_first_open(self,scenario):
        import tkinter as tk
        from tkinter import filedialog
        failures=[];finished=[];calls=[]
        release=Event();worker_finished=Event()
        real_loop=tk.Tk.mainloop
        partial=Image.new('RGB',(256,192),(0,205,0))
        final=Image.new('RGB',(256,192),(0,0,205))
        with tempfile.TemporaryDirectory() as directory:
            source=Path(directory)/'generated.png'
            second_source=Path(directory)/'second.png'
            Image.new('RGB',(40,50),(180,100,60)).save(source)
            Image.new('RGB',(40,50),(60,100,180)).save(second_source)

            def select(image,display_mode,crop_box,progress=None):
                calls.append(True)
                if scenario=='failure' and len(calls)==1:
                    raise RuntimeError('synthetic first conversion failure')
                if scenario=='progress' or (scenario=='switch' and len(calls)==1):
                    if progress is None:
                        raise AssertionError('First-load analysis has no progress feedback')
                    progress({'stage':'render','completed':1,'total':6,
                              'crop_box':(0,0,40,50),'preview':partial.copy()})
                    if not release.wait(5):
                        raise AssertionError('No provisional preview appeared while analysis was running')
                    if scenario=='switch':
                        obsolete=Image.new('RGB',(256,192),(205,0,0))
                        progress({'stage':'render','completed':6,'total':6,
                                  'crop_box':(0,0,40,50),'preview':obsolete})
                        return SimpleNamespace(preview=obsolete)
                worker_finished.set()
                return SimpleNamespace(preview=final.copy())

            def tree(widget):
                return [widget]+[item for child in widget.winfo_children() for item in tree(child)]

            def exercise(root,*args,**kwargs):
                root.geometry('1060x700')
                widgets=tree(root)
                checks={w['text']:w for w in widgets if w.winfo_class()=='TCheckbutton'}
                buttons={w['text']:w for w in widgets if w.winfo_class()=='TButton'}
                opened=[False];stage=[0];closed=[False]
                dialog_calls=[0]
                start=time.monotonic()

                def close():
                    release.set()
                    if not closed[0]:
                        closed[0]=True
                        root.tk.call(root.protocol('WM_DELETE_WINDOW'))

                def fail(kind,value,trace):
                    failures.append(value);close()

                def auto_on():
                    return root.tk.getboolean(root.getvar(checks['Auto update preview']['variable']))

                def canvas_pixel():
                    canvas=next(w for w in widgets if w.winfo_class()=='Canvas'
                        and any(child.winfo_class()=='TLabel' and child['text']=='Spectrum preview'
                                for child in tree(w.master)))
                    if canvas.type(canvas.find_all()[0])!='image':
                        return None
                    photo=canvas.itemcget(canvas.find_all()[0],'image')
                    return tuple(root.tk.call(photo,'get',0,0))

                def dialog(*args,**kwargs):
                    # File dialogs run a nested event loop. Opening after the
                    # main window starts covers the real first-load sequence.
                    ready=tk.BooleanVar(master=root,value=False)
                    root.after(125,lambda:ready.set(True))
                    root.wait_variable(ready)
                    dialog_calls[0]+=1
                    return str(second_source if dialog_calls[0]>1 else source)

                def open_first():
                    if scenario=='off':
                        checks['Auto update preview'].invoke()
                    with patch.object(filedialog,'askopenfilename',side_effect=dialog):
                        buttons['Open image...'].invoke()
                    opened[0]=True

                def poll():
                    try:
                        if time.monotonic()-start>10:
                            raise AssertionError('First-load preview did not finish automatically')
                        texts=[str(root.getvar(w['textvariable'])) for w in widgets
                               if w.winfo_class()=='TLabel' and w['textvariable']]
                        if opened[0]:
                            if scenario in ('progress','switch') and stage[0]==0 and any('Comparing settings (1/6)' in t for t in texts):
                                self.assertEqual(canvas_pixel(),(0,205,0))
                                self.assertFalse(worker_finished.is_set())
                                self.assertTrue(auto_on())
                                if scenario=='switch':
                                    with patch.object(filedialog,'askopenfilename',side_effect=dialog):
                                        buttons['Open image...'].invoke()
                                release.set();stage[0]=1
                            elif scenario=='failure' and stage[0]==0 and 'Preview failed' in texts:
                                self.assertEqual(str(buttons['Update preview']['state']),'normal')
                                self.assertTrue(auto_on())
                                buttons['Update preview'].invoke();stage[0]=1
                            elif scenario=='off' and stage[0]==0 and time.monotonic()-start>.8:
                                self.assertEqual(calls,[])
                                buttons['Update preview'].invoke();stage[0]=1
                            elif stage[0]==1 and 'Preview up to date' in texts:
                                self.assertEqual(canvas_pixel(),(0,0,205))
                                self.assertEqual(len(calls),2 if scenario in ('failure','switch') else 1)
                                self.assertEqual(auto_on(),scenario!='off')
                                finished.append(True);close();return
                            if scenario=='switch' and stage[0]==1:
                                self.assertNotEqual(canvas_pixel(),(205,0,0))
                        root.after(30,poll)
                    except BaseException as exc:
                        failures.append(exc);close()
                root.report_callback_exception=fail
                root.after(120,open_first)
                root.after(30,poll)
                real_loop(root)

            with patch.object(tk.Tk,'mainloop',exercise), \
                 patch.object(converter,'select_automatic',side_effect=select), \
                 patch.object(converter,'save_folder_locations'):
                converter.gui()
        self.assertEqual(failures,[])
        self.assertTrue(finished)

    def test_first_open_shows_progress_preview_before_slow_analysis_finishes(self):
        self.exercise_first_open('progress')

    def test_first_preview_failure_can_be_retried_with_auto_update_still_on(self):
        self.exercise_first_open('failure')

    def test_first_open_respects_auto_update_off(self):
        self.exercise_first_open('off')

    def test_replacing_image_ignores_obsolete_progress_and_result(self):
        self.exercise_first_open('switch')
