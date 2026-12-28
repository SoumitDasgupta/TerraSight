"""Suppress false change caused by classification instability.

Applies two symmetric noise filters:
1. Hysteresis: gain/loss require decisive evidence at both ends (`margin`).
2. Minimum mapping unit (MMU): drop connected change patches under `min_pixels`.
"""

import ee

from app import config
from app.services import amcbi as amcbi_service

# A change patch below this many pixels is treated as noise. At Sentinel-2's
# 10 m resolution, 11 px is 1100 m2. Chosen by measuring signal-to-noise against
# the same-season null test.
CHANGE_MIN_PIXELS = config.CHANGE_MIN_PIXELS

# How far inside Eq. 3's bounds a pixel must sit before a change call is made.
CHANGE_CONFIDENCE_MARGIN = config.CHANGE_CONFIDENCE_MARGIN


def drop_small_patches(
    binary: ee.Image, projection: ee.Projection, min_pixels: int = CHANGE_MIN_PIXELS
) -> ee.Image:
    """Zero out connected patches of the 1-class smaller than min_pixels.

    `projection` must be the imagery's native grid. Connectivity runs in
    whatever projection the request carries, and the default is a 1-degree
    WGS84 grid, on which "11 pixels" would mean something entirely different.
    """
    if min_pixels <= 1:
        return binary

    sized = binary.selfMask().reproject(projection).connectedPixelCount(min_pixels + 1, True)
    return binary.And(sized.gte(min_pixels).unmask(0)).rename(binary.bandNames())


def filter_change(
    gain: ee.Image,
    loss: ee.Image,
    projection: ee.Projection,
    min_pixels: int = CHANGE_MIN_PIXELS,
) -> tuple[ee.Image, ee.Image]:
    """Apply the minimum mapping unit to both change classes symmetrically."""
    return (
        drop_small_patches(gain, projection, min_pixels),
        drop_small_patches(loss, projection, min_pixels),
    )


def min_change_unit_m2(scale: int, min_pixels: int = CHANGE_MIN_PIXELS) -> float:
    """The smallest change patch that will be reported, in square metres."""
    return float(min_pixels * scale * scale)


def hysteresis_change(
    star1: ee.Image,
    k1: ee.Image,
    star2: ee.Image,
    k2: ee.Image,
    margin: float = CHANGE_CONFIDENCE_MARGIN,
    k_min: float | None = None,
    k_max: float | None = None,
) -> tuple[ee.Image, ee.Image]:
    """Gain and loss requiring decisive evidence at both ends."""
    if margin <= 0:
        built1 = amcbi_service.built_up_with_margin(star1, k1, 0, k_min=k_min, k_max=k_max)
        built2 = amcbi_service.built_up_with_margin(star2, k2, 0, k_min=k_min, k_max=k_max)
        return built2.And(built1.Not()), built1.And(built2.Not())

    core1 = amcbi_service.built_up_with_margin(star1, k1, margin, k_min=k_min, k_max=k_max)
    core2 = amcbi_service.built_up_with_margin(star2, k2, margin, k_min=k_min, k_max=k_max)
    loose1 = amcbi_service.built_up_with_margin(star1, k1, -margin, k_min=k_min, k_max=k_max)
    loose2 = amcbi_service.built_up_with_margin(star2, k2, -margin, k_min=k_min, k_max=k_max)

    return core2.And(loose1.Not()), core1.And(loose2.Not())
