"""Command line: otoy {doctor,fetch,import,art,publish,run,login,logout}."""

from __future__ import annotations

import argparse
import shutil
import subprocess
import sys
from pathlib import Path

from otoy import config
from otoy.art import COVER_STYLES, ICON_MODES, make_art
from otoy.project import Project, _slug, name_from_url

USAGE_NOTE = """\
Only use this with media you have the right to download and copy, and check the
terms of the site you download from. See README "Responsible use"."""


def main(argv: list[str] | None = None) -> int:
    parser = build_parser()
    # Everything after a bare "--" goes straight to yt-dlp.
    argv = sys.argv[1:] if argv is None else argv
    extra: list[str] = []
    if "--" in argv:
        i = argv.index("--")
        argv, extra = argv[:i], argv[i + 1:]
    args = parser.parse_args(argv)
    args.extra = extra
    cfg = config.load()
    result = args.func(args, cfg)
    # Only an int is an exit status; some commands return their Project for `run` to chain.
    return result if isinstance(result, int) else 0


def build_parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(prog="otoy", description="Video playlist -> Yoto MYO playlist with generated art.",
                                epilog=USAGE_NOTE, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = p.add_subparsers(required=True, metavar="command")

    s = sub.add_parser("doctor", help="check prerequisites")
    s.set_defaults(func=cmd_doctor)

    def fetch_args(s):
        s.add_argument("url", help="playlist or video URL (anything yt-dlp supports)")
        s.add_argument("--name", help="project folder name under the work dir (default: from URL)")
        s.add_argument("--items", help="yt-dlp --playlist-items, e.g. 1-5,8")

    def art_args(s):
        s.add_argument("--cover-style", choices=COVER_STYLES,
                       help="default: collage for videos, grid (one tile per track) for imported images")
        s.add_argument("--cover-image", type=Path, help="use this image for the cover instead of picking frames")
        s.add_argument("--icon-mode", choices=ICON_MODES, default="slideshow",
                       help="slideshow: animated GIF of a few frames; still: one PNG")
        s.add_argument("--icon-frames", type=int, default=4)
        s.add_argument("--icon-colors", type=int, default=16, help="palette size for icons")
        s.add_argument("--icon-ms", type=int, default=1200, help="ms per icon animation frame")
        s.add_argument("--frames-per-video", type=int, default=24, help="stills sampled per video")
        s.add_argument("--icon-zoom", type=float,
                       help="crop icons in to this share of the picture (default: 1 for video, 0.85 for imported images)")

    s = sub.add_parser("fetch", help="download videos and extract mp3s (extra yt-dlp args after --)")
    fetch_args(s)
    s.set_defaults(func=cmd_fetch)

    s = sub.add_parser("import", help="make a project from a folder of audio files (and one image per track)")
    s.add_argument("folder", type=Path, help="folder of audio files, e.g. 1.intro.wav, 2.theme.wav")
    s.add_argument("--images", type=Path,
                   help="folder of track images, paired by leading number (default: the audio folder)")
    s.add_argument("--name", help="project folder name under the work dir (default: the folder's name)")
    s.set_defaults(func=cmd_import)

    s = sub.add_parser("art", help="generate cover image and track icons")
    s.add_argument("project", help="project folder or name")
    art_args(s)
    s.set_defaults(func=cmd_art)

    s = sub.add_parser("publish", help="upload to Yoto and create/update the playlist")
    s.add_argument("project")
    s.add_argument("--title", help="playlist title (default: source playlist title)")
    s.add_argument("--dry-run", action="store_true", help="write the playlist JSON locally, upload nothing")
    s.set_defaults(func=cmd_publish)

    s = sub.add_parser("run", help="fetch + art (+ publish with --publish)")
    fetch_args(s)
    art_args(s)
    s.add_argument("--publish", action="store_true")
    s.add_argument("--title")
    s.set_defaults(func=cmd_run)

    s = sub.add_parser("login", help="sign in to Yoto in your browser")
    s.set_defaults(func=cmd_login)
    s = sub.add_parser("logout", help="forget stored Yoto tokens")
    s.set_defaults(func=cmd_logout)
    return p


def cmd_fetch(args, cfg) -> Project:
    from otoy.fetch import fetch

    project = Project(cfg.work_dir / (args.name or name_from_url(args.url)))
    manifest = fetch(args.url, project, cfg, items=args.items, extra_args=args.extra)
    print(f"\n{len(manifest.tracks)} tracks in {project.root}")
    for i, t in enumerate(manifest.tracks, 1):
        print(f"  {i:02d}  {t.title}")
    print("Titles can be edited in manifest.json before publishing.")
    return project


def cmd_import(args, cfg) -> Project:
    from otoy.local import import_folder

    project = Project(cfg.work_dir / (args.name or _slug(args.folder.resolve().name)))
    manifest = import_folder(args.folder, project, cfg, image_dir=args.images)
    print(f"\n{len(manifest.tracks)} tracks in {project.root}")
    for i, t in enumerate(manifest.tracks, 1):
        print(f"  {i:02d}  {t.title}" + ("" if t.image else "  (no image)"))
    print(f"Titles can be edited in manifest.json. Next: otoy art {project.root.name}")
    return project


def cmd_art(args, cfg, project: Project | None = None) -> None:
    project = project or Project.resolve(args.project, cfg.work_dir)
    make_art(project, cfg, cover_style=args.cover_style, cover_image=args.cover_image,
             icon_mode=args.icon_mode, icon_frames=args.icon_frames, icon_colors=args.icon_colors,
             icon_ms=args.icon_ms, frames_per_video=args.frames_per_video,
             icon_zoom=args.icon_zoom)


def cmd_publish(args, cfg, project: Project | None = None) -> None:
    from otoy.yoto.publish import publish

    project = project or Project.resolve(args.project, cfg.work_dir)
    publish(project, cfg, title=args.title, dry_run=getattr(args, "dry_run", False))


def cmd_run(args, cfg) -> None:
    project = cmd_fetch(args, cfg)
    cmd_art(args, cfg, project)
    if args.publish:
        cmd_publish(args, cfg, project)
    else:
        print(f"Review {project.preview_path}, then: otoy publish {project.root.name}")


def cmd_login(args, cfg) -> None:
    from otoy.yoto import auth

    if not cfg.yoto_client_id:
        raise SystemExit("Set yoto.client_id in otoy.toml (or OTOY_YOTO_CLIENT_ID) first. See README.")
    auth.login(cfg.yoto_client_id)


def cmd_logout(args, cfg) -> None:
    from otoy.yoto import auth

    auth.logout()
    print("Stored Yoto tokens removed.")


def cmd_doctor(args, cfg) -> int:
    from otoy.yoto import auth

    problems = 0

    def check(ok: bool, label: str, fix: str = "") -> None:
        nonlocal problems
        print(f"  {'ok ' if ok else 'XX '} {label}" + ("" if ok or not fix else f"\n       -> {fix}"))
        problems += not ok

    def version(cmd: list[str]) -> str | None:
        try:
            out = subprocess.run(cmd, capture_output=True, text=True, timeout=30)
            return (out.stdout or out.stderr).strip().splitlines()[0] if out.returncode == 0 else None
        except (OSError, subprocess.TimeoutExpired, IndexError):
            return None

    print("Prerequisites:")
    check(sys.version_info >= (3, 11), f"Python {sys.version.split()[0]}", "install Python 3.11+")
    v = version([cfg.yt_dlp, "--version"])
    check(bool(v), f"yt-dlp: {v or cfg.yt_dlp + ' not found'}", "install yt-dlp and set tools.yt_dlp in otoy.toml")
    v = version([cfg.ffmpeg, "-version"])
    check(bool(v), f"ffmpeg: {v or cfg.ffmpeg + ' not found'}", "install ffmpeg and set tools.ffmpeg")
    if v:
        enc = subprocess.run([cfg.ffmpeg, "-hide_banner", "-encoders"], capture_output=True, text=True).stdout
        check("libmp3lame" in enc, "ffmpeg has the mp3 encoder (libmp3lame)", "use a 'full' ffmpeg build")
    v = version([cfg.ffprobe, "-version"])
    check(bool(v), f"ffprobe: {v or cfg.ffprobe + ' not found'}", "ships with ffmpeg; set tools.ffprobe")
    js = next((n for n in ("deno", "node", "bun") if shutil.which(n)), None)
    check(bool(js), f"JavaScript runtime for yt-dlp's YouTube support: {js or 'none'}",
          "install Deno (recommended by yt-dlp) for YouTube downloads")

    print("Yoto (only needed for `publish`):")
    check(bool(cfg.yoto_client_id), "yoto.client_id configured", "see README > Yoto setup")
    check(auth.token_path().exists(), f"signed in ({auth.token_path()})", "run `otoy login`")
    return 1 if problems else 0
