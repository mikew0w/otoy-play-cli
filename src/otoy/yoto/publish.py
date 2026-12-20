"""Publish step: upload audio, icons and cover, then create (or update) the Yoto playlist.

Every upload result is cached in the project's yoto-state.json keyed by the
local file's SHA-256, so re-running after a failure or an art tweak only
uploads what changed, and re-publishing updates the same playlist.
"""

from __future__ import annotations

import hashlib
import json
from pathlib import Path

from otoy.config import Config
from otoy.project import Manifest, Project
from otoy.yoto import auth
from otoy.yoto.api import YotoClient


def publish(project: Project, cfg: Config, *, title: str | None = None, dry_run: bool = False) -> None:
    manifest = project.load()
    state = _load_state(project)

    if dry_run:
        content = build_content(manifest, state, title)
        out = project.root / "content.preview.json"
        out.write_text(json.dumps(content, indent=2, ensure_ascii=False), "utf-8")
        print(f"Dry run: nothing uploaded. Playlist JSON written to {out}")
        return

    if not cfg.yoto_client_id:
        raise SystemExit("Set yoto.client_id in otoy.toml (or OTOY_YOTO_CLIENT_ID). See README.")
    client = YotoClient(lambda: auth.access_token(cfg.yoto_client_id))

    n = len(manifest.tracks)
    for i, track in enumerate(manifest.tracks, 1):
        audio = project.path(track.audio)
        if not audio or not audio.exists():
            raise SystemExit(f"Missing audio for {track.title!r}. Re-run `otoy fetch` or `otoy import`.")
        _cached(project, state, "audio", track.id, audio,
                lambda p, sha: client.upload_audio(p, sha), f"[{i}/{n}] audio: {track.title}")
        icon = project.path(track.icon)
        if icon and icon.exists():
            _cached(project, state, "icons", track.id, icon,
                    lambda p, _: client.upload_icon(p), f"[{i}/{n}] icon")

    cover = project.path(manifest.cover)
    if cover and cover.exists():
        _cached(project, state, "cover", "cover", cover, lambda p, _: client.upload_cover(p), "cover image")

    content = build_content(manifest, state, title)
    result = client.save_content(content)
    card_id = (result.get("card") or {}).get("cardId") or result.get("cardId")
    if card_id:
        state["cardId"] = card_id
        _save_state(project, state)
    verb = "Updated" if "cardId" in content else "Created"
    print(f"{verb} playlist {content['title']!r}" + (f" (card {card_id})" if card_id else "")
          + ". Link it to a MYO card from the Yoto app.")
    if cover and cover.exists():
        print(f"Cover image (to print for the card): {cover.resolve()}")


def build_content(manifest: Manifest, state: dict, title: str | None = None) -> dict:
    """Playlist JSON per https://yoto.dev/myo/how-playlists-work.md: one chapter per video,
    each holding a single track, so every video is its own skippable chapter with its icon."""
    chapters = []
    total_duration = total_size = 0
    for i, track in enumerate(manifest.tracks, 1):
        transcode = state.get("audio", {}).get(track.id, {}).get("result") or {}
        info = transcode.get("transcodedInfo") or {}
        icon_id = state.get("icons", {}).get(track.id, {}).get("result")
        icon = f"yoto:#{icon_id}" if icon_id else None
        duration = info.get("duration") or round(track.duration)
        size = info.get("fileSize") or 0
        total_duration += duration
        total_size += size
        key = f"{i:02d}"
        chapters.append({
            "key": key,
            "title": track.title,
            "overlayLabel": str(i),
            "display": {"icon16x16": icon},
            "tracks": [{
                "key": "01",
                "title": track.title,
                "trackUrl": f"yoto:#{transcode.get('transcodedSha256', '<pending upload>')}",
                "overlayLabel": str(i),
                "duration": duration,
                "fileSize": size,
                "channels": info.get("channels"),
                "format": info.get("format") or "mp3",
                "type": "audio",
                "display": {"icon16x16": icon},
            }],
        })

    content = {
        "title": title or manifest.title,
        "content": {"chapters": chapters},
        "metadata": {
            "description": title or manifest.title,
            "media": {
                "duration": total_duration,
                "fileSize": total_size,
                "readableFileSize": round(total_size / 1024 / 1024, 1),
            },
        },
    }
    cover_url = state.get("cover", {}).get("cover", {}).get("result")
    if cover_url:
        content["metadata"]["cover"] = {"imageL": cover_url}
    if state.get("cardId"):
        content["cardId"] = state["cardId"]
    return content


def _cached(project: Project, state: dict, kind: str, key: str, path: Path, upload, label: str):
    sha = hashlib.sha256(path.read_bytes()).hexdigest()
    entry = state.setdefault(kind, {}).get(key)
    if entry and entry.get("sha256") == sha:
        return entry["result"]
    print(f"uploading {label}")
    result = upload(path, sha)
    state[kind][key] = {"sha256": sha, "result": result}
    _save_state(project, state)
    return result


def _load_state(project: Project) -> dict:
    return json.loads(project.state_path.read_text("utf-8")) if project.state_path.exists() else {}


def _save_state(project: Project, state: dict) -> None:
    project.state_path.write_text(json.dumps(state, indent=2), "utf-8")
