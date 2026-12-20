"""Art step: a portrait card cover for the playlist and a 16x16 pixel-art icon per track.

Source pictures are stills mined from each track's video or, for tracks made by
`otoy import`, the track's own image.

Cover: https://yoto.dev/myo/uploading-cover-images.md (uploaded with autoconvert,
so exact size is not critical; we render at card proportions).
Icons: https://yoto.dev/icons/uploading-animated-gifs.md (must be exactly 16x16,
GIF or PNG, uploaded without autoconvert so animation survives).
"""

from __future__ import annotations

import shutil
from pathlib import Path

import numpy as np
from PIL import Image, ImageEnhance, ImageFilter, ImageOps

from otoy import frames as framelib
from otoy.config import Config
from otoy.frames import Frame
from otoy.preview import write_preview
from otoy.project import Project

COVER_SIZE = (638, 1011)  # MYO card proportions (credit-card ratio, portrait)
COVER_STYLES = ("collage", "single", "crop", "grid")  # grid: one tile per track
ICON_SIZE = 16
_ICON_OVERSAMPLE = 4  # icons are drawn at 64x64, then reduced to 16x16
ICON_MODES = ("slideshow", "still")
COVER_CANDIDATES = 6
# Designed tiles usually carry a frame or margin; cropping in gives the subject more of the 16 pixels.
IMAGE_ICON_ZOOM = 0.85


def make_art(project: Project, cfg: Config, *, cover_style: str | None = None,
             cover_image: Path | None = None, icon_mode: str = "slideshow",
             icon_frames: int = 4, icon_colors: int = 16, icon_ms: int = 1200,
             frames_per_video: int = 24, icon_zoom: float | None = None) -> None:
    manifest = project.load()
    pool: list[Frame] = []
    by_track: dict[str, list[Frame]] = {}
    for track in manifest.tracks:
        video = project.path(track.video)
        image = project.path(track.image)
        if video and video.exists():
            print(f"scanning frames: {track.title}")
            paths = framelib.extract(cfg, video, project.frames_dir / track.id, track.duration, frames_per_video)
        elif image and image.exists():
            paths = [image]
        else:
            print(f"no video or image for {track.title!r}; it will get no icon")
            continue
        found = [framelib.measure(Frame(p, track.id, i)) for i, p in enumerate(paths)]
        by_track[track.id] = found
        pool += found
    framelib.score(pool)
    if cover_style is None:
        # Imported image tiles are made to be seen whole; video frames suit a collage.
        cover_style = "collage" if any(t.video for t in manifest.tracks) else "grid"

    project.art_dir.mkdir(parents=True, exist_ok=True)
    best = framelib.distinct(pool)
    save_candidates(best[:COVER_CANDIDATES], project.art_dir / "cover-candidates")

    if cover_image:
        cover_src = [framelib.load(cover_image)]
    elif cover_style == "grid":
        # Each track's best picture, in playlist order.
        cover_src = [max(by_track[t.id], key=lambda f: f.score).image()
                     for t in manifest.tracks if by_track.get(t.id)]
    else:
        cover_src = [f.image() for f in pick_cover_frames(best, 3 if cover_style == "collage" else 1)]
    if cover_src:
        cover_path = project.art_dir / "cover.jpg"
        render_cover(cover_src, cover_style).save(cover_path, quality=92)
        manifest.cover = project.rel(cover_path)

    icon_dir = project.art_dir / "icons"
    if icon_dir.exists():
        shutil.rmtree(icon_dir)
    icon_dir.mkdir()
    for track in manifest.tracks:
        candidates = framelib.distinct(by_track.get(track.id, []))
        if not candidates:
            track.icon = None
            continue
        count = icon_frames if icon_mode == "slideshow" else 1
        picks = sorted(candidates[:count], key=lambda f: f.order)
        zoom = icon_zoom or (IMAGE_ICON_ZOOM if not track.video and track.image else 1.0)
        tiles = render_icon([f.image() for f in picks], icon_colors, zoom)
        path = icon_dir / f"{track.id}.{'gif' if len(tiles) > 1 else 'png'}"
        save_icon(tiles, path, icon_ms)
        track.icon = project.rel(path)

    project.save(manifest)
    write_preview(project, manifest)
    # Full paths, so the files are easy to open or print straight from the terminal.
    print("art written:")
    if manifest.cover:
        print(f"  cover:   {project.path(manifest.cover).resolve()}")
    print(f"  icons:   {icon_dir.resolve()}")
    print(f"  preview: {project.preview_path.resolve()}")


