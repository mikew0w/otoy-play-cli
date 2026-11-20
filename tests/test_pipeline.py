from PIL import Image

from otoy.art import COVER_SIZE, make_art
from otoy.fetch import yt_dlp_command
from otoy.project import name_from_url
from otoy.yoto.publish import build_content

from conftest import needs_ffmpeg


@needs_ffmpeg
def test_synthetic_playlist_end_to_end(synthetic_project, cfg):
    project = synthetic_project
    manifest = project.load()
    assert [t.title for t in manifest.tracks] == ["The Red One", "The Blue One", "The Green One"]
    assert manifest.title == "Synthetic Show"
    assert all(project.path(t.audio).exists() for t in manifest.tracks)

    make_art(project, cfg, frames_per_video=8)
    manifest = project.load()
    with Image.open(project.path(manifest.cover)) as cover:
        assert cover.size == COVER_SIZE
    for track in manifest.tracks:
        with Image.open(project.path(track.icon)) as icon:
            assert icon.size == (16, 16)
            assert icon.format == "GIF"
    assert project.preview_path.exists()
    assert list((project.art_dir / "cover-candidates").glob("*.jpg"))


@needs_ffmpeg
def test_playlist_json_shape(synthetic_project):
    manifest = synthetic_project.load()
    state = {
        "audio": {t.id: {"result": {"transcodedSha256": f"sha-{t.id}",
                                    "transcodedInfo": {"duration": 12, "fileSize": 1000,
                                                       "channels": "stereo", "format": "aac"}}}
                  for t in manifest.tracks},
        "icons": {manifest.tracks[0].id: {"result": "icon-media-id"}},
        "cover": {"cover": {"result": "https://example.invalid/cover"}},
        "cardId": "abc",
    }
    content = build_content(manifest, state)
    chapters = content["content"]["chapters"]
    assert [c["key"] for c in chapters] == ["01", "02", "03"]
    first = chapters[0]["tracks"][0]
    assert first["trackUrl"] == f"yoto:#sha-{manifest.tracks[0].id}"
    assert first["display"]["icon16x16"] == "yoto:#icon-media-id"
    assert chapters[1]["display"]["icon16x16"] is None
    assert content["metadata"]["cover"]["imageL"] == "https://example.invalid/cover"
    assert content["metadata"]["media"]["duration"] == 36
    assert content["cardId"] == "abc"


def test_yt_dlp_keeps_video_and_names_by_id(cfg, tmp_path, monkeypatch):
    monkeypatch.setattr("otoy.tools.require", lambda tool, setting: tool)
    cmd = yt_dlp_command(cfg, "https://example.invalid/x", tmp_path, "1-3", ["--limit-rate", "1M"])
    assert "--extract-audio" not in cmd
    assert cmd[cmd.index("--format") + 1].startswith("bv*[height<=480]+ba")
    assert "%(id)s.%(ext)s" in cmd
    assert cmd[-3:] == ["--limit-rate", "1M", "https://example.invalid/x"]


def test_name_from_url():
    assert name_from_url("https://www.youtube.com/playlist?list=PLabc_123") == "PLabc_123"
    assert name_from_url("https://www.youtube.com/watch?v=xyz&t=3") == "xyz"
    assert name_from_url("https://example.invalid/some/path/") == "path"
