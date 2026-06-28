"""Subtitle cue parsing, format conversion, and YouTube auto-caption dedup.

YouTube auto-captions use a rolling window: each phrase appears 2-3 times across
neighbouring cues (a "progress" cue plus a "carry-over" cue). ``clean`` strips the
leading text of each cue that already appeared at the end of the previous kept
cue, collapsing the repetition into clean, contiguous cues.
"""

from __future__ import annotations

import json
import re

_TS = re.compile(
    r"(\d{1,2}:\d{2}:\d{2}[.,]\d{1,3})\s*-->\s*(\d{1,2}:\d{2}:\d{2}[.,]\d{1,3})"
)


def parse_srt(path: str) -> list[list]:
    """Parse SRT/VTT into [(start_ms, end_ms, text), ...]."""
    try:
        txt = open(path, encoding="utf-8-sig").read()
    except OSError:
        return []
    cues: list[list] = []
    for block in re.split(r"\n\s*\n", txt):
        m = _TS.search(block)
        if not m:
            continue
        s, e = _ts_to_ms(m.group(1)), _ts_to_ms(m.group(2))
        after = block.split(m.group(0), 1)[-1]
        text = " ".join(
            ln for ln in after.splitlines()
            if ln.strip() and not ln.strip().isdigit()
        )
        text = re.sub(r"<[^>]+>", "", text)        # strip <c> / styling tags
        text = " ".join(text.split()).strip()       # collapse whitespace
        if text:
            cues.append([s, e, text])
    return cues


def to_srt(cues) -> str:
    out = []
    for i, (s, e, t) in enumerate(cues, 1):
        out += [str(i), f"{_ms(s)} --> {_ms(e)}", t, ""]
    return "\n".join(out) + ("\n" if cues else "")


def to_text(cues) -> str:
    return "\n".join(t for _, _, t in cues).strip() + "\n"


def to_json(cues) -> str:
    return json.dumps(
        [{"text": t, "start": s, "end": e} for s, e, t in cues],
        ensure_ascii=False, indent=2,
    ) + "\n"


def clean(cues) -> list[tuple]:
    """Dedup auto-caption rolling repetition. Input: [[s,e,text],...]."""
    out: list[list] = []
    for s, e, t in cues:
        t = t.strip()
        if not t:
            continue
        if out:
            prev = out[-1][2]
            k = _overlap(prev, t)
            if t == prev:                       # exact duplicate cue
                out[-1][1] = max(out[-1][1], e)
                continue
            if k and k >= 5 and k >= 0.3 * len(t):  # meaningful rolling overlap
                tail = t[k:].strip()
                if not tail:                    # fully redundant carry-over
                    out[-1][1] = max(out[-1][1], e)
                    continue
                t = tail
        out.append([s, e, t])
    return [(s, e, t) for s, e, t in out]


def _overlap(prev: str, cur: str) -> int:
    """Largest k where prev[-k:] == cur[:k] (bounded)."""
    n = min(len(prev), len(cur), 200)
    best = 0
    for k in range(1, n + 1):
        if prev[-k:] == cur[:k]:
            best = k
    return best


def _ts_to_ms(ts: str) -> int:
    ts = ts.replace(",", ".")
    h, m, s = ts.split(":")
    return int(float(h) * 3_600_000 + float(m) * 60_000 + float(s) * 1000)


def _ms(ms: int) -> str:
    ms = int(ms)
    return (f"{ms // 3_600_000:02d}:{(ms % 3_600_000) // 60_000:02d}:"
            f"{(ms % 60_000) // 1000:02d},{ms % 1000:03d}")
