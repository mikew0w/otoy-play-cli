"""Pull candidate stills out of each video and score how good they'd look as art.

Scoring is deliberately simple image statistics (no ML): sharp, colourful,
well-exposed frames win; fades, title cards on black, and blur lose. Scores are
percentile ranks across the whole playlist so every track competes fairly.
"""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path

import numpy as np
from PIL import Image

from otoy import tools
from otoy.config import Config

# Skip this share of each video at both ends (intros, outros, end cards).
EDGE_TRIM = 0.06


@dataclass
class Frame:
    path: Path
    track_id: str
    order: int  # position within its video, for keeping time order in animations
    brightness: float = 0.0
    contrast: float = 0.0
    sharpness: float = 0.0
    colorfulness: float = 0.0
    hash: int = 0
    score: float = 0.0

    def image(self) -> Image.Image:
        return load(self.path)


def extract(cfg: Config, video: Path, out_dir: Path, duration: float, count: int) -> list[Path]:
    """Evenly spaced keyframes across the video. Cached: delete out_dir to redo."""
    existing = sorted(out_dir.glob("*.jpg"))
    if existing:
        return existing
    out_dir.mkdir(parents=True, exist_ok=True)
    start = duration * EDGE_TRIM
    span = max(duration * (1 - 2 * EDGE_TRIM), 1.0)
    interval = span / count
    # -skip_frame nokey decodes keyframes only, which is many times faster than a full decode.
    tools.ffmpeg(cfg, "-skip_frame", "nokey", "-ss", f"{start:.3f}", "-t", f"{span:.3f}", "-i", video,
                 "-vf", f"fps=1/{interval:.4f}", "-frames:v", str(count), "-q:v", "2",
                 out_dir / "%03d.jpg")
    return sorted(out_dir.glob("*.jpg"))


def load(path: Path) -> Image.Image:
    with Image.open(path) as img:
        return trim_borders(img.convert("RGB"))


def trim_borders(img: Image.Image, dark: float = 0.07, flat: float = 0.03) -> Image.Image:
    """Crop letterbox/pillarbox bars: edge rows/columns that are both dark and uniform."""
    g = np.asarray(img.convert("L"), dtype=np.float32) / 255
    rows = np.where((g.mean(1) > dark) | (g.std(1) > flat))[0]
    cols = np.where((g.mean(0) > dark) | (g.std(0) > flat))[0]
    if not len(rows) or not len(cols):
        return img
    box = (int(cols[0]), int(rows[0]), int(cols[-1]) + 1, int(rows[-1]) + 1)
    if (box[2] - box[0]) * (box[3] - box[1]) < 0.5 * img.width * img.height:
        return img
    return img.crop(box)


def measure(frame: Frame) -> Frame:
    img = frame.image()
    img.thumbnail((256, 256))
    a = np.asarray(img, dtype=np.float32) / 255
    gray = a @ np.array([0.299, 0.587, 0.114], dtype=np.float32)
    lap = (4 * gray[1:-1, 1:-1] - gray[:-2, 1:-1] - gray[2:, 1:-1]
           - gray[1:-1, :-2] - gray[1:-1, 2:])
    r, g, b = a[..., 0], a[..., 1], a[..., 2]
    rg, yb = r - g, 0.5 * (r + g) - b
    frame.brightness = float(gray.mean())
    frame.contrast = float(gray.std())
    frame.sharpness = float(lap.var())
    # Hasler & Suesstrunk colourfulness metric.
    frame.colorfulness = float(np.hypot(rg.std(), yb.std()) + 0.3 * np.hypot(rg.mean(), yb.mean()))
    frame.hash = average_hash(img)
    return frame


def average_hash(img: Image.Image) -> int:
    small = np.asarray(img.convert("L").resize((8, 8), Image.Resampling.BOX), dtype=np.float32)
    bits = (small > small.mean()).flatten()
    return int("".join("1" if b else "0" for b in bits), 2)


def score(frames: list[Frame]) -> None:
    if not frames:
        return
    feats = np.array([[f.contrast, f.sharpness, f.colorfulness] for f in frames])
    ranks = feats.argsort(0).argsort(0) / max(len(frames) - 1, 1)
    scores = ranks @ np.array([0.25, 0.3, 0.45])
    for f, s in zip(frames, scores):
        penalty = max(abs(f.brightness - 0.5) - 0.3, 0) * 4  # too dark / blown out
        if f.contrast < 0.05:
            penalty += 1  # fades, flat title cards
        f.score = float(s) - penalty


def distinct(frames: list[Frame], max_distance: int = 10) -> list[Frame]:
    """Best-first, dropping near-duplicates of frames already kept."""
    kept: list[Frame] = []
    for f in sorted(frames, key=lambda f: f.score, reverse=True):
        if all(bin(f.hash ^ k.hash).count("1") > max_distance for k in kept):
            kept.append(f)
    return kept
