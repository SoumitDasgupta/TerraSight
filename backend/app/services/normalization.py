"""Relative radiometric normalisation between the two periods.

THE BIAS THIS REMOVES

L2A is atmospherically corrected but not perfectly comparable across years.
Sen2Cor's processing baseline changed repeatedly between 2017 and 2024, and
residual aerosol, sun-angle and BRDF differences leave a per-date offset. It
lands hardest on blue, which is the numerator of k - the term with the thinnest
margin in the whole method.
"""

import ee

from app import config
from app.services.imagery import AMCBI_BANDS

# Share of the scene treated as unchanged when fitting the correction. Too small
# and the fit is noisy; too large and genuinely changed ground contaminates it.
NO_CHANGE_PERCENTILE = config.NO_CHANGE_PERCENTILE


def invariant_mask(
    target: ee.Image,
    reference: ee.Image,
    aoi: ee.Geometry,
    scale: int,
    feature_bands: list[str] | None = None,
) -> ee.Image:
    """The most spectrally stable share of the scene, as a 0/1 mask."""
    bands = feature_bands or AMCBI_BANDS
    magnitude = (
        target.select(bands)
        .subtract(reference.select(bands))
        .pow(2)
        .reduce(ee.Reducer.sum())
        .sqrt()
        .rename("magnitude")
    )
    # Taken positionally: Earth Engine's naming for percentile outputs is not
    # worth guessing, and there is exactly one value here.
    cutoff = ee.Number(
        magnitude.reduceRegion(
            reducer=ee.Reducer.percentile([NO_CHANGE_PERCENTILE]),
            geometry=aoi,
            scale=scale,
            maxPixels=1e10,
            bestEffort=True,
            tileScale=8,
        ).values().get(0)
    )
    return magnitude.lt(ee.Image.constant(cutoff))


def normalise_with_diagnostics(
    target: ee.Image,
    reference: ee.Image,
    aoi: ee.Geometry,
    scale: int,
    bands: list[str] | None = None,
) -> tuple[ee.Image, ee.Dictionary]:
    """Put `target` on `reference`'s radiometric scale and return lazy coefficient metadata.

    Guards against zero-variance target bands (e.g. uniform water AOIs) so gain
    never divides by zero.
    """
    selected_bands = bands or AMCBI_BANDS
    invariant_bands = [b for b in AMCBI_BANDS if b in selected_bands] or selected_bands
    invariant = invariant_mask(target, reference, aoi, scale, feature_bands=invariant_bands)

    paired = ee.Image.cat(
        [
            target.select(selected_bands).rename([f"t_{band}" for band in selected_bands]),
            reference.select(selected_bands).rename([f"r_{band}" for band in selected_bands]),
        ]
    ).updateMask(invariant)

    stats = paired.reduceRegion(
        reducer=ee.Reducer.mean().combine(ee.Reducer.stdDev(), sharedInputs=True),
        geometry=aoi,
        scale=scale,
        maxPixels=1e10,
        bestEffort=True,
        tileScale=8,
    )

    corrected = []
    coeff_dict = {}
    for band in selected_bands:
        target_mean = ee.Number(ee.Algorithms.If(stats.contains(f"t_{band}_mean"), stats.get(f"t_{band}_mean"), 0))
        target_sd = ee.Number(ee.Algorithms.If(stats.contains(f"t_{band}_stdDev"), stats.get(f"t_{band}_stdDev"), 0))
        reference_mean = ee.Number(ee.Algorithms.If(stats.contains(f"r_{band}_mean"), stats.get(f"r_{band}_mean"), target_mean))
        reference_sd = ee.Number(ee.Algorithms.If(stats.contains(f"r_{band}_stdDev"), stats.get(f"r_{band}_stdDev"), target_sd))

        gain = ee.Number(ee.Algorithms.If(target_sd.gt(1e-6), reference_sd.divide(target_sd), 1.0))
        offset = reference_mean.subtract(target_mean.multiply(gain))
        corrected.append(
            target.select(band)
            .multiply(ee.Image.constant(gain))
            .add(ee.Image.constant(offset))
            .rename(band)
        )
        coeff_dict[band] = ee.Dictionary({"gain": gain, "offset": offset})

    return ee.Image.cat(corrected), ee.Dictionary(coeff_dict)


def normalise_to(
    target: ee.Image,
    reference: ee.Image,
    aoi: ee.Geometry,
    scale: int,
    bands: list[str] | None = None,
) -> ee.Image:
    """Put `target` on `reference`'s radiometric scale, band by band."""
    corrected, _ = normalise_with_diagnostics(target, reference, aoi, scale, bands=bands)
    return corrected
