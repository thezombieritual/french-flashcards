#!/usr/bin/env python3
"""Fetch Mandarin audio for the Chinese starter deck.

Looks for a clean Lingua Libre / Commons recording of the hanzi when one exists.
Otherwise generates compact MP3s with free edge-tts (zh-CN-XiaoxiaoNeural).
Stroke-name cards speak the stroke's Chinese name (the hanzi on the card).
Example sentences are neural TTS. Leading silence is trimmed during transcode.
"""

from __future__ import annotations

import argparse
import asyncio
import json
import re
import subprocess
import sys
import tempfile
import time
from pathlib import Path

import edge_tts

from wikimedia import download_bytes, license_ok, meta_value, request_json, strip_html

ROOT = Path(__file__).resolve().parents[1]
DECK = ROOT / "decks" / "chinese-starter.json"
AUDIO_DIR = ROOT / "public" / "audio" / "zh"
VOICE = "zh-CN-XiaoxiaoNeural"
AUDIO_MIME = {"audio/wav", "audio/x-wav", "audio/wave", "audio/ogg", "audio/mpeg", "audio/mp3", "audio/flac", "audio/webm"}
# Lingua Libre Mandarin recordings use the cmn / zho language codes.
PREFIXES = ("LL-Q9192 (cmn)-", "LL-Q7850 (zho)-", "LL-Q9192 (cmn-hans)-")


def spoken_prompt(card: dict) -> str:
    return str(card["french"]).strip()


def normalize_spoken(value: str) -> str:
    text = re.sub(r"\s+", "", str(value or ""))
    text = text.replace("。", "").replace("，", "").replace("、", "")
    return text


def search_titles(term: str, limit: int = 20) -> list[str]:
    cleaned = term.replace('"', "")
    queries = [
        f'intitle:"LL-Q9192" intitle:"-{cleaned}.wav"',
        f'intitle:"LL-Q7850" intitle:"-{cleaned}.wav"',
        f'haswbstatement:P407=Q9192 intitle:"{cleaned}" intitle:.wav',
    ]
    titles: list[str] = []
    for query in queries:
        payload = request_json(
            {
                "action": "query",
                "list": "search",
                "srsearch": query,
                "srnamespace": "6",
                "srlimit": str(limit),
            }
        )
        found = [item["title"] for item in (payload.get("query") or {}).get("search") or []]
        titles.extend(found)
        if found:
            break
        time.sleep(0.4)
    # Preserve order, drop duplicates.
    seen: set[str] = set()
    unique = []
    for title in titles:
        if title not in seen:
            seen.add(title)
            unique.append(title)
    return unique


def file_info(title: str) -> dict | None:
    payload = request_json(
        {
            "action": "query",
            "titles": title,
            "prop": "imageinfo|revisions",
            "iiprop": "url|mime|size|extmetadata",
            "rvprop": "content",
            "rvslots": "main",
        }
    )
    pages = (payload.get("query") or {}).get("pages") or {}
    page = next(iter(pages.values()), None)
    if not page or page.get("missing") is not None:
        return None
    info = (page.get("imageinfo") or [None])[0]
    if not info:
        return None
    revision = ((page.get("revisions") or [{}])[0])
    slots = revision.get("slots") or {}
    wikitext = ((slots.get("main") or {}).get("*")) or revision.get("*") or ""
    return {"title": title, "info": info, "wikitext": wikitext}


def title_transcription(title: str) -> str:
    name = str(title or "").removeprefix("File:")
    for prefix in PREFIXES:
        if name.startswith(prefix) and name.lower().endswith(".wav"):
            body = name[len(prefix) : -4]
            if "-" in body:
                return body.split("-", 1)[-1].replace("_", "")
    return ""


def transcription_of(record: dict) -> str:
    wikitext = record.get("wikitext") or ""
    match = re.search(r"\|transcription\s*=\s*([^\n|}]+)", wikitext)
    if match:
        return match.group(1).strip()
    return title_transcription(str(record.get("title") or ""))


