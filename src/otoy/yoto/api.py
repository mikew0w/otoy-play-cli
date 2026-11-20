"""The handful of Yoto API calls this tool needs. See https://yoto.dev/api/."""

from __future__ import annotations

import time
from collections.abc import Callable
from pathlib import Path

from otoy.yoto.http import ApiError, request_json

API = "https://api.yotoplay.com"
TRANSCODE_POLL_S = 2
TRANSCODE_TIMEOUT_S = 15 * 60

_IMAGE_TYPES = {".gif": "image/gif", ".png": "image/png", ".jpg": "image/jpeg", ".jpeg": "image/jpeg"}


class YotoClient:
    def __init__(self, token: Callable[[], str]):
        # A callable, not a string: long uploads can outlive an access token.
        self._token = token

    def _call(self, method: str, path: str, **kwargs) -> dict:
        headers = {"Authorization": f"Bearer {self._token()}", **kwargs.pop("headers", {})}
        return request_json(method, API + path, headers=headers, **kwargs)

    def upload_audio(self, path: Path, sha256: str) -> dict:
        """Upload an audio file and wait for Yoto to transcode it. Returns the `transcode` object."""
        # https://yoto.dev/myo/uploading-to-cards.md
        upload = self._call("GET", "/media/transcode/audio/uploadUrl",
                            params={"sha256": sha256, "filename": path.name})["upload"]
        if upload.get("uploadUrl"):  # absent when Yoto already has this exact file
            request_json("PUT", upload["uploadUrl"], body=path.read_bytes(),
                         headers={"Content-Type": "audio/mpeg"}, timeout=600)
        deadline = time.monotonic() + TRANSCODE_TIMEOUT_S
        while time.monotonic() < deadline:
            try:
                data = self._call("GET", f"/media/upload/{upload['uploadId']}/transcoded",
                                  params={"loudnorm": "false"})
                if data.get("transcode", {}).get("transcodedSha256"):
                    return data["transcode"]
            except ApiError:
                pass  # not ready yet
            time.sleep(TRANSCODE_POLL_S)
        raise ApiError(f"Transcoding {path.name} timed out")

    def upload_icon(self, path: Path) -> str:
        """Upload a 16x16 GIF/PNG as-is (no autoconvert, which would flatten animation). Returns mediaId."""
        # https://yoto.dev/icons/uploading-animated-gifs.md
        data = self._call("POST", "/media/displayIcons/user/me/upload",
                          params={"autoConvert": "false", "filename": path.stem},
                          headers={"Content-Type": _IMAGE_TYPES[path.suffix.lower()]},
                          body=path.read_bytes())
        return data["displayIcon"]["mediaId"]

    def upload_cover(self, path: Path) -> str:
        """Upload a cover image, letting Yoto resize it. Returns the mediaUrl."""
        # https://yoto.dev/myo/uploading-cover-images.md
        data = self._call("POST", "/media/coverImage/user/me/upload",
                          params={"autoconvert": "true", "coverType": "default"},
                          headers={"Content-Type": _IMAGE_TYPES[path.suffix.lower()]},
                          body=path.read_bytes())
        return data["coverImage"]["mediaUrl"]

    def save_content(self, content: dict) -> dict:
        """Create a playlist, or update one in place when content carries a cardId."""
        return self._call("POST", "/content", json_body=content)
