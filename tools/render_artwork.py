"""Render the two background images of the interface: light bars crossed by flowing streaks.

The images are part of the repository, so this script is only needed to change them:

    python -m pip install numpy pillow
    python tools/render_artwork.py
"""

from __future__ import annotations

from pathlib import Path

import numpy as np
from PIL import Image

ASSETS = Path(__file__).resolve().parent.parent / "innovation_index" / "web" / "assets"
WARM = np.array([1.0, 0.86, 0.78])


class Canvas:
    """Adds light in linear space. Colours are mapped to the screen only at the end."""

    def __init__(self, width: int, height: int, seed: int) -> None:
        self.width, self.height = width, height
        self.random = np.random.default_rng(seed)
        self.light = np.zeros((height, width, 3), dtype=np.float32)
        self.x = np.arange(width, dtype=np.float32) / width
        self.y = np.arange(height, dtype=np.float32) / height

    def wave(self, axis: np.ndarray, strength: float, detail: float) -> np.ndarray:
        """A slow, irregular curve around zero."""
        phases = self.random.uniform(0, 2 * np.pi, 5)
        rates = detail * np.array([0.6, 1.1, 1.9, 3.1, 4.7])
        parts = [
            np.sin(2 * np.pi * r * axis + p) / (i + 1)
            for i, (r, p) in enumerate(zip(rates, phases, strict=True))
        ]
        return strength * np.sum(parts, axis=0)

    def bar(self, centre: float, width: float, power: float, core: float, glow: np.ndarray) -> None:
        """A vertical tube of light: a warm core, a coloured rim and a soft halo."""
        middle = centre + self.wave(self.y, 0.0002, 1.2)
        half = width / 2 * (1 + self.wave(self.y, 0.012, 1.4))
        distance = np.abs(self.x[None, :] - middle[:, None]) / half[:, None]
        body = 1 / (1 + np.exp(np.minimum(distance - 1, 5) * 14))
        rim = np.exp(-(((distance - 1.02) / 0.2) ** 2))
        halo = np.exp(-np.maximum(distance - 1, 0) * half[:, None] * 95)
        along = np.clip(0.85 + self.wave(self.y, 0.16, 1.2), 0.25, None)[:, None]
        self.light += (power * core * along * body)[..., None] * WARM.astype(np.float32)
        self.light += (power * along * (0.85 * rim + 0.17 * halo))[..., None] * glow.astype(
            np.float32
        )

    def streak(
        self,
        height: np.ndarray,
        thickness: float,
        power: float,
        colour: np.ndarray,
        start: float,
        end: float,
    ) -> None:
        """A horizontal trail that follows `height` and fades at both ends."""
        fade = np.clip((self.x - start) / 0.18, 0, 1) * np.clip((end - self.x) / 0.22, 0, 1)
        fade = fade * fade * (3 - 2 * fade)
        width = thickness * (0.55 + 0.75 * fade) * np.clip(1 + self.wave(self.x, 0.18, 1.4), 0.4, 2)
        brightness = power * fade * np.clip(0.8 + self.wave(self.x, 0.28, 1.0), 0.1, None)
        distance = (self.y[:, None] - height[None, :]) / width[None, :]
        line = np.exp(-(distance**2)) + 0.10 / (1 + (distance / 4) ** 2) ** 2
        self.light += (brightness[None, :] * line)[..., None] * colour.astype(np.float32)

    def bundle(
        self,
        count: int,
        level: float,
        slope: float,
        bend: float,
        spread: float,
        power: float,
        palette: list[np.ndarray],
        start: float,
        end: float,
    ) -> None:
        """Streaks that run side by side and drift apart towards one end."""
        base = (
            level
            + slope * (self.x - 0.5)
            + bend * (self.x - 0.45) ** 2
            + self.wave(self.x, 0.008, 0.9)
        )
        for _ in range(count):
            offset = self.random.normal(0, spread)
            height = base + offset * (0.35 + 1.3 * self.x) + self.wave(self.x, 0.004, 1.3)
            thickness = self.random.choice(
                [0.0009, 0.0016, 0.003, 0.0065], p=[0.36, 0.34, 0.2, 0.1]
            )
            strength = power * self.random.uniform(0.25, 1.0) * (0.0016 / thickness) ** 0.45
            colour = palette[self.random.integers(len(palette))]
            shift = self.random.uniform(-0.12, 0.12)
            self.streak(height, thickness, strength, colour, start + shift, end + shift)

    def bloom(self, sigmas: tuple[tuple[float, float], ...]) -> None:
        """Spread some of the light, as a lens would."""
        rows = np.fft.fftfreq(2 * self.height)[:, None]
        columns = np.fft.rfftfreq(2 * self.width)[None, :]
        square = rows**2 + columns**2
        blur = sum(w * np.exp(-2 * (np.pi * s * self.width) ** 2 * square) for s, w in sigmas)
        size = (2 * self.height, 2 * self.width)
        for channel in range(3):
            plane = np.pad(
                self.light[..., channel], ((0, self.height), (0, self.width)), mode="symmetric"
            )
            spread = np.fft.irfft2(np.fft.rfft2(plane) * blur, s=size)
            self.light[..., channel] += spread[: self.height, : self.width].astype(np.float32)

    def save(self, name: str, background: np.ndarray, quality: int = 88) -> None:
        colour = 1 - np.exp(-(self.light + background))
        screen = np.where(
            colour <= 0.0031308,
            12.92 * colour,
            1.055 * np.maximum(colour, 1e-6) ** (1 / 2.4) - 0.055,
        )
        # A little grain keeps the dark gradients free of visible steps.
        grain = self.random.normal(0, 0.9, (self.height, self.width, 1))
        pixels = np.clip(screen * 255 + grain, 0, 255).astype(np.uint8)
        Image.fromarray(pixels).save(
            ASSETS / name, quality=quality, optimize=True, progressive=True
        )


