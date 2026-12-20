"""Import step for local files: a folder of audio files (and optionally one image per
track) becomes a project, in place of `otoy fetch`.

Files pair by their leading number: `3.music box.wav` goes with `3.music box.jpg`
(or any `3.*.jpg`); the rest of the name becomes the track title. Files without a
number pair by identical name and sort after the numbered ones. Audio is converted
to mp3 and images are copied into the project, so the project never refers back to
the source folder after import.
"""

from __future__ import annotations

import re
import shutil
from pathlib import Path

from otoy import tools
from otoy.config import Config
from otoy.fetch import extract_audio
from otoy.project import Manifest, Project, Track, _slug

AUDIO_EXTS = {".wav", ".flac", ".mp3", ".m4a", ".ogg", ".aac"}
IMAGE_EXTS = {".jpg", ".jpeg", ".png"}
_NUMBERED = re.compile(r"^\s*(\d+)\s*[.\-_)\s]\s*(.*)$")


def import_folder(audio_dir: Path, project: Project, cfg: Config, image_dir: Path | None = None) -> Manifest:
    if not audio_dir.is_dir():
        raise SystemExit(f"Not a folder: {audio_dir}")
    image_dir = image_dir or audio_dir
    if not image_dir.is_dir():
        raise SystemExit(f"Not a folder: {image_dir}")

    audio_files = sorted((p for p in audio_dir.iterdir() if p.suffix.lower() in AUDIO_EXTS), key=sort_key)
    if not audio_files:
        raise SystemExit(f"No audio files ({', '.join(sorted(AUDIO_EXTS))}) in {audio_dir}")
    images = index_images(image_dir)

    old = project.load() if project.manifest_path.exists() else None
    previous = {t.id: t for t in old.tracks} if old else {}
    project.media_dir.mkdir(parents=True, exist_ok=True)

    tracks, seen = [], set()
    for src in audio_files:
        number, title = split_name(src.stem)
        track_id = unique_id(_slug(src.stem).lower(), seen)
        prior = previous.get(track_id)
        title = prior.title if prior else title

        audio = project.media_dir / f"{track_id}.mp3"
        if not audio.exists() or audio.stat().st_mtime < src.stat().st_mtime:
            print(f"converting audio: {src.name}")
            extract_audio(cfg, src, audio, title)

        image_rel = None
        image_src = images.get(number if number is not None else src.stem.casefold())
        if image_src:
            image = project.media_dir / f"{track_id}{image_src.suffix.lower()}"
            shutil.copy2(image_src, image)
            image_rel = project.rel(image)
        else:
            print(f"no image for {src.name}; it will get no icon")

        tracks.append(Track(
            id=track_id, title=title, source_title=src.stem,
            duration=tools.probe_duration(cfg, audio),
            video=None, audio=project.rel(audio), image=image_rel,
            icon=prior.icon if prior else None,
        ))

    manifest = Manifest(source_url=str(audio_dir.resolve()), title=old.title if old else audio_dir.name,
                        tracks=tracks, cover=old.cover if old else None)
    project.save(manifest)
    return manifest


def split_name(stem: str) -> tuple[int | None, str]:
    """`3.music box` -> (3, "music box"); `intro` -> (None, "intro")."""
    m = _NUMBERED.match(stem)
    if m and m.group(2).strip():
        return int(m.group(1)), m.group(2).strip()
    return None, stem.strip()


def sort_key(path: Path) -> tuple:
    number, title = split_name(path.stem)
    return (number is None, number or 0, title.casefold())


def index_images(image_dir: Path) -> dict[int | str, Path]:
    """Images keyed by leading number, or by lower-cased name when unnumbered."""
    out: dict[int | str, Path] = {}
    for path in sorted(image_dir.iterdir(), key=sort_key):
        if path.suffix.lower() not in IMAGE_EXTS:
            continue
        number, _ = split_name(path.stem)
        key = number if number is not None else path.stem.casefold()
        if key in out:
            print(f"ignoring {path.name}: {out[key].name} already matches the same track")
            continue
        out[key] = path
    return out


def unique_id(base: str, seen: set[str]) -> str:
    track_id, n = base, 2
    while track_id in seen:
        track_id, n = f"{base}-{n}", n + 1
    seen.add(track_id)
    return track_id
