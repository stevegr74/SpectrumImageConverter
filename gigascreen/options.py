"""Options shared by conversion, automatic scoring, preview and export."""
from dataclasses import dataclass
from math import isfinite


@dataclass(frozen=True)
class GigascreenOptions:
    flicker_penalty: float = .06

    def __post_init__(self):
        if not isfinite(self.flicker_penalty) or not 0 <= self.flicker_penalty <= 1:
            raise ValueError('Gigascreen flicker penalty must be between 0 and 1')