def candidate_matches(record: dict, wanted: str) -> bool:
    info = record["info"]
    mime = str(info.get("mime") or "")
    if mime not in AUDIO_MIME and not mime.startswith("audio/"):
        return False
    ext = info.get("extmetadata") or {}
    license_name = meta_value(ext, "LicenseShortName") or meta_value(ext, "License")
    license_url = meta_value(ext, "LicenseUrl")
    if license_name and not license_ok(license_name, license_url):
        return False
    spoken = normalize_spoken(transcription_of(record))
    target = normalize_spoken(wanted)
    return bool(spoken) and spoken == target


def find_human_recording(card: dict) -> dict | None:
    wanted = spoken_prompt(card)
    target = normalize_spoken(wanted)
    for title in search_titles(wanted):
        guessed = normalize_spoken(title_transcription(title))
        if guessed and guessed != target:
            continue
        record = file_info(title)
        if record and candidate_matches(record, wanted):
            return record
    return None


def transcode_mp3(source: Path, dest: Path) -> None:
    dest.parent.mkdir(parents=True, exist_ok=True)
    cmd = [
        "ffmpeg",
        "-y",
        "-i",
        str(source),
        "-ac",
        "1",
        "-ar",
        "22050",
        "-b:a",
        "40k",
        "-codec:a",
        "libmp3lame",
        "-af",
        "silenceremove=start_periods=1:start_duration=0.02:start_threshold=-50dB:start_silence=0.03:detection=peak",
        str(dest),
    ]
    result = subprocess.run(cmd, capture_output=True, text=True)
    if result.returncode != 0 or not dest.exists() or dest.stat().st_size < 400:
        raise RuntimeError(result.stderr[-400:] or "ffmpeg failed")


async def tts_to_mp3(text: str, dest: Path) -> None:
    dest.parent.mkdir(parents=True, exist_ok=True)
    communicate = edge_tts.Communicate(text, VOICE)
    with tempfile.NamedTemporaryFile(suffix=".mp3", delete=False) as tmp:
        tmp_path = Path(tmp.name)
    try:
        await communicate.save(str(tmp_path))
        transcode_mp3(tmp_path, dest)
    finally:
        tmp_path.unlink(missing_ok=True)


def human_to_mp3(record: dict, dest: Path) -> None:
    url = record["info"].get("url")
    if not url:
        raise RuntimeError("missing audio url")
    raw = download_bytes(url)
    suffix = Path(url.split("?")[0]).suffix or ".wav"
    with tempfile.NamedTemporaryFile(suffix=suffix, delete=False) as tmp:
        tmp.write(raw)
        tmp_path = Path(tmp.name)
    try:
        transcode_mp3(tmp_path, dest)
    finally:
        tmp_path.unlink(missing_ok=True)


def credit_for(record: dict) -> str:
    info = record["info"]
    ext = info.get("extmetadata") or {}
    artist = strip_html(meta_value(ext, "Artist") or "Lingua Libre speaker")
    license_name = meta_value(ext, "LicenseShortName") or meta_value(ext, "License") or "CC BY-SA"
    source = info.get("descriptionurl") or ""
    title = str(record.get("title") or "").removeprefix("File:")
    return f"{title} — {artist} — {license_name} — {source}"