def pick_cover_frames(best: list[Frame], n: int) -> list[Frame]:
    """Top frames, preferring one per track so a collage shows the playlist's range."""
    picks, seen = [], set()
    for f in best:
        if f.track_id not in seen:
            picks.append(f)
            seen.add(f.track_id)
        if len(picks) == n:
            return picks
    picks += [f for f in best if f not in picks][: n - len(picks)]
    return picks


def save_candidates(frames: list[Frame], out_dir: Path) -> None:
    if out_dir.exists():
        shutil.rmtree(out_dir)
    out_dir.mkdir(parents=True)
    for i, f in enumerate(frames, 1):
        f.image().save(out_dir / f"{i:02d}-{f.track_id}.jpg", quality=92)


# --- Cropping -------------------------------------------------------------

def saliency(img: Image.Image) -> np.ndarray:
    """Cheap "interestingness" map: edge energy plus saturation, with a centre bias."""
    a = np.asarray(img.filter(ImageFilter.GaussianBlur(1)), dtype=np.float32) / 255
    gray = a.mean(2)
    edges = np.zeros_like(gray)
    edges[:, 1:] += np.abs(np.diff(gray, axis=1))
    edges[1:, :] += np.abs(np.diff(gray, axis=0))
    sat = a.max(2) - a.min(2)
    s = edges / (edges.mean() + 1e-6) + sat / (sat.mean() + 1e-6)
    h, w = s.shape
    yy, xx = np.mgrid[0:h, 0:w]
    centre = np.exp(-(((xx - w / 2) / (0.6 * w)) ** 2 + ((yy - h / 2) / (0.6 * h)) ** 2))
    return s * centre


def best_crop(img: Image.Image, aspect: float, zoom: float = 1.0) -> tuple[int, int, int, int]:
    """Box of the given aspect (w/h), `zoom` times the largest that fits, over the busiest area."""
    w, h = img.size
    cw, ch = (h * aspect, h) if w / h > aspect else (w, w / aspect)
    cw, ch = cw * zoom, ch * zoom

    scale = 128 / max(w, h)
    small = img.resize((max(1, round(w * scale)), max(1, round(h * scale))), Image.Resampling.BILINEAR)
    s = saliency(small)
    integral = np.pad(s.cumsum(0).cumsum(1), ((1, 0), (1, 0)))
    sh, sw = s.shape
    wh, ww = max(1, min(sh, round(ch * scale))), max(1, min(sw, round(cw * scale)))
    sums = (integral[wh:, ww:] - integral[:-wh, ww:] - integral[wh:, :-ww] + integral[:-wh, :-ww])
    y, x = np.unravel_index(np.argmax(sums), sums.shape)

    left = min(max(0, round(x / scale)), w - round(cw))
    top = min(max(0, round(y / scale)), h - round(ch))
    return left, top, left + round(cw), top + round(ch)


def fit(img: Image.Image, size: tuple[int, int], zoom: float = 1.0) -> Image.Image:
    box = best_crop(img, size[0] / size[1], zoom)
    return img.crop(box).resize(size, Image.Resampling.LANCZOS)


# --- Cover ----------------------------------------------------------------

