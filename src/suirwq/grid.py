"""A common analysis grid so land cover and Sentinel-2 pixels line up exactly."""
from __future__ import annotations

import math
from dataclasses import dataclass

from rasterio.transform import Affine, from_origin


@dataclass(frozen=True)
class Grid:
    crs: str
    transform: Affine
    width: int
    height: int

    @property
    def shape(self) -> tuple[int, int]:
        return self.height, self.width

    @property
    def res(self) -> float:
        return self.transform.a

    @property
    def bounds(self) -> tuple[float, float, float, float]:
        left, top = self.transform.c, self.transform.f
        return left, top - self.height * self.res, left + self.width * self.res, top

    @classmethod
    def covering(cls, bounds, res: float, crs: str) -> "Grid":
        """Snap bounds outward to whole multiples of res."""
        minx, miny, maxx, maxy = bounds
        left = math.floor(minx / res) * res
        bottom = math.floor(miny / res) * res
        right = math.ceil(maxx / res) * res
        top = math.ceil(maxy / res) * res
        return cls(crs, from_origin(left, top, res, res),
                   int(round((right - left) / res)), int(round((top - bottom) / res)))