async def process_card(card: dict, force: bool) -> dict:
    card_id = card["id"]
    word_path = AUDIO_DIR / f"{card_id}.mp3"
    example_path = AUDIO_DIR / f"{card_id}-ex.mp3"
    sidecar = AUDIO_DIR / f"{card_id}.json"
    if word_path.exists() and example_path.exists() and sidecar.exists() and not force:
        return json.loads(sidecar.read_text(encoding="utf-8"))

    source = "edge-tts"
    credit = f"Neural TTS ({VOICE})"
    record = None
    try:
        record = find_human_recording(card)
    except Exception as error:  # noqa: BLE001
        print(f"  search failed for {card_id}: {error}", file=sys.stderr)
    if record:
        try:
            human_to_mp3(record, word_path)
            source = "lingua-libre"
            credit = credit_for(record)
        except Exception as error:  # noqa: BLE001
            print(f"  human audio failed for {card_id}: {error}", file=sys.stderr)
            record = None
    if not record:
        await tts_to_mp3(spoken_prompt(card), word_path)
        source = "edge-tts"
        credit = f"Neural TTS ({VOICE})"

    await tts_to_mp3(str(card["example"]), example_path)
    meta = {
        "id": card_id,
        "hanzi": card["french"],
        "spoken": spoken_prompt(card),
        "audio": f"audio/zh/{card_id}.mp3",
        "audioExample": f"audio/zh/{card_id}-ex.mp3",
        "audioSource": source,
        "audioCredit": credit,
        "bytes": word_path.stat().st_size + example_path.stat().st_size,
    }
    sidecar.write_text(json.dumps(meta, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    return meta


def wire_deck(found: dict[str, dict]) -> None:
    data = json.loads(DECK.read_text(encoding="utf-8"))
    changed = False
    for card in data["cards"]:
        meta = found.get(card["id"])
        if not meta:
            continue
        for key in ("audio", "audioExample", "audioSource", "audioCredit"):
            if card.get(key) != meta[key]:
                card[key] = meta[key]
                changed = True
    if changed:
        DECK.write_text(json.dumps(data, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


def write_attribution(found: dict[str, dict]) -> None:
    AUDIO_DIR.mkdir(parents=True, exist_ok=True)
    human = [meta for meta in found.values() if meta["audioSource"] == "lingua-libre"]
    neural = [meta for meta in found.values() if meta["audioSource"] != "lingua-libre"]
    lines = [
        "Chinese starter audio",
        "Human recordings come from Lingua Libre / Wikimedia Commons when the hanzi matches.",
        "Other cards use free neural TTS (edge-tts, zh-CN-XiaoxiaoNeural).",
        "Stroke-name cards speak the stroke's Chinese name.",
        "Example sentences are neural TTS.",
        "",
        f"Human recordings: {len(human)}",
        f"Neural fallback: {len(neural)}",
        "",
    ]
    for meta in sorted(human, key=lambda item: item["id"]):
        lines.append(f"{meta['id']}: {meta['audioCredit']}")
    (AUDIO_DIR / "ATTRIBUTION.txt").write_text("\n".join(lines) + "\n", encoding="utf-8")
    summary = {
        "human": len(human),
        "neural": len(neural),
        "total": len(found),
        "bytes": sum(meta["bytes"] for meta in found.values()),
    }
    (AUDIO_DIR / "summary.json").write_text(json.dumps(summary, indent=2) + "\n", encoding="utf-8")


async def run(force: bool, only: list[str] | None) -> int:
    AUDIO_DIR.mkdir(parents=True, exist_ok=True)
    data = json.loads(DECK.read_text(encoding="utf-8"))
    cards = data["cards"]
    if only:
        wanted = set(only)
        cards = [card for card in cards if card["id"] in wanted]
    found: dict[str, dict] = {}
    for index, card in enumerate(cards, start=1):
        print(f"[{index}/{len(cards)}] {card['id']}: {spoken_prompt(card)}")
        meta = await process_card(card, force)
        found[card["id"]] = meta
        print(f"  -> {meta['audioSource']} ({meta['bytes']} bytes)")
    if only:
        for sidecar in AUDIO_DIR.glob("*.json"):
            if sidecar.name == "summary.json":
                continue
            meta = json.loads(sidecar.read_text(encoding="utf-8"))
            found.setdefault(meta["id"], meta)
    wire_deck(found)
    write_attribution(found)
    human = sum(1 for meta in found.values() if meta["audioSource"] == "lingua-libre")
    print(f"Chinese audio ready: {len(found)} cards, {human} human, {len(found) - human} neural")
    return 0


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--force", action="store_true")
    parser.add_argument("--only", nargs="*")
    args = parser.parse_args()
    return asyncio.run(run(args.force, args.only))


if __name__ == "__main__":
    raise SystemExit(main())
