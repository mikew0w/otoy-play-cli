# otoy-play

Turn a video playlist into a ready-to-link **Yoto Make Your Own (MYO)** playlist, without the manual work:

1. **Fetch**: [yt-dlp](https://github.com/yt-dlp/yt-dlp) downloads each video (small, low-res) and an mp3 is extracted.
2. **Art**: the video is scanned for good-looking frames to build a **card cover**, and every track gets its own **16×16 pixel-art icon** (an animated GIF by default).
3. **Publish**: audio, icons, and cover are uploaded with the [Yoto Developer API](https://yoto.dev/), which creates the playlist in your library, ready to link to a MYO card.

You can stop after step 2, review everything in a local preview page, tweak it, and publish when you're happy.

> **Not affiliated with Yoto.** otoy-play is an independent, third-party tool that uses the public Yoto API. It isn't made, endorsed, or supported by Yoto.
>
> **AI disclosure.** This project was built with the help of an AI coding assistant. The tool itself uses no AI: covers and icons are cut from your own video frames by simple image statistics. Details: [RESPONSIBLE_AI.md](RESPONSIBLE_AI.md).

---

## Responsible use: please read

This tool only automates steps you could do by hand. **You** decide what goes in, and that comes with responsibilities:

- **Only use media you have the right to download and copy.** Examples: your own uploads, content you've been given permission to use, or public-domain and suitably Creative Commons-licensed works.
- **Check the terms of the site you download from.** Many video sites' terms prohibit downloading. Whether you may use yt-dlp with a given site is for you to work out.
- **Yoto's [developer guidelines](https://yoto.dev/get-started/api-guidelines.md) prohibit uploading copyrighted content without permission**, and content must be appropriate for children.
- Nothing downloaded or generated is part of this repository. It all stays on your machine in `work/`. Please keep it that way if you fork or contribute (see [Contributing](#contributing)).

---

## Prerequisites

| What | Why | Check |
|---|---|---|
| **Python 3.11+** | runs otoy-play | `python --version` |
| **ffmpeg** (with ffprobe and the `libmp3lame` encoder, as in any "full" build) | merges downloads, makes mp3s, grabs video frames | `ffmpeg -version` |
| **yt-dlp** (recent; it updates often) | downloads the videos | `yt-dlp --version` |
| **Deno** (or Node.js) | yt-dlp needs a JavaScript runtime for YouTube | `deno --version` |
| **Git** | to clone this repo | `git --version` |
| **A Yoto account** + a free app at [dashboard.yoto.dev](https://dashboard.yoto.dev/) | only for the publish step | see [Yoto setup](#yoto-setup) |

### Installing them

**Windows** (PowerShell, using winget):

```powershell
winget install Python.Python.3.13 Gyan.FFmpeg yt-dlp.yt-dlp DenoLand.Deno Git.Git
```

Open a new terminal afterwards so the updated `PATH` is picked up.

**macOS** (Homebrew):

```sh
brew install python ffmpeg yt-dlp deno git
```

**Debian / Ubuntu:**

```sh
sudo apt install python3 python3-venv ffmpeg git
python3 -m pip install --user pipx && pipx install yt-dlp   # distro yt-dlp packages lag behind
curl -fsSL https://deno.land/install.sh | sh
```

Keep yt-dlp current (`yt-dlp -U`, `pipx upgrade yt-dlp`, or `winget upgrade yt-dlp.yt-dlp`). Site changes break old versions often.

## Install

```sh
git clone https://github.com/mikew0w/otoy-play.git
cd otoy-play
python -m venv .venv
# Windows:      .venv\Scripts\activate
# macOS/Linux:  source .venv/bin/activate
pip install -e .
otoy doctor
```

`otoy doctor` checks every prerequisite and tells you what's missing.

## Configure

If yt-dlp or ffmpeg aren't on your `PATH`, or you want to change defaults, copy the example config:

```sh
cp otoy.example.toml otoy.toml     # Windows: copy otoy.example.toml otoy.toml
```

`otoy.toml` is git-ignored, so it's yours alone. Each setting can also come from an environment variable (`OTOY_YT_DLP`, `OTOY_FFMPEG`, `OTOY_FFPROBE`, `OTOY_WORK_DIR`, `OTOY_YOTO_CLIENT_ID`).

## Yoto setup

Only needed for `otoy publish`.

1. Sign in at [dashboard.yoto.dev](https://dashboard.yoto.dev/) and create an app as a **Public client**.
2. Add `http://127.0.0.1:8787/callback` as an allowed redirect / callback URL. It must match exactly: `127.0.0.1`, not `localhost`.
3. Select these scopes:

   | Scope | Why |
   |---|---|
   | `user:content:manage` | create and update your MYO playlists. Selecting it also adds `user:content:view` and `user:icons:manage` (icon uploads). |
   | `offline_access` | stay signed in between runs instead of logging in every time |

   Nothing else is needed. Leave the `family:*` scopes off; they cover your players and library, which otoy-play never touches.
4. Put the app's **Client ID** in `otoy.toml` under `[yoto] client_id = "..."`. Public client IDs aren't secret, but `otoy.toml` is git-ignored anyway.
5. Run `otoy login`. Your browser opens to sign in to Yoto, and you only need to do this once.

Tokens are saved in your user profile, not in the project folder: `%APPDATA%\otoy-play\` on Windows, `~/Library/Application Support/otoy-play/` on macOS, `~/.config/otoy-play/` on Linux. `otoy logout` deletes them.

## Usage

The quick way runs fetch and art, then stops so you can review:

```sh
otoy run "<playlist or video URL>"
```

Open the printed `preview.html` to see the cover, the cover candidates, and every track icon. Then publish:

```sh
otoy publish <project-name>
```

The same steps one at a time:

```sh
otoy fetch "<url>" --items 1-10      # only some playlist entries
otoy art <project> --cover-style single --icon-mode still
otoy publish <project> --dry-run     # write the playlist JSON locally, upload nothing
otoy publish <project> --title "Bedtime Stories"
```

Useful details:

- **Titles**: boilerplate repeated across a playlist's titles ("… | Full Episode | Channel Name") is stripped automatically. To rename anything, edit `title` in `work/<project>/manifest.json`; your edits survive re-fetching.
- **Cover styles**: `collage` (default; the best frames from three different tracks, stacked), `single` (the best frame on a blurred backdrop), `crop` (one frame cropped to portrait). Or use any image: `--cover-image path/to/picture.jpg`. The six best frames are saved in `art/cover-candidates/` for exactly this.
- **Icons**: `slideshow` (default) is a slow 4-frame animated GIF. `still` is a single PNG. `--icon-colors` changes the palette size.
- **Passing options to yt-dlp**: anything after `--` goes straight to yt-dlp, e.g. `otoy fetch "<url>" -- --limit-rate 2M`.
- **Re-running is cheap.** Downloads, frames, and uploads are all cached. Publishing again updates the same Yoto playlist and only uploads files that changed.

## How the art is chosen

- About 24 evenly spaced keyframes are pulled from each video (skipping the first and last 6%, where intros and end cards live), and black letterbox bars are trimmed.
- Each frame is scored on sharpness, colourfulness, and contrast, ranked against the whole playlist. Dark, washed-out, and flat frames (fades, title cards) are penalised, and near-duplicates are dropped.
- Crops follow the busiest, most colourful part of the frame.
- Icons are drawn at 64×64, reduced to one small shared palette (so animation frames don't flicker), then shrunk to 16×16 by majority colour. That keeps them crisp on the player's pixel display.

## Where things live

```
otoy-play/
  src/otoy/            the tool             ← committed
  tests/               synthetic-media tests← committed
  otoy.example.toml    config template      ← committed
  otoy.toml            your settings        ← git-ignored
  work/<project>/      downloads, frames, art, preview, upload cache ← git-ignored
```

## Troubleshooting

- **yt-dlp errors such as "Sign in to confirm…" or missing formats**: update yt-dlp first. For YouTube, make sure Deno is installed (`otoy doctor`).
- **`otoy login` can't open its callback**: something else is using port 8787, or the redirect URL in the dashboard doesn't exactly match `http://127.0.0.1:8787/callback`.
- **An icon is a still PNG even in slideshow mode**: the video's frames were too similar to animate. That's intended.

## Contributing

Run the tests with `pip install -e ".[dev]"` and `python -m pytest`. They generate their own test videos with ffmpeg, so no downloads are needed. Please don't commit media, generated art, real playlist URLs or video IDs, or credentials. The `.gitignore` covers the usual paths, but check `git status` before you commit.

## License

[MIT](LICENSE). This licence covers otoy-play's code only. It grants nothing for the media you download or upload with it, and it doesn't change the licences of yt-dlp or ffmpeg, which you install separately.
