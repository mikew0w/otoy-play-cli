from PIL import Image, ImageDraw

from otoy.art import COVER_SIZE, best_crop, render_cover, render_icon, save_icon
from otoy.frames import trim_borders


def scene(w=640, h=360, subject_x=480, background=(200, 200, 200)):
    """Flat background with one busy, colourful subject off to the side."""
    img = Image.new("RGB", (w, h), background)
    d = ImageDraw.Draw(img)
    for i in range(0, 80, 8):
        d.rectangle([subject_x - 40 + i // 2, 140 + i // 2, subject_x + 40 - i // 2, 220 - i // 2],
                    outline=(255 * (i % 16 == 0), 40, 200))
    return img


def test_best_crop_finds_subject():
    left, top, right, bottom = best_crop(scene(), 1.0)
    assert (right - left, bottom - top) == (360, 360)
    assert left <= 480 <= right


def test_best_crop_zoom_stays_in_bounds():
    img = scene(subject_x=620)
    box = best_crop(img, 1.0, zoom=0.5)
    assert box[0] >= 0 and box[2] <= img.width and box[3] <= img.height


def test_trim_borders_removes_letterbox():
    img = Image.new("RGB", (640, 480), (0, 0, 0))
    img.paste(scene(640, 360), (0, 60))
    assert trim_borders(img).size == (640, 360)


def test_trim_borders_keeps_dark_scene_with_detail():
    img = scene()
    assert trim_borders(img).size == img.size


def test_covers_have_card_proportions():
    frames = [scene(subject_x=x) for x in (160, 320, 480)]
    for style, imgs in [("collage", frames), ("single", frames[:1]), ("crop", frames[:1])]:
        assert render_cover(imgs, style).size == COVER_SIZE


def test_icons_are_16x16_with_shared_palette(tmp_path):
    backgrounds = [(220, 60, 60), (60, 200, 60), (60, 60, 220), (230, 210, 40)]
    tiles = render_icon([scene(background=bg) for bg in backgrounds], colors=12)
    assert all(t.size == (16, 16) and t.mode == "P" for t in tiles)
    assert len({bytes(t.getpalette()) for t in tiles}) == 1
    assert len(tiles[0].getcolors()) <= 12

    path = tmp_path / "icon.gif"
    save_icon(tiles, path, 1000)
    with Image.open(path) as gif:
        assert gif.size == (16, 16)
        assert gif.n_frames == 4