def render_cover(images: list[Image.Image], style: str) -> Image.Image:
    W, H = COVER_SIZE
    if style == "grid" and len(images) >= 2:
        return render_grid(images)
    if style == "collage" and len(images) >= 2:
        gap = 6
        slot = (W, (H - gap * (len(images) - 1)) // len(images))
        canvas = Image.new("RGB", COVER_SIZE, dominant_dark(images[0]))
        y = 0
        for img in images:
            canvas.paste(fit(img, slot), (0, y))
            y += slot[1] + gap
        return canvas
    img = images[0]
    if style == "crop":
        return fit(img, COVER_SIZE)
    # "single" (and collage with one image): blurred backdrop, whole frame on top.
    bg = ImageOps.fit(img, COVER_SIZE, Image.Resampling.LANCZOS).filter(ImageFilter.GaussianBlur(28))
    bg = ImageEnhance.Brightness(bg).enhance(0.6)
    margin = 28
    fg_w = W - 2 * margin
    fg = img.resize((fg_w, round(img.height * fg_w / img.width)), Image.Resampling.LANCZOS)
    bg.paste(fg, (margin, (H - fg.height) // 2))
    return bg


def render_grid(images: list[Image.Image], gap: int = 10) -> Image.Image:
    """Square tiles in the grid shape that makes them largest, centred on a dark backdrop."""
    W, H = COVER_SIZE
    n = len(images)

    def tile_size(cols: int) -> int:
        rows = -(-n // cols)
        return min((W - gap * (cols + 1)) // cols, (H - gap * (rows + 1)) // rows)

    cols = max(range(1, n + 1), key=tile_size)
    rows, size = -(-n // cols), tile_size(cols)
    canvas = Image.new("RGB", COVER_SIZE, dominant_dark(_strip(images)))
    top = (H - rows * size - (rows - 1) * gap) // 2
    for r in range(rows):
        row = images[r * cols:(r + 1) * cols]
        # A short last row is centred rather than left-aligned.
        left = (W - len(row) * size - (len(row) - 1) * gap) // 2
        for c, img in enumerate(row):
            tile = ImageOps.fit(img, (size, size), Image.Resampling.LANCZOS)
            canvas.paste(tile, (left + c * (size + gap), top + r * (size + gap)))
    return canvas


def _strip(images: list[Image.Image]) -> Image.Image:
    """All images side by side at a small size, for whole-set colour statistics."""
    strip = Image.new("RGB", (32 * len(images), 32))
    for i, img in enumerate(images):
        strip.paste(ImageOps.fit(img, (32, 32), Image.Resampling.BOX), (32 * i, 0))
    return strip


def dominant_dark(img: Image.Image) -> tuple[int, int, int]:
    r, g, b = ImageOps.fit(img, (1, 1), Image.Resampling.BOX).getpixel((0, 0))
    return r // 4, g // 4, b // 4


# --- Icons ----------------------------------------------------------------

def render_icon(images: list[Image.Image], colors: int = 16, zoom: float = 1.0) -> list[Image.Image]:
    """16x16 tiles sharing one limited palette, so animation frames don't flicker.

    Tiles are quantized at 4x size and then shrunk by majority vote per 4x4 block,
    which keeps flat colours crisp instead of averaging them into mud.
    """
    big = ICON_SIZE * _ICON_OVERSAMPLE
    tiles = []
    for img in images:
        tile = fit(img, (big, big), zoom)
        tile = ImageEnhance.Color(tile).enhance(1.4)
        tile = ImageEnhance.Contrast(tile).enhance(1.15)
        # Gently lift shadows: dark pixels read as "off" on the player's LED display.
        tile = tile.point(lambda v: round(255 * (v / 255) ** 0.9))
        tiles.append(tile)

    strip = Image.new("RGB", (big * len(tiles), big))
    for i, tile in enumerate(tiles):
        strip.paste(tile, (i * big, 0))
    palette = strip.quantize(colors, method=Image.Quantize.MEDIANCUT, dither=Image.Dither.NONE)
    return [_majority_downscale(t.quantize(palette=palette, dither=Image.Dither.NONE)) for t in tiles]


def _majority_downscale(tile: Image.Image) -> Image.Image:
    k = _ICON_OVERSAMPLE
    idx = np.asarray(tile)
    blocks = idx.reshape(ICON_SIZE, k, ICON_SIZE, k).transpose(0, 2, 1, 3).reshape(ICON_SIZE, ICON_SIZE, k * k)
    counts = np.apply_along_axis(np.bincount, 2, blocks, minlength=256)
    out = Image.frombytes("P", (ICON_SIZE, ICON_SIZE), counts.argmax(2).astype(np.uint8).tobytes())
    out.putpalette(tile.getpalette())
    return out


def save_icon(tiles: list[Image.Image], path: Path, frame_ms: int) -> None:
    if len(tiles) == 1:
        # Yoto rejects palette PNGs: "PNG Image must be in 24-bit RGBA colour format."
        tiles[0].convert("RGBA").save(path)
    else:
        tiles[0].save(path, save_all=True, append_images=tiles[1:], duration=frame_ms,
                      loop=0, disposal=2, optimize=False)
