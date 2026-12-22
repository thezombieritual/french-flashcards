#!/usr/bin/env python3
"""Trim leading silence from bundled French MP3s without clipping the first sound.

Uses ffmpeg silenceremove at a conservative threshold and leaves a short pad so
initial consonants and vowels stay intact. Safe to re-run.
"""

from __future__ import annotations

import argparse
import subprocess
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
AUDIO_DIR = ROOT / "public" / "audio"
# Peak detection at -50 dB is quiet enough to keep soft onsets such as f, s, and l.
# start_silence leaves 30 ms so the first consonant is never shaved off.
FILTER = "silenceremove=start_periods=1:start_duration=0.02:start_threshold=-50dB:start_silence=0.03:detection=peak"


def duration_seconds(path: Path) -> float:
    result = subprocess.run(
        [
            "ffprobe",
            "-v",
            "error",
            "-show_entries",
            "format=duration",
            "-of",
            "default=noprint_wrappers=1:nokey=1",
            str(path),
        ],
        capture_output=True,
        text=True,
        check=False,
    )
    try:
        return float(result.stdout.strip())
    except ValueError:
        return 0.0


def leading_silence(path: Path) -> float:
    result = subprocess.run(
        ["ffmpeg", "-i", str(path), "-af", "silencedetect=noise=-45dB:d=0.04", "-f", "null", "-"],
        capture_output=True,
        text=True,
    )
    starts = []
    ends = []
    for line in result.stderr.splitlines():
        if "silence_start:" in line:
            starts.append(float(line.split("silence_start:")[1].split()[0]))
        if "silence_end:" in line:
            ends.append(float(line.split("silence_end:")[1].split()[0]))
    if starts and ends and starts[0] <= 0.001:
        return ends[0]
    return 0.0


def trim_file(path: Path) -> tuple[bool, str]:
    before = duration_seconds(path)
    with tempfile.NamedTemporaryFile(suffix=".mp3", delete=False) as tmp:
        tmp_path = Path(tmp.name)
    try:
        result = subprocess.run(
            [
                "ffmpeg",
                "-y",
                "-i",
                str(path),
                "-af",
                FILTER,
                "-ac",
                "1",
                "-ar",
                "22050",
                "-b:a",
                "40k",
                "-codec:a",
                "libmp3lame",
                str(tmp_path),
            ],
            capture_output=True,
            text=True,
        )
        after = duration_seconds(tmp_path) if tmp_path.exists() else 0.0
        if result.returncode != 0 or after < 0.25 or tmp_path.stat().st_size < 400:
            return False, f"kept original ({result.stderr[-180:] if result.returncode else 'trimmed file too short'})"
        # Never replace a clip with something drastically shorter than the spoken audio.
        if before and after < before * 0.45:
            return False, f"kept original (duration {before:.2f}s -> {after:.2f}s)"
        tmp_path.replace(path)
        leftover = leading_silence(path)
        if leftover > 0.06:
            pad = 0.03
            cut = max(0.0, leftover - pad)
            second = subprocess.run(
                [
                    "ffmpeg",
                    "-y",
                    "-i",
                    str(path),
                    "-af",
                    f"atrim=start={cut:.3f},asetpts=PTS-STARTPTS",
                    "-ac",
                    "1",
                    "-ar",
                    "22050",
                    "-b:a",
                    "40k",
                    "-codec:a",
                    "libmp3lame",
                    str(tmp_path),
                ],
                capture_output=True,
                text=True,
            )
            second_after = duration_seconds(tmp_path) if tmp_path.exists() else 0.0
            if second.returncode == 0 and second_after >= 0.25:
                tmp_path.replace(path)
                after = second_after
        return True, f"{before:.2f}s -> {after:.2f}s"
    finally:
        tmp_path.unlink(missing_ok=True)


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--dir", type=Path, default=AUDIO_DIR)
    parser.add_argument("--only", nargs="*", help="Trim only these MP3 paths.")
    args = parser.parse_args()
    files = [Path(item) for item in args.only] if args.only else sorted(args.dir.rglob("*.mp3"))
    files = [path if path.is_absolute() else (ROOT / path) for path in files]
    if not files:
        raise SystemExit(f"No MP3 files under {args.dir}")
    trimmed = 0
    kept = 0
    for index, path in enumerate(files, start=1):
        ok, detail = trim_file(path)
        if ok:
            trimmed += 1
        else:
            kept += 1
        label = path.relative_to(ROOT) if path.is_relative_to(ROOT) else path
        print(f"[{index}/{len(files)}] {label}: {detail}")
    print(f"Trimmed {trimmed} files, kept {kept} unchanged")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
