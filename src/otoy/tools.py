"""Thin wrappers around the external tools (yt-dlp, ffmpeg, ffprobe)."""

from __future__ import annotations

import shutil
import subprocess
from pathlib import Path

from otoy.config import Config


def require(tool: str, setting: str) -> str:
    if Path(tool).is_file() or shutil.which(tool):
        return tool
    raise SystemExit(
        f"Can't find {tool!r}. Install it or point `{setting}` in otoy.toml "
        f"(or the matching OTOY_* environment variable) at the executable."
    )


def ffmpeg(cfg: Config, *args: str | Path) -> None:
    cmd = [require(cfg.ffmpeg, "tools.ffmpeg"), "-hide_banner", "-loglevel", "error", "-y", *map(str, args)]
    subprocess.run(cmd, check=True)


def probe_duration(cfg: Config, path: Path) -> float:
    out = subprocess.run(
        [require(cfg.ffprobe, "tools.ffprobe"), "-v", "error", "-show_entries", "format=duration",
         "-of", "default=noprint_wrappers=1:nokey=1", str(path)],
        check=True, capture_output=True, text=True,
    ).stdout.strip()
    return float(out or 0)
