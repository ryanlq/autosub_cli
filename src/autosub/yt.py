"""yt-dlp wrapper: metadata, caption discovery/fetch, and audio download.

Uses the ``yt_dlp`` Python API (not subprocess) for robust metadata access.
Audio path uses ``format: bestaudio/best`` + FFmpegExtractAudio, which already
handles the "no separate audio stream → grab video, demux audio" fallback.
"""

from __future__ import annotations

import glob
from pathlib import Path


def _base_opts(**extra):
    opts = {
        "quiet": True,
        "no_warnings": True,
        "noprogress": True,
        "noplaylist": True,
        "restrictfilenames": True,
    }
    opts.update(extra)
    return opts


def get_info(url: str) -> dict:
    """Fetch metadata for the first playable entry of `url`."""
    from yt_dlp import YoutubeDL

    with YoutubeDL(_base_opts()) as ydl:
        info = ydl.extract_info(url, download=False)
    if isinstance(info, dict) and info.get("entries"):
        entries = [e for e in info["entries"] if e]
        if not entries:
            raise RuntimeError("playlist has no playable entries")
        info = entries[0]
    return info or {}


def caption_langs(info: dict) -> tuple[dict, dict]:
    """Return (manual_subs_by_lang, auto_subs_by_lang). Values are format lists."""
    manual = info.get("subtitles") or {}
    auto = info.get("automatic_captions") or {}
    return manual, auto


def fetch_subtitle(url: str, info: dict, langs: list[str], prefer: str,
                   outbase: str, workdir: str) -> str | None:
    """Download the best-matching caption and convert to SRT. Return path or None.

    `prefer` ∈ {manual, auto, any}: which caption sources to consider, in order.
    """
    manual, auto = caption_langs(info)
    sources = []
    if prefer in ("manual", "any"):
        sources.append(("manual", manual))
    if prefer in ("auto", "any"):
        sources.append(("auto", auto))

    chosen = None
    for lang in langs:  # exact lang preference first
        for kind, store in sources:
            if lang in store:
                chosen = (kind, lang)
                break
        if chosen:
            break
    if not chosen:  # then any available language
        for kind, store in sources:
            if store:
                chosen = (kind, next(iter(store)))
                break
    if not chosen:
        return None

    kind, lang = chosen
    opts = _base_opts(
        skip_download=True,
        outtmpl=f"{workdir}/{outbase}",
        subtitleslangs=[lang],
        subtitlesformat="vtt/best",
        postprocessors=[{"key": "FFmpegSubtitlesConvertor", "format": "srt"}],
    )
    opts["writesubtitles" if kind == "manual" else "writeautomaticsub"] = True

    from yt_dlp import YoutubeDL

    with YoutubeDL(opts) as ydl:
        ydl.download([url])

    srts = sorted(glob.glob(f"{workdir}/{outbase}*.srt"))
    path = srts[0] if srts else _vtt_fallback(workdir, outbase, lang)
    return (path, kind) if path else None


def _vtt_fallback(workdir: str, outbase: str, lang: str) -> str | None:
    """If yt-dlp didn't produce .srt, convert a downloaded .vtt by hand."""
    vtts = sorted(glob.glob(f"{workdir}/{outbase}*.vtt"))
    if not vtts:
        return None
    srt = vtts[0].rsplit(".", 1)[0] + ".srt"
    _vtt_to_srt(vtts[0], srt)
    return srt


def _vtt_to_srt(vtt: str, srt: str) -> None:
    import re

    def fix(ts: str) -> str:
        ts = ts.strip().replace(".", ",")
        parts = ts.split(":")
        if len(parts) == 2:
            return f"00:{parts[0]}:{parts[1]}"
        return ts

    out, idx, text = [], 1, []
    ts = None
    with open(vtt, encoding="utf-8") as f:
        for line in f.read().splitlines():
            if not line.strip():
                if ts and text:
                    out.append(str(idx)); out.append(ts); out += text; out.append("")
                    idx += 1
                ts, text = None, []
                continue
            if line.startswith("WEBVTT") or line.startswith("NOTE") or "-->" not in line and not ts and not text and not re.search(r"\d", line):
                continue
            m = re.match(r"(\d{2}:\d{2}:\d{2}[.,]\d{3})\s*-->\s*(\d{2}:\d{2}:\d{2}[.,]\d{3})", line)
            if m:
                ts = f"{fix(m.group(1))} --> {fix(m.group(2))}"
                text = []
            elif ts is not None:
                if line.strip().isdigit() and not text:
                    continue
                clean = re.sub(r"<[^>]+>", "", line)
                if clean.strip():
                    text.append(clean)
    if ts and text:
        out.append(str(idx)); out.append(ts); out += text; out.append("")
    Path(srt).write_text("\n".join(out) + "\n", encoding="utf-8")


def download_audio(url: str, out_noext: str) -> str | None:
    """Download best audio (or video → demux) and extract to `<out_noext>.wav`."""
    from yt_dlp import YoutubeDL

    opts = _base_opts(
        format="bestaudio/best",
        outtmpl=f"{out_noext}.%(ext)s",
        postprocessors=[{
            "key": "FFmpegExtractAudio",
            "preferredcodec": "wav",
            "preferredquality": "0",
        }],
    )
    with YoutubeDL(opts) as ydl:
        ydl.download([url])
    wav = Path(f"{out_noext}.wav")
    if wav.exists():
        return str(wav)
    cand = sorted(glob.glob(f"{out_noext}*"))
    return cand[0] if cand else None
