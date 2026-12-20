# Responsible AI disclosure

_Last updated: 31 October 2026_

This notice covers two separate questions: how AI was used to **build** otoy-play, and whether otoy-play **uses** AI when you run it.

## Was AI used to build this project?

Yes. Most of the code, tests, and documentation were written with **Claude Code**, Anthropic's AI coding assistant (model: Claude Opus 5.5), working under the direction of the project maintainer.

- **A person directed the work.** The maintainer set the goals and requirements, made the design decisions, and checks the tool's results against real playlists and the real Yoto service.
- **The code is tested.** The automated test suite runs on synthetic media, and the download and art steps were checked by eye against real output.
- **AI-assisted commits are labelled.** Commits made with AI assistance carry a `Co-Authored-By: Claude …` trailer, so the git history shows which changes involved AI.
- **AI can make mistakes.** AI-written code can contain subtle bugs or rely on wrong assumptions about third-party services. Parts of the Yoto API behaviour this project relies on are not fully documented (see `CLAUDE.md`). Please report anything that looks wrong.

## Does otoy-play itself use AI?

**No.** When you run otoy-play, it uses no machine-learning models, generative AI, or AI services.

- **Cover images and icons are not AI-generated.** They are cut from frames of your own downloaded videos, or from images you supply with `otoy import`, and chosen by plain, explainable image statistics: sharpness, colourfulness, contrast, and brightness. Icons are made by cropping, shrinking, and reducing colours. Every result traces back to a real frame in `work/<project>/frames/` or a copy of your image in `work/<project>/media/`.
- **Titles are not rewritten by AI.** Title cleanup is a simple rule: text segments repeated across many titles in the playlist are removed.
- **Your media and data are not sent to any AI service.** otoy-play only contacts the site you download from (through yt-dlp) and the Yoto API (when you run `otoy publish`). Nothing is sent anywhere else, and there is no telemetry.
- **Nothing is used to train AI.** otoy-play does not collect, keep, or use any content or data, including anything from the Yoto API, to train AI models. Yoto's developer guidelines prohibit doing so.

## Keep a human in the loop

The automatic choices otoy-play makes (which frames become art, how titles are shortened) can be wrong or unsuitable. Children may see and hear the result, so:

1. Review `preview.html` before every publish. `otoy run` stops before uploading so you can do this.
2. Check the titles in `manifest.json` and fix any that read badly.
3. Swap in a different cover with `--cover-image` if the chosen frames aren't right.

You are responsible for what you publish to a Yoto card. See "Responsible use" in the [README](README.md).

## Changes to this notice

If otoy-play ever adds a feature that uses AI or machine learning, or sends data to a new service, this notice will be updated in the same change.
