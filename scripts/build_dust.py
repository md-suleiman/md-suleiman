"""Offline synthesis of the inclined spiral disk. No GitHub activity is drawn here.

Only run to change the artwork. Requires NumPy, SciPy and Pillow on the artist's
machine. Production only embeds the resulting small textures in self-contained SVG.
"""

from pathlib import Path

import numpy as np
from PIL import Image
from scipy.ndimage import gaussian_filter, map_coordinates

DEST = Path(__file__).resolve().parents[1] / "artwork" / "galaxy"


def galaxy(compact):
    # Two camera inclinations keep the full orbit visible on narrow screens.
    width, height, radius, tilt, ratio = (
        (500, 362, 228, -19, 0.68) if compact else (960, 464, 438, -13, 0.455)
    )
    pixels = 2.4 if compact else 2.0
    w, h = (int(s * pixels) for s in (width, height))
    c, s = np.cos(np.radians(tilt)), np.sin(np.radians(tilt))
    rng = np.random.default_rng(73591)
    u = (np.arange(w, dtype="f") - w / 2) / (pixels * radius)
    v = (np.arange(h, dtype="f")[:, None] - h / 2) / (pixels * radius)
    x, y = u * float(c) + v * float(s), (v * float(c) - u * float(s)) / ratio
    x, y = x.astype("f"), y.astype("f")

    def noise(size, a=x, b=y):
        # Smooth random fields in the plane of the galaxy, sampled in camera space.
        grid = rng.standard_normal((467, 467), dtype="f")
        return map_coordinates(
            grid, (a / size + 231, b / size + 231), order=1, mode="wrap"
        )

    def fractal(scale, a=x, b=y):
        return sum(noise(scale / 2**i, a, b) * (0.77**i) for i in range(7))

    def bell(z):
        return np.exp(-z * z)

    def add(light, tint):
        for layer, weight in zip(layers, tint):
            layer += light * weight

    layers = [np.zeros((h, w), dtype="f") for _ in range(3)]
    # Central bulge above a much thinner disk, with a dust lane in front.
    r = np.hypot(x, y)
    bulge = np.hypot(x, y * ratio / 0.70)
    broad = fractal(0.16)
    warp = 0.016 * broad + 0.026 * noise(0.26)
    az = np.arctan2(y, x)
    spiral = az - 4.36 * np.log((r + 0.22) / 1.11) + 0.12
    phase = spiral + warp / (0.16 + r)
    # Turbulent filaments stretched tangentially around the core.
    lens = (r + warp) * 0.52
    a, b = x + lens * np.cos(az + 1.3), y + lens * np.sin(az + 1.3)
    fog = fractal(0.082, a, b)
    taper = np.clip((1.15 - r + 0.04 * broad) * 2.15, 0, 1) ** 1.7
    arms = bell(np.sin(phase) * (2.4 + 3.1 * r))
    wisps = bell(np.sin(phase + 0.45 + 0.18 * noise(0.3)) * 7)
    fork = bell(np.sin(phase - 0.66 + 0.44 * r + 0.13 * broad) * 8)
    disc = (0.029 + 0.76 * arms + 0.12 * fork + 0.09 * wisps) * taper
    cloud = np.exp(0.5 * fog + 0.30 * broad)
    dust = bell(np.sin(phase + 0.16) * (3.2 + 5.0 * r)) + 0.28 * wisps
    dust *= np.exp(0.78 * fractal(0.105, a, b) - 0.27 * fog)
    shade = np.exp(-1.35 * dust * taper * (1 - bell(r / 0.10)))
    haze = gaussian_filter(disc * cloud, 17)
    add(0.075 * bell(r / 0.83) + haze * 0.26, (0.11, 0.37, 0.92))
    add(disc * cloud * shade, (0.092, 0.36, 1.23))
    add(0.52 * disc * cloud * bell((r - 0.53) / 0.34) * shade, (0.39, 0.64, 1.0))
    # Bright young clusters give way to more neutral inner stars.
    arm_light = shade * (0.15 + 0.97 * arms) * taper * np.exp(0.90 * fog + 0.50 * broad)
    clumps = arm_light * np.maximum(noise(0.025) + 0.8 * noise(0.008), 0) ** 2
    add(0.23 * clumps, (0.34, 0.65, 1.0))
    add(0.10 * np.maximum(-broad - 0.7, 0) * arm_light, (0.68, 0.37, 0.85))
    add(0.34 * bell(r / 0.29) * shade * cloud, (0.55, 0.63, 0.89))
    crossing = np.exp(-np.maximum(y, 0) * 8 * taper * (0.04 + 0.9 * dust))
    add(0.46 * bell(bulge / 0.24) * crossing, (0.52, 0.75, 1.0))
    add(
        (1.76 * bell(bulge / 0.093) + 4.5 * bell(bulge / 0.029)) * crossing,
        (1.0, 0.89, 0.78),
    )
    add(0.75 * bell(r / 0.14), (0.74, 0.82, 1.0))
    # Microscopic stellar populations. A separate SVG layer represents the dates.
    grain = rng.standard_normal((h, w), dtype="f")
    sparks = (
        np.maximum(0, grain - 1.8) ** 3
        * (0.26 + 2.5 * arm_light + 0.38 * cloud)
        * taper
    )
    sparks = gaussian_filter(sparks, 0.58)
    add(sparks, (0.66, 0.85, 1.0))
    add(gaussian_filter(sparks, 3), (0.24, 0.56, 1.0))
    # Low-contrast interstellar dust outside the disk and distant pinpoints.
    add(0.021 * np.exp(0.66 * broad) * bell((r - 0.93) / 0.6), (0.11, 0.32, 0.86))
    add(gaussian_filter(np.maximum(0, grain - 2.98) ** 1.8, 0.65), (1.3, 1.8, 2.3))
    edge = np.minimum(1 - abs(u) * 2 * radius / width, 1 - abs(v) * 2 * radius / height)
    mask = np.clip(edge * 5.1, 0, 1)
    mask = mask**2 * (3 - 2 * mask)
    pixels = np.empty((h, w, 3), dtype=np.uint8)
    for i, (layer, sky) in enumerate(zip(layers, [2, 6, 16])):
        plume = gaussian_filter(layer, 9)
        radiance = (0.78 * layer + 0.22 * plume) * np.exp(0.08 * grain)
        pixels[:, :, i] = np.clip(
            sky + (255 - sky) * (1 - np.exp(-1.13 * radiance)) * mask, 0, 255
        ).astype("uint8")
    DEST.mkdir(exist_ok=True, parents=True)
    name = "disk-compact.webp" if compact else "disk.webp"
    Image.fromarray(pixels).save(DEST / name, quality=89, method=5)
    print(name, w, h, (DEST / name).stat().st_size)


if __name__ == "__main__":
    galaxy(False)
    galaxy(True)
