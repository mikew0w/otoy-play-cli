"""A local, offline HTML page for eyeballing generated art before uploading anything."""

from __future__ import annotations

import html
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from otoy.project import Manifest, Project

_PAGE = """<!doctype html>
<html lang="en"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>{title}</title>
<style>
  :root {{ color-scheme: light dark; --bg:#f6f5f2; --fg:#1d1d1f; --muted:#6b6b70; --card:#fff; --line:#e3e1dc; }}
  @media (prefers-color-scheme: dark) {{ :root {{ --bg:#141416; --fg:#ececee; --muted:#9a9aa2; --card:#1f1f23; --line:#2e2e34; }} }}
  body {{ margin:0; background:var(--bg); color:var(--fg); font:15px/1.45 system-ui, sans-serif; }}
  main {{ max-width:960px; margin:0 auto; padding:24px 16px 48px; }}
  h1 {{ font-size:22px; margin:0 0 4px; }}
  .muted {{ color:var(--muted); font-size:13px; }}
  .top {{ display:flex; gap:24px; flex-wrap:wrap; margin:20px 0 28px; }}
  .cover {{ width:220px; aspect-ratio:638/1011; object-fit:cover; border-radius:14px; box-shadow:0 6px 24px #0003; }}
  .cands {{ display:flex; flex-wrap:wrap; gap:8px; align-content:flex-start; flex:1; min-width:240px; }}
  .cands img {{ width:150px; border-radius:6px; }}
  ol {{ list-style:none; padding:0; margin:0; display:grid; grid-template-columns:repeat(auto-fill,minmax(260px,1fr)); gap:10px; }}
  li {{ display:flex; gap:12px; align-items:center; background:var(--card); border:1px solid var(--line); border-radius:10px; padding:10px; }}
  .icon {{ width:64px; height:64px; image-rendering:pixelated; background:#000; border-radius:6px; flex:none; }}
  .n {{ font-variant-numeric:tabular-nums; color:var(--muted); }}
</style></head>
<body><main>
<h1>{title}</h1>
<div class="muted">{count} tracks &middot; {duration} &middot; generated art preview (local file, not uploaded)</div>
<div class="top">
  {cover}
  <div><div class="muted">Cover candidates (pass one to <code>otoy art --cover-image</code>)</div>
  <div class="cands">{candidates}</div></div>
</div>
<ol>{tracks}</ol>
</main></body></html>
"""


def write_preview(project: Project, manifest: Manifest) -> None:
    esc = html.escape
    cover = f'<img class="cover" src="{esc(manifest.cover)}" alt="cover">' if manifest.cover else ""
    cand_dir = project.art_dir / "cover-candidates"
    candidates = "".join(
        f'<img src="{esc(project.rel(p))}" title="{esc(project.rel(p))}" alt="">'
        for p in sorted(cand_dir.glob("*.jpg"))
    ) if cand_dir.exists() else ""
    tracks = "".join(
        f'<li>{_icon(t.icon)}<div><div><span class="n">{i:02d}</span> {esc(t.title)}</div>'
        f'<div class="muted">{_mmss(t.duration)}</div></div></li>'
        for i, t in enumerate(manifest.tracks, 1)
    )
    page = _PAGE.format(
        title=esc(manifest.title), count=len(manifest.tracks),
        duration=_mmss(sum(t.duration for t in manifest.tracks)),
        cover=cover, candidates=candidates, tracks=tracks,
    )
    project.preview_path.write_text(page, "utf-8")


def _icon(rel: str | None) -> str:
    return f'<img class="icon" src="{html.escape(rel)}" alt="">' if rel else '<div class="icon"></div>'


def _mmss(seconds: float) -> str:
    s = round(seconds)
    h, m = divmod(s // 60, 60)
    return f"{h}:{m:02d}:{s % 60:02d}" if h else f"{m}:{s % 60:02d}"
