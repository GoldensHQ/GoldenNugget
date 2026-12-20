"""Pure RGBA colour value used by the template model.

Template options used to carry ``QColor`` values and touched Qt from the
backend. The model now stores :class:`RgbColor`; the Qt editor converts to and
from ``QColor`` at the boundary. Component values mirror ``QColor`` exactly:
``red``/``green``/``blue`` are ints 0-255, ``alpha``/``alphaF`` are 0-255 /
0.0-1.0.
"""

from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class RgbColor:
    red: int = 0
    green: int = 0
    blue: int = 0
    alpha: int = 255

    # QColor-compatible accessors -----------------------------------------
    def redF(self) -> float:
        return self.red / 255.0

    def greenF(self) -> float:
        return self.green / 255.0

    def blueF(self) -> float:
        return self.blue / 255.0

    def alphaF(self) -> float:
        return self.alpha / 255.0

    def name(self) -> str:
        return f"#{self.red:02x}{self.green:02x}{self.blue:02x}"

    def __iter__(self):
        return iter((self.red, self.green, self.blue, self.alpha))
