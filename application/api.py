"""Public API; importing this module does not import Tkinter or ImageTk."""
from spectrum.encoding import WIDTH, HEIGHT, DISPLAY_MODES, MULTICOLOUR_TOP, MULTICOLOUR_HEIGHT, PALETTE, display_size, spectrum_offset, make_sna
from processing.dithering import DITHER_MODES, DIFFUSION, BAYERS, bayer_matrix, dither_value
from processing.presets import PORTRAIT_PRESETS
from processing.framing import load_image, frame_portrait
from processing.grading import reference_colour_filter, grade_portrait
from processing.scoring import portrait_accuracy_score
from processing.colour_matching import dist, select_colour_pair
from strategies.colour import convert_color
from strategies.monochrome import convert_mono, convert_mono_display
from strategies.portrait import prepare_portrait, convert_portrait, convert_multicolour_portrait
from .conversion import prepare_source_image, render_prepared
from .service import convert
from .settings import load_folder_locations, save_folder_locations
from .automatic import select_automatic


def gui():
    from presentation.gui import gui as run_gui
    return run_gui()

from processing.photo import PhotoOptions

from gigascreen.options import GigascreenOptions
from gigascreen.conversion import convert_gigascreen
