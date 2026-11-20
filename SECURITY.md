# Security policy

## Reporting a vulnerability

Please **don't open a public issue** for security problems. Report them privately through GitHub instead: on the repository's **Security** tab, choose **Report a vulnerability**.

Useful things to include: what an attacker could do, the steps to reproduce it, and the otoy-play version or commit. Please leave out real tokens, client IDs, and personal file paths.

This is a volunteer-maintained project, so there is no guaranteed response time. You'll get an acknowledgement as soon as possible, and fixed issues are credited in the release notes unless you'd rather stay anonymous.

## Scope

Things worth reporting include:

- OAuth token handling: where tokens are stored (`otoy login`), refresh-token rotation, and the local `127.0.0.1:8787` callback server.
- Anything that could make otoy-play send data to a service other than the source site and the Yoto API.
- Path handling that could make otoy-play write outside the `work/` directory, for example through crafted video titles or IDs.

Out of scope: vulnerabilities in yt-dlp, ffmpeg, or the Yoto service itself. Please report those to their own maintainers.
