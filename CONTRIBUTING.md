# Contributing to otoy-play

Thanks for helping out. Bug reports, fixes, and small, focused features are all welcome.

## Ground rules

otoy-play sits next to downloaded media and personal Yoto accounts, so this repository holds **code and docs only**. Please don't commit:

- media of any kind: audio, video, frames, covers, icons, or yt-dlp `.info.json` files. Everything the tool produces belongs under `work/`, which is git-ignored.
- real playlist URLs, video IDs, or channel names, in code, tests, docs, issues, or commit messages. Use `https://example.invalid/...` instead.
- credentials or personal settings: `otoy.toml`, OAuth tokens, `.env` files, or browser cookie exports.

Run `git status` before every commit. Anything outside `src/`, `tests/`, `.github/`, and the top-level docs and config templates needs a second look.

The same applies to issues: when you report a bug, describe the playlist instead of linking it ("a 12-video playlist, one video is members-only"), and remove tokens and personal paths from logs before you paste them.

## Development setup

You need Python 3.11+ and ffmpeg (see [Prerequisites](README.md#prerequisites)). yt-dlp and a Yoto account are only needed to try the tool end to end. The tests don't use them.

```sh
git clone https://github.com/mikew0w/otoy-play-cli.git
cd otoy-play-cli
python -m venv .venv
# Windows:      .venv\Scripts\activate
# macOS/Linux:  source .venv/bin/activate
pip install -e ".[dev]"
python -m pytest
```

The tests build their own short videos with ffmpeg's `lavfi` test sources (`tests/conftest.py`), so they need no network access. Tests that need ffmpeg are skipped when it isn't on `PATH`. CI installs it, so make sure they pass there.

## Making a change

1. For anything bigger than a bug fix, open an issue first so we can agree on the approach.
2. Keep each pull request to one change, and add or update tests for it.
3. **Art changes:** also check the result by eye. Run `otoy art <project>` on a project of your own and look at `art/cover.jpg` and the icons, upscaled with nearest-neighbour. Describe what you saw in the PR, but don't attach screenshots of other people's content.
4. **Yoto API changes:** each call in `src/otoy/yoto/api.py` links to the page of the [Yoto developer docs](https://yoto.dev/) it follows. Read that page before you change the call, and update the link if the docs move.
5. **New settings:** add them to both `src/otoy/config.py` and `otoy.example.toml`, and mention the environment variable in the README.
6. **New network calls, telemetry, or ML/AI features:** these change the promises in [RESPONSIBLE_AI.md](RESPONSIBLE_AI.md). Update that notice in the same pull request, or the change won't be merged.

## Code style

- Match the surrounding code: type hints, `from __future__ import annotations`, and small modules with one pipeline stage each.
- Prefer the standard library. Adding a runtime dependency needs a good reason, so explain it in the PR.
- Docstrings and comments should explain *why*. The code already shows what it does.

## AI-assisted contributions

AI-assisted contributions are fine. This project was built that way (see [RESPONSIBLE_AI.md](RESPONSIBLE_AI.md)). You are responsible for every line you submit: read it, test it, and keep a `Co-Authored-By:` trailer on commits where an AI assistant wrote much of the change.

## Licence

By contributing, you agree that your contributions are licensed under the project's [MIT licence](LICENSE).
