"""Strip channel/series boilerplate that repeats across a playlist's video titles.

"Show | Episode Name | Show Classic | Full Episode" -> "Episode Name"
when the other segments show up in many titles of the same playlist.
"""

from __future__ import annotations

import math
import re
from collections import Counter

_SEPARATORS = re.compile(r"\s+[|•·–—~]\s+|\s+-\s+|\s*\|\s*")
# Share of titles a segment must appear in before it counts as boilerplate.
_BOILERPLATE_SHARE = 0.3


def _segments(title: str) -> list[str]:
    return [s.strip() for s in _SEPARATORS.split(title) if s.strip()]


def clean_titles(titles: list[str]) -> list[str]:
    if len(titles) < 3:
        return list(titles)
    split = [_segments(t) for t in titles]
    counts = Counter(seg.casefold() for segs in split for seg in set(segs))
    threshold = max(2, math.ceil(len(titles) * _BOILERPLATE_SHARE))
    cleaned = []
    for title, segs in zip(titles, split):
        keep = [s for s in segs if counts[s.casefold()] < threshold]
        cleaned.append(" - ".join(keep) if keep else title.strip())
    return cleaned
