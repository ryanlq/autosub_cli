"""Invoke the `asr` CLI (subprocess) to transcribe audio into a subtitle file.

autosub stays decoupled from asr — it only needs the `asr` binary on PATH.
"""

from __future__ import annotations

import shutil
import subprocess


def find_asr(asr_bin: str) -> str:
    p = shutil.which(asr_bin)
    if not p:
        raise RuntimeError(
            f"`{asr_bin}` not found on PATH. Install it:  uv tool install asr"
        )
    return p


def run(audio: str, output: str, *, fmt: str = "srt", language: str = "",
        model: str | None = None, resume: str = "auto", asr_bin: str = "asr") -> str:
    bin_path = find_asr(asr_bin)
    cmd = [bin_path, "transcribe", audio, "-f", fmt, "-o", output]
    if language:
        cmd += ["--language", language]
    if model:
        cmd += ["-m", model]
    if resume:
        cmd += ["--resume", resume]
    proc = subprocess.run(cmd)
    if proc.returncode != 0:
        raise RuntimeError(f"asr failed (exit {proc.returncode})")
    return output
