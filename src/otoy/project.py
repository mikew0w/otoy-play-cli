"""A project is one playlist's working folder under work/. Nothing in it is committed.

work/<name>/
  manifest.json      playlist + track list (written by `otoy fetch` or `otoy import`)
  media/             yt-dlp output: <id>.mkv, <id>.info.json, plus our <id>.mp3;
                     for `otoy import`, <id>.mp3 and a copy of the track's image
  frames/<id>/       candidate stills pulled from each video
  art/               cover.jpg, cover-candidates/, icons/<id>.gif
  preview.html       local preview of the generated art
  yoto-state.json    upload cache (media ids, card id) for resumable publishing
"""

from __future__ import annotations

import json
import re
from dataclasses import asdict, dataclass
from pathlib import Path
from urllib.parse import parse_qs, urlparse


@dataclass
class Track:
    id: str
    title: str  # cleaned title used on the card
    source_title: str
    duration: float
    video: str | None  # path relative to the project dir
    audio: str | None
    icon: str | None = None  # set by the art step
    image: str | None = None  # imported track image; the art step uses it when there is no video


@dataclass
class Manifest:
    source_url: str
    title: str
    tracks: list[Track]
    cover: str | None = None

    @classmethod
    def from_dict(cls, data: dict) -> Manifest:
        tracks = [Track(**t) for t in data.pop("tracks")]
        return cls(tracks=tracks, **data)


class Project:
    def __init__(self, root: Path):
        self.root = root
        self.media_dir = root / "media"
        self.frames_dir = root / "frames"
        self.art_dir = root / "art"
        self.manifest_path = root / "manifest.json"
        self.state_path = root / "yoto-state.json"
        self.preview_path = root / "preview.html"

    @classmethod
    def resolve(cls, ref: str, work_dir: Path) -> Project:
        """Accept either a project path or a bare name under the work dir."""
        path = Path(ref)
        if not (path / "manifest.json").exists():
            path = work_dir / ref
        if not (path / "manifest.json").exists():
            raise SystemExit(f"No project at {ref!r} (looked for manifest.json). Run `otoy fetch` or `otoy import` first.")
        return cls(path)

    def path(self, rel: str | None) -> Path | None:
        return self.root / rel if rel else None

    def rel(self, path: Path) -> str:
        return path.relative_to(self.root).as_posix()

    def load(self) -> Manifest:
        return Manifest.from_dict(json.loads(self.manifest_path.read_text("utf-8")))

    def save(self, manifest: Manifest) -> None:
        self.root.mkdir(parents=True, exist_ok=True)
        self.manifest_path.write_text(json.dumps(asdict(manifest), indent=2, ensure_ascii=False), "utf-8")


def name_from_url(url: str) -> str:
    """Stable folder name from a URL without a network round trip."""
    parsed = urlparse(url)
    query = parse_qs(parsed.query)
    for key in ("list", "v"):
        if query.get(key):
            return _slug(query[key][0])
    tail = parsed.path.rstrip("/").rsplit("/", 1)[-1]
    return _slug(tail or parsed.netloc or "project")


def _slug(text: str) -> str:
    return re.sub(r"[^A-Za-z0-9_-]+", "-", text).strip("-") or "project"
