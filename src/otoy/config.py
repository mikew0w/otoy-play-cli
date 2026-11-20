"""Settings, layered: defaults < otoy.toml < OTOY_* environment variables < CLI flags."""

from __future__ import annotations

import os
import sys
import tomllib
from dataclasses import dataclass
from pathlib import Path

CONFIG_FILE = Path("otoy.toml")


@dataclass
class Config:
    yt_dlp: str = "yt-dlp"
    ffmpeg: str = "ffmpeg"
    ffprobe: str = "ffprobe"
    work_dir: Path = Path("work")
    max_height: int = 480
    yoto_client_id: str = ""


def load(path: Path = CONFIG_FILE) -> Config:
    cfg = Config()
    if path.exists():
        data = tomllib.loads(path.read_text("utf-8"))
        tools = data.get("tools", {})
        download = data.get("download", {})
        yoto = data.get("yoto", {})
        cfg.yt_dlp = tools.get("yt_dlp", cfg.yt_dlp)
        cfg.ffmpeg = tools.get("ffmpeg", cfg.ffmpeg)
        cfg.ffprobe = tools.get("ffprobe", cfg.ffprobe)
        cfg.work_dir = Path(download.get("work_dir", cfg.work_dir))
        cfg.max_height = int(download.get("max_height", cfg.max_height))
        cfg.yoto_client_id = yoto.get("client_id", cfg.yoto_client_id)

    env = os.environ
    cfg.yt_dlp = env.get("OTOY_YT_DLP", cfg.yt_dlp)
    cfg.ffmpeg = env.get("OTOY_FFMPEG", cfg.ffmpeg)
    cfg.ffprobe = env.get("OTOY_FFPROBE", cfg.ffprobe)
    cfg.work_dir = Path(env.get("OTOY_WORK_DIR", cfg.work_dir))
    cfg.yoto_client_id = env.get("OTOY_YOTO_CLIENT_ID", cfg.yoto_client_id)
    return cfg


def user_state_dir() -> Path:
    """Per-user directory for secrets (OAuth tokens). Deliberately outside the repo."""
    if sys.platform == "win32":
        base = Path(os.environ.get("APPDATA", Path.home() / "AppData" / "Roaming"))
    elif sys.platform == "darwin":
        base = Path.home() / "Library" / "Application Support"
    else:
        base = Path(os.environ.get("XDG_CONFIG_HOME", Path.home() / ".config"))
    return base / "otoy-play"
