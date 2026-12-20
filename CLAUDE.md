# otoy-play

CLI that turns a video playlist into a Yoto MYO playlist: yt-dlp download -> mp3 + low-res video -> cover image and 16x16 track icons mined from the video -> upload via the Yoto API. Pipeline stages live one per module in `src/otoy/` (`fetch`, or `local` for `otoy import` of a folder of audio + images; `art`; `yoto/publish`), joined by a project folder's `manifest.json`; see the `project.py` docstring for the folder layout.

## Repo hygiene (the guardrail that matters most)

This repo is public-facing and wraps tools whose use depends on each source site's terms, so the committed tree holds **code and docs only**:

- Media, frames, generated art, yt-dlp metadata, and upload state live under `work/` (git-ignored). Keep every new output there.
- Secrets live outside the repo: OAuth tokens in `config.user_state_dir()`, personal settings in `otoy.toml` (git-ignored; `otoy.example.toml` is the committed template). New settings go in both the example file and `config.py`.
- Tests generate their own media with ffmpeg `lavfi` sources (`tests/conftest.py`). Example URLs use `example.invalid`. Real channel names, video IDs, and playlist URLs stay out of code, tests, docs, and commit messages.
- `RESPONSIBLE_AI.md` promises that the tool uses no ML or AI services and contacts only the source site and the Yoto API. Any change that adds a model, a network call to a new service, or telemetry must update that notice in the same change.
- Before any commit, check `git status` for anything outside `src/`, `tests/`, `.github/`, and top-level docs and config templates.

## Yoto API

Primary sources are the Markdown docs at `https://yoto.dev/<path>.md` (index: `https://yoto.dev/llms.txt`). Each API call in `yoto/api.py` cites its doc page; when changing a call, fetch that page first rather than relying on memory. Facts the docs bury:
- Animated icons must be exactly 16x16 and uploaded with `autoConvert=false`, or the animation is flattened.
- Refresh tokens are single-use; always persist the rotated one (`auth._save`).
- Still PNG icons must be RGBA; the API rejects palette PNGs with 400 "PNG Image must be in 24-bit RGBA colour format" (`art.save_icon` converts).

Verified live (Dec 2026): creating a playlist end to end, including the `sha256`/`filename` params on `uploadUrl`. Still untested: updating a playlist by sending `cardId` to `POST /content`. Treat re-publish failures there as suspects first.

## Art pipeline choices

- Frame scores are percentile ranks across the whole playlist (`frames.score`), so weights are relative; tune by eyeballing `preview.html`, not by absolute thresholds.
- Icons are quantized at 64x64 to one palette shared by all frames, then reduced by majority vote per 4x4 block. Averaging resamplers (BOX/LANCZOS straight to 16px) made muddy icons; keep the majority step.
- Verify art changes visually: run `otoy art <project>` on a real project and view `art/cover.jpg` plus the icons upscaled with nearest-neighbour.

## Dev

`.venv` at repo root; `pip install -e ".[dev]"`; `python -m pytest`. `otoy doctor` checks external tools.
