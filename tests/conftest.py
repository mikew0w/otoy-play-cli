"""Fixtures build synthetic media with ffmpeg so the test suite never needs real downloads."""

from __future__ import annotations

import json
import shutil

import pytest

from otoy import tools
from otoy.config import Config
from otoy.fetch import build_manifest, extract_audio
from otoy.project import Project

needs_ffmpeg = pytest.mark.skipif(not shutil.which("ffmpeg"), reason="ffmpeg not on PATH")

# (id, title, lavfi video source) - distinct looks so frame scoring has something to rank.
SYNTHETIC = [
    ("vidAAA", "Show | The Red One | Show Classic", "testsrc2=size=640x360:rate=10"),
    ("vidBBB", "Show | The Blue One | Show Classic", "mandelbrot=size=640x360:rate=10"),
    ("vidCCC", "Show | The Green One | Show Classic", "smptehdbars=size=640x360:rate=10"),
]


@pytest.fixture
def cfg(tmp_path) -> Config:
    return Config(work_dir=tmp_path / "work")


@pytest.fixture
def synthetic_project(tmp_path, cfg) -> Project:
    project = Project(cfg.work_dir / "synthetic")
    project.media_dir.mkdir(parents=True)
    for index, (vid, title, src) in enumerate(SYNTHETIC, 1):
        # Rotation keeps frames visually distinct over time, like real footage.
        tools.ffmpeg(cfg, "-f", "lavfi", "-i", src, "-f", "lavfi", "-i", "sine=frequency=440",
                     "-vf", "rotate=PI*t/6:fillcolor=gray", "-t", "12", "-c:v", "libx264", "-g", "10", "-pix_fmt", "yuv420p", "-c:a", "aac",
                     "-shortest", project.media_dir / f"{vid}.mkv")
        info = {"id": vid, "title": title, "duration": 12, "playlist_index": index}
        (project.media_dir / f"{vid}.info.json").write_text(json.dumps(info), "utf-8")
    (project.media_dir / "playlist.info.json").write_text(json.dumps({"title": "Synthetic Show"}), "utf-8")

    manifest = build_manifest("https://example.invalid/playlist?list=synthetic", project, cfg)
    for track in manifest.tracks:
        audio = project.media_dir / f"{track.id}.mp3"
        extract_audio(cfg, project.path(track.video), audio, track.title)
        track.audio = project.rel(audio)
    project.save(manifest)
    return project
