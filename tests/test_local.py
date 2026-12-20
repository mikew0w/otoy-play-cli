import json

from PIL import Image, ImageDraw

from otoy import tools
from otoy.art import COVER_SIZE, make_art, render_cover
from otoy.local import import_folder, split_name
from otoy.project import Project
from otoy.yoto.publish import build_content

from conftest import needs_ffmpeg

COLORS = ["red", "royalblue", "seagreen"]


def make_folder(cfg, folder, names, image_names):
    folder.mkdir(parents=True, exist_ok=True)
    for i, name in enumerate(names):
        tools.ffmpeg(cfg, "-f", "lavfi", "-i", f"sine=frequency={300 + 100 * i}", "-t", "2", folder / f"{name}.wav")
    for i, name in enumerate(image_names):
        img = Image.new("RGB", (90, 90), "khaki")
        ImageDraw.Draw(img).ellipse((20, 20, 70, 70), fill=COLORS[i % len(COLORS)])
        img.save(folder / f"{name}.jpg")


def test_split_name():
    assert split_name("3.second song") == (3, "second song")
    assert split_name("10 - finale") == (10, "finale")
    assert split_name("intro") == (None, "intro")
    assert split_name("2024") == (None, "2024")  # a bare number is a title, not an index


@needs_ffmpeg
def test_import_pairs_by_number_and_makes_art(cfg, tmp_path):
    src = tmp_path / "music"
    # Numeric order, not string order; images only need the same leading number.
    make_folder(cfg, src, ["10.finale", "2.theme", "1.intro"], ["1.opening", "10.finale", "2.theme"])
    project = Project(cfg.work_dir / "music")

    manifest = import_folder(src, project, cfg)
    assert [t.title for t in manifest.tracks] == ["intro", "theme", "finale"]
    assert manifest.title == "music"
    for track in manifest.tracks:
        assert project.path(track.audio).suffix == ".mp3"
        assert project.path(track.audio).exists()
        assert project.path(track.image).exists()
        assert track.video is None
        assert 1.5 < track.duration < 2.5

    make_art(project, cfg)
    manifest = project.load()
    with Image.open(project.path(manifest.cover)) as cover:
        assert cover.size == COVER_SIZE
    for track in manifest.tracks:
        with Image.open(project.path(track.icon)) as icon:
            assert icon.size == (16, 16)
            assert icon.format == "PNG"  # one picture per track: a still, not an animation
            assert icon.mode == "RGBA"  # Yoto rejects palette PNGs

    content = build_content(manifest, {})
    assert [c["title"] for c in content["content"]["chapters"]] == ["intro", "theme", "finale"]


@needs_ffmpeg
def test_reimport_keeps_edited_titles_and_allows_missing_images(cfg, tmp_path):
    src = tmp_path / "music"
    make_folder(cfg, src, ["1.one", "2.two"], ["1.one"])
    project = Project(cfg.work_dir / "music")
    manifest = import_folder(src, project, cfg)
    assert manifest.tracks[1].image is None

    data = json.loads(project.manifest_path.read_text("utf-8"))
    data["tracks"][0]["title"] = "The First"
    project.manifest_path.write_text(json.dumps(data), "utf-8")
    manifest = import_folder(src, project, cfg)
    assert [t.title for t in manifest.tracks] == ["The First", "two"]

    make_art(project, cfg)
    manifest = project.load()
    assert manifest.tracks[0].icon and manifest.tracks[1].icon is None


def test_grid_cover_fits_every_tile():
    tiles = [Image.new("RGB", (90, 90), c) for c in ["red", "blue", "green", "yellow", "purple"] * 4][:18]
    cover = render_cover(tiles, "grid")
    assert cover.size == COVER_SIZE
    # 18 tiles land in a 3x6 grid: the centre of the top-left tile is the first tile's colour.
    assert cover.getpixel((COVER_SIZE[0] // 2 - 166, 120))[0] > 200