def night(canvas: Canvas, tint: np.ndarray, right: float) -> np.ndarray:
    """Near-black, a little brighter towards the lower right."""
    glow = np.exp(
        -(((canvas.x[None, :] - right) / 0.42) ** 2 + ((canvas.y[:, None] - 0.62) / 0.6) ** 2)
    )
    return (0.0012 + 0.012 * glow)[..., None] * tint


def light_bars() -> None:
    """Behind the report card at the top of the page."""
    canvas = Canvas(2560, 1708, seed=7)
    cyan, blue = np.array([0.02, 0.62, 0.92]), np.array([0.02, 0.26, 0.85])
    teal, violet = np.array([0.03, 0.62, 0.52]), np.array([0.42, 0.22, 0.42])
    for centre, width, power, core in (
        (0.120, 0.010, 0.55, 1.2), (0.205, 0.018, 0.45, 0.7), (0.300, 0.030, 0.55, 1.1),
        (0.372, 0.007, 0.40, 0.4), (0.432, 0.012, 0.45, 0.9), (0.515, 0.038, 0.62, 1.1),
        (0.560, 0.006, 0.30, 0.2), (0.612, 0.017, 0.75, 0.7), (0.664, 0.011, 1.10, 0.25),
        (0.722, 0.014, 1.40, 0.12), (0.738, 0.006, 0.80, 0.9), (0.842, 0.004, 0.15, 0.1),
    ):  # fmt: skip
        canvas.bar(centre, width, power, core, cyan if core > 0.3 else blue)
    canvas.bundle(16, 0.50, 0.30, 0.25, 0.030, 0.30, [blue, violet, teal], 0.36, 1.25)
    canvas.bundle(18, 0.60, 0.26, 0.10, 0.034, 0.95, [blue, cyan, blue], 0.30, 1.3)
    canvas.bundle(14, 0.76, 0.05, 0.10, 0.026, 0.55, [cyan, teal, blue], -0.2, 1.05)
    canvas.bundle(16, 0.93, -0.05, -0.20, 0.040, 0.80, [cyan, blue, blue], 0.05, 1.25)
    canvas.bundle(10, 0.40, 0.16, 0.50, 0.022, 0.45, [cyan, blue], -0.3, 0.55)
    canvas.bloom(((0.004, 0.22), (0.016, 0.14), (0.055, 0.10)))
    canvas.save("light-bars.jpg", night(canvas, np.array([0.12, 0.55, 1.0]), 0.8))


def light_strip() -> None:
    """Behind the rank card, wide and dark green."""
    canvas = Canvas(2290, 620, seed=11)
    green, teal = np.array([0.03, 0.62, 0.36]), np.array([0.02, 0.50, 0.46])
    for centre, width, power, core in (
        (0.08, 0.010, 0.05, 0.2), (0.21, 0.020, 0.05, 0.3), (0.34, 0.007, 0.06, 0.2),
        (0.47, 0.024, 0.05, 0.4), (0.565, 0.008, 0.07, 0.3), (0.655, 0.030, 0.05, 0.4),
        (0.725, 0.008, 0.09, 0.2), (0.795, 0.018, 0.06, 0.4), (0.868, 0.006, 0.10, 0.2),
        (0.925, 0.026, 0.05, 0.4), (0.978, 0.007, 0.09, 0.2),
    ):  # fmt: skip
        canvas.bar(centre, width, power, core, green)
    canvas.bundle(18, 0.55, 0.30, 0.20, 0.070, 0.16, [green, teal], 0.1, 1.3)
    canvas.bundle(14, 0.80, -0.25, 0.10, 0.060, 0.14, [teal, green], 0.2, 1.3)
    canvas.bloom(((0.006, 0.25), (0.03, 0.2)))
    canvas.save("light-strip.jpg", 1.6 * night(canvas, np.array([0.25, 1.0, 0.7]), 0.85))


if __name__ == "__main__":
    ASSETS.mkdir(parents=True, exist_ok=True)
    light_bars()
    light_strip()
