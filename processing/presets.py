"""Portrait look descriptions."""

PORTRAIT_PRESETS = {
    'auto': ('Automatic (most accurate)', 'Compares available looks against the framed photo for colour, tone and detail; shows the chosen look.'),
    'photo': ('Preserve photo colours', 'Current look: original colour balance and exposure, with light sharpening.'),
    'studio': ('Natural / studio tones', 'Reduces false blue in warm skin, cleans near-white backgrounds and softens small JPEG noise.'),
    'balanced': ('Balanced indoor colours', 'Neutral-area white balance and restrained tonal correction; avoids colour casts from clothing.'),
    'mono-detail': ('Detailed monochrome', 'Automatic tonal correction and detail enhancement, with clean Atkinson black-and-white dithering.'),
    'reference': ('Reference - detailed', 'Reference-trained colour grading, with stronger facial and fabric detail.'),
    'reference-soft': ('Reference - soft', 'The same reference-trained colours with softer shading and no extra detail boost.'),
    'vivid': ('Vivid (original)', 'Earlier vivid look: white balance, autocontrast, saturation and strong sharpening.'),
    'equalised': ('Equalised (experimental)', 'Earlier histogram-equalised experiment: stronger tonal separation and altered colours.'),
}

PORTRAIT_PRESETS['perceptual'] = ('Perceptual photo (experimental)', 'Optional perceptual matching, edge protection and photo controls; existing looks remain unchanged.')
