"""autosub CLI — URL → subtitles: grab existing captions, else ASR the audio."""

from __future__ import annotations

import os
import re
import shutil
import sys
import tempfile
from pathlib import Path

import typer

from . import asr_run, subs, yt

app = typer.Typer(
    name="autosub",
    help="URL → subtitles: grab existing captions, else download audio/video and ASR it.",
    no_args_is_help=True,
    add_completion=False,
)


def _err(msg: str):
    print(f"error: {msg}", file=sys.stderr)
    raise typer.Exit(1)


def _sanitize(s: str) -> str:
    s = re.sub(r"[^\w._-]+", "_", s).strip("_")
    return (s or "output")[:80]


@app.command()
def fetch(
    url: str = typer.Argument(..., help="video URL (YouTube, Bilibili, …)"),
    sub_lang: str = typer.Option("zh,en", "--sub-lang", help="caption languages to prefer (comma-sep)"),
    prefer: str = typer.Option("any", "--prefer", help="manual|auto|any — caption source priority"),
    no_subs: bool = typer.Option(False, "--no-subs", help="skip caption search, always ASR"),
    fmt: str = typer.Option("srt", "--format", "-f", help="text|srt|json"),
    output: str = typer.Option(None, "--output", "-o", help="output base name (no extension)"),
    model: str = typer.Option(None, "--model", "-m", help="asr model id"),
    language: str = typer.Option("", "--language", "-l", help="force ASR language (e.g. zh, en)"),
    resume: str = typer.Option("auto", "--resume", help="asr resume: auto|on|off"),
    asr_bin: str = typer.Option("asr", "--asr-bin", help="path/name of the asr binary"),
    keep_audio: bool = typer.Option(False, "--keep-audio", help="keep downloaded audio as <base>.wav"),
    quiet: bool = typer.Option(False, "-q", "--quiet", help="only print the output path"),
):
    """Produce subtitles for a URL — existing captions first, ASR as fallback."""
    if fmt not in ("text", "srt", "json"):
        _err(f"invalid --format '{fmt}' (use text|srt|json)")
    ext = {"text": "txt", "srt": "srt", "json": "json"}[fmt]
    if prefer not in ("manual", "auto", "any"):
        _err(f"invalid --prefer '{prefer}' (use manual|auto|any)")

    def log(msg: str):
        if not quiet:
            print(msg, file=sys.stderr)

    log(f"[info] probing {url} ...")
    try:
        info = yt.get_info(url)
    except Exception as e:
        _err(f"yt-dlp failed: {e}")

    title = info.get("title") or "video"
    duration = info.get("duration") or 0
    log(f"[info] '{title}'  {duration / 60:.1f} min")

    base = output or _sanitize(title)
    workdir = tempfile.mkdtemp(prefix="autosub_")
    try:
        # 1. existing captions
        if not no_subs:
            langs = [l.strip() for l in sub_lang.split(",") if l.strip()]
            log(f"[subs] searching {','.join(langs) or '(any)'} ({prefer}) ...")
            res = None
            try:
                res = yt.fetch_subtitle(url, info, langs, prefer, base, workdir)
            except Exception as e:
                log(f"[subs] caption fetch error: {e}")
            if res:
                srt_path, kind = res
                cues = subs.parse_srt(srt_path)
                if kind == "auto":
                    n_before = len(cues)
                    cues = subs.clean(cues)
                    log(f"[subs] auto-caption: deduped {n_before} → {len(cues)} cues")
                final = f"{base}.{ext}"
                content = {"srt": subs.to_srt, "text": subs.to_text,
                           "json": subs.to_json}[fmt](cues)
                Path(final).write_text(content, encoding="utf-8")
                log(f"[done] captions ({kind}) → {final}")
                print(final)
                return
            log("[subs] none usable → falling back to ASR")

        # 2. download audio (auto-falls back to video → demux)
        log("[audio] downloading ...")
        audio = yt.download_audio(url, os.path.join(workdir, "audio"))
        if not audio or not Path(audio).exists():
            _err("audio download failed")
        log(f"[audio] {Path(audio).name}")

        # 3. ASR
        final = f"{base}.{ext}"
        log("[asr] transcribing ...")
        try:
            asr_run.run(audio, final, fmt=fmt, language=language,
                        model=model, resume=resume, asr_bin=asr_bin)
        except Exception as e:
            _err(str(e))
        log(f"[done] → {final}")
        print(final)

        if keep_audio:
            dest = f"{base}.wav"
            shutil.copy(audio, dest)
            log(f"[audio] kept → {dest}")
    finally:
        shutil.rmtree(workdir, ignore_errors=True)


def main():
    app()


if __name__ == "__main__":
    main()
