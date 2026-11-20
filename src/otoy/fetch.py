"""Fetch step: yt-dlp downloads each video (low-res video + best audio, merged into
one file), then ffmpeg pulls an mp3 out of it. Keeping the video is the point:
the art step mines it for cover images and icons.
"""

from __future__ import annotations

import json
import subprocess
from pathlib import Path

from otoy import tools
from otoy.config import Config
from otoy.project import Manifest, Project, Track
from otoy.titles import clean_titles

VIDEO_EXTS = {".mkv", ".mp4", ".webm", ".mov", ".m4v"}
PLAYLIST_INFO = "playlist.info.json"


def fetch(url: str, project: Project, cfg: Config, items: str | None = None,
          extra_args: list[str] = ()) -> Manifest:
    project.media_dir.mkdir(parents=True, exist_ok=True)
    cmd = yt_dlp_command(cfg, url, project.media_dir, items, extra_args)
    print("$", " ".join(f'"{c}"' if " " in c else c for c in cmd))
    result = subprocess.run(cmd)
    if result.returncode != 0:
        # --ignore-errors keeps going past unavailable videos; yt-dlp still exits non-zero.
        print(f"yt-dlp exited with {result.returncode}; continuing with whatever downloaded.")

    manifest = build_manifest(url, project, cfg)
    if not manifest.tracks:
        raise SystemExit("Nothing was downloaded.")
    for track in manifest.tracks:
        audio = project.media_dir / f"{track.id}.mp3"
        if not audio.exists():
            print(f"extracting audio: {track.title}")
            extract_audio(cfg, project.path(track.video), audio, track.title)
        track.audio = project.rel(audio)
    project.save(manifest)
    return manifest


def yt_dlp_command(cfg: Config, url: str, media_dir: Path, items: str | None,
                   extra_args: list[str]) -> list[str]:
    h = cfg.max_height
    cmd = [
        tools.require(cfg.yt_dlp, "tools.yt_dlp"),
        "--format", f"bv*[height<={h}]+ba/b[height<={h}]/b",
        "--merge-output-format", "mkv",
        "--write-info-json", "--no-write-comments",
        "--ignore-errors", "--no-overwrites",
        "--paths", str(media_dir),
        "--output", "%(id)s.%(ext)s",
        "--output", f"pl_infojson:{PLAYLIST_INFO.removesuffix('.info.json')}.%(ext)s",
    ]
    if cfg.ffmpeg != "ffmpeg":
        cmd += ["--ffmpeg-location", cfg.ffmpeg]
    if items:
        cmd += ["--playlist-items", items]
    return [*cmd, *extra_args, url]


def build_manifest(url: str, project: Project, cfg: Config) -> Manifest:
    """Index everything in media/, keeping any titles hand-edited in an existing manifest."""
    media = project.media_dir
    old_manifest = project.load() if project.manifest_path.exists() else None
    previous = {t.id: t for t in old_manifest.tracks} if old_manifest else {}

    infos = []
    for path in media.glob("*.info.json"):
        if path.name == PLAYLIST_INFO:
            continue
        info = json.loads(path.read_text("utf-8"))
        video = find_video(media, info["id"])
        if video is None:
            print(f"skipping {info['id']}: metadata but no video file")
            continue
        infos.append((info, video))
    infos.sort(key=lambda iv: (iv[0].get("playlist_index") or 0, iv[0].get("title", "")))

    cleaned = clean_titles([info.get("title") or info["id"] for info, _ in infos])
    tracks = []
    for (info, video), title in zip(infos, cleaned):
        old = previous.get(info["id"])
        tracks.append(Track(
            id=info["id"],
            title=old.title if old else title,
            source_title=info.get("title") or info["id"],
            duration=float(info.get("duration") or tools.probe_duration(cfg, video)),
            video=project.rel(video),
            audio=old.audio if old else None,
            icon=old.icon if old else None,
        ))

    pl_path = media / PLAYLIST_INFO
    if old_manifest:
        title = old_manifest.title
    elif pl_path.exists():
        title = json.loads(pl_path.read_text("utf-8")).get("title")
    else:
        title = tracks[0].source_title if len(tracks) == 1 else None
    return Manifest(source_url=url, title=title or project.root.name, tracks=tracks,
                    cover=old_manifest.cover if old_manifest else None)


def find_video(media: Path, video_id: str) -> Path | None:
    for path in media.glob(f"{glob_escape(video_id)}.*"):
        if path.suffix.lower() in VIDEO_EXTS and path.stem == video_id:
            return path
    return None


def glob_escape(text: str) -> str:
    return "".join(f"[{c}]" if c in "[]*?" else c for c in text)


def extract_audio(cfg: Config, video: Path, out: Path, title: str) -> None:
    tmp = out.with_name(out.stem + ".tmp.mp3")
    tools.ffmpeg(cfg, "-i", video, "-map", "0:a:0", "-vn", "-c:a", "libmp3lame", "-q:a", "2",
                 "-metadata", f"title={title}", tmp)
    tmp.replace(out)
