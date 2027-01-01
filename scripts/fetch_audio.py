#!/usr/bin/env python3
"""Fetch human French audio from Lingua Libre / Wikimedia Commons, with neural TTS fallback.

For every French card the script:
1. Looks for a clean Lingua Libre recording of the full spoken prompt.
   Noun cards must include the article (`la maison`, `l'eau`); a bare headword is not enough.
2. Falls back to another open Commons French pronunciation when one exists.
3. Otherwise generates a compact MP3 with free edge-tts (fr-FR-DeniseNeural).
4. Also writes a neural MP3 of the example sentence.
5. Transcodes everything to mono MP3 and wires `audio` / `audioExample` on the cards.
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
DECKS = ROOT / "decks"
AUDIO_DIR = ROOT / "public" / "audio" / "fr"
FRENCH_DECKS = [
    "family-life.json",
    "food-meals.json",
    "home-household.json",
    "time-calendar.json",
    "travel.json",
    "health.json",
    "work.json",
    "civic-life.json",
]
VOICE = "fr-FR-DeniseNeural"
AUDIO_MIME = {"audio/wav", "audio/x-wav", "audio/wave", "audio/ogg", "audio/mpeg", "audio/mp3", "audio/flac", "audio/webm"}
PREFIX = "LL-Q150 (fra)-"


def load_decks() -> list[tuple[Path, dict]]:
    decks = []
    for name in FRENCH_DECKS:
        path = DECKS / name
        decks.append((path, json.loads(path.read_text(encoding="utf-8"))))
    return decks


def normalize_spoken(value: str) -> str:
    text = value.replace("’", "'").replace("`", "'").replace("œ", "oe").replace("æ", "ae")
    text = text.replace("…", " ").replace("...", " ")
    text = re.sub(r"[?!.,;:«»\"()]", " ", text)
    text = re.sub(r"\s+", " ", text).strip().lower()
    return text


def spoken_prompt(card: dict) -> str:
    article = card.get("article")
    french = str(card["french"])
    if not article:
        return french
    if str(article).endswith("'"):
        return f"{article}{french}"
    return f"{article} {french}"


def search_titles(term: str, limit: int = 50) -> list[str]:
    cleaned = term.replace('"', "")
    payload = request_json(
        {
            "action": "query",
            "list": "search",
            "srsearch": f'intitle:"LL-Q150 (fra)" intitle:"-{cleaned}.wav"',
            "srnamespace": "6",
            "srlimit": str(limit),
        }
    )
    titles = [item["title"] for item in (payload.get("query") or {}).get("search") or []]
    if titles:
        return titles
    time.sleep(1.6)
    payload = request_json(
        {
            "action": "query",
            "list": "search",
            "srsearch": f'intitle:"LL-Q150 (fra)" intitle:"-{cleaned}.wav"',
            "srnamespace": "6",
            "srlimit": str(limit),
        }
    )
    titles = [item["title"] for item in (payload.get("query") or {}).get("search") or []]
    if titles:
        return titles
    payload = request_json(
        {
            "action": "query",
            "list": "search",
            "srsearch": f'haswbstatement:P407=Q150 intitle:"{cleaned}" intitle:.wav',
            "srnamespace": "6",
            "srlimit": str(limit),
        }
    )
    return [item["title"] for item in (payload.get("query") or {}).get("search") or []]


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
    if name.startswith(PREFIX) and name.lower().endswith(".wav"):
        body = name[len(PREFIX) : -4]
        if "-" in body:
            return body.split("-", 1)[-1].replace("_", " ")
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
    if not spoken or not target:
        return False
    return spoken == target


def spoken_variants(card: dict) -> list[str]:
    """Search terms that must match the audio the learner hears.

    Noun cards are stored as a bare headword plus a separate article. Lingua Libre
    almost always records that bare headword, so those files are not acceptable:
    the MP3 has to say `la maison`, not `maison`.
    """
    prompt = spoken_prompt(card)
    variants = [prompt, prompt.replace("'", "’"), prompt.replace("’", "'")]
    if not card.get("article"):
        french = str(card["french"])
        variants.append(french)
        variants.append(re.sub(r"[?!.,;:…]+", "", french).strip())
    cleaned = []
    seen: set[str] = set()
    for variant in variants:
        stripped = re.sub(r"[?!.,;:…]+", "", variant).strip()
        for item in (variant, stripped):
            key = normalize_spoken(item)
            if not key or key in seen:
                continue
            seen.add(key)
            cleaned.append(item)
    return cleaned


def find_human_recording(card: dict) -> dict | None:
    wanted = spoken_prompt(card)
    for variant in spoken_variants(card):
        target = normalize_spoken(variant)
        for title in search_titles(variant):
            if not title.startswith("File:LL-Q150"):
                continue
            guessed = normalize_spoken(title_transcription(title))
            if guessed and guessed != target:
                continue
            record = file_info(title)
            if record and candidate_matches(record, wanted):
                return record
    return None


def credit_matches_prompt(card: dict, credit: str) -> bool:
    title = str(credit or "").split(" — ", 1)[0]
    spoken = normalize_spoken(title_transcription(f"File:{title}") or title)
    return bool(spoken) and spoken == normalize_spoken(spoken_prompt(card))


def audio_drops_article(card: dict, meta: dict | None) -> bool:
    if not card.get("article"):
        return False
    if not meta:
        return True
    spoken = str(meta.get("spoken") or "")
    if spoken and normalize_spoken(spoken) == normalize_spoken(spoken_prompt(card)):
        if meta.get("audioSource") != "lingua-libre":
            return False
        return not credit_matches_prompt(card, str(meta.get("audioCredit") or ""))
    if meta.get("audioSource") == "lingua-libre":
        return not credit_matches_prompt(card, str(meta.get("audioCredit") or ""))
    # Neural clips generated before this fix used the bare headword.
    return True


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
    suffix = Path(urllib_suffix(url)).suffix or ".wav"
    with tempfile.NamedTemporaryFile(suffix=suffix, delete=False) as tmp:
        tmp.write(raw)
        tmp_path = Path(tmp.name)
    try:
        transcode_mp3(tmp_path, dest)
    finally:
        tmp_path.unlink(missing_ok=True)


def urllib_suffix(url: str) -> str:
    return url.split("?")[0]


def credit_for(record: dict) -> str:
    info = record["info"]
    ext = info.get("extmetadata") or {}
    artist = strip_html(meta_value(ext, "Artist") or "Lingua Libre speaker")
    license_name = meta_value(ext, "LicenseShortName") or meta_value(ext, "License") or "CC BY-SA"
    source = info.get("descriptionurl") or ""
    title = str(record.get("title") or "").removeprefix("File:")
    return f"{title} — {artist} — {license_name} — {source}"


async def process_card(card: dict, force: bool, words_only: bool = False) -> dict:
    card_id = card["id"]
    word_path = AUDIO_DIR / f"{card_id}.mp3"
    example_path = AUDIO_DIR / f"{card_id}-ex.mp3"
    sidecar = AUDIO_DIR / f"{card_id}.json"
    existing = json.loads(sidecar.read_text(encoding="utf-8")) if sidecar.exists() else None
    stale_article = audio_drops_article(card, existing)
    if (
        word_path.exists()
        and example_path.exists()
        and sidecar.exists()
        and not force
        and not stale_article
    ):
        return existing or json.loads(sidecar.read_text(encoding="utf-8"))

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

    if words_only and example_path.exists():
        pass
    else:
        await tts_to_mp3(str(card["example"]), example_path)
    meta = {
        "id": card_id,
        "french": card["french"],
        "spoken": spoken_prompt(card),
        "audio": f"audio/fr/{card_id}.mp3",
        "audioExample": f"audio/fr/{card_id}-ex.mp3",
        "audioSource": source,
        "audioCredit": credit,
        "bytes": word_path.stat().st_size + example_path.stat().st_size,
    }
    sidecar.write_text(json.dumps(meta, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    return meta


def wire_decks(found: dict[str, dict]) -> None:
    for path, data in load_decks():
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
            path.write_text(json.dumps(data, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


def write_attribution(found: dict[str, dict]) -> None:
    AUDIO_DIR.mkdir(parents=True, exist_ok=True)
    human = [meta for meta in found.values() if meta["audioSource"] == "lingua-libre"]
    neural = [meta for meta in found.values() if meta["audioSource"] != "lingua-libre"]
    lines = [
        "French flashcards audio",
        "Human recordings come from Lingua Libre / Wikimedia Commons.",
        "Noun cards keep a human recording only when it includes the article (la maison, l'eau).",
        "Other cards use free neural TTS (edge-tts, fr-FR-DeniseNeural) as a fallback.",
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


async def run(force: bool, only: list[str] | None, words_only: bool, repair_articles: bool) -> int:
    AUDIO_DIR.mkdir(parents=True, exist_ok=True)
    cards = [card for _, data in load_decks() for card in data["cards"]]
    if only:
        wanted = set(only)
        cards = [card for card in cards if card["id"] in wanted]
    if repair_articles:
        repaired = []
        for card in cards:
            sidecar = AUDIO_DIR / f"{card['id']}.json"
            meta = json.loads(sidecar.read_text(encoding="utf-8")) if sidecar.exists() else None
            if audio_drops_article(card, meta):
                repaired.append(card)
        cards = repaired
        words_only = True
        force = True
    found: dict[str, dict] = {}
    for index, card in enumerate(cards, start=1):
        print(f"[{index}/{len(cards)}] {card['id']}: {spoken_prompt(card)}")
        meta = await process_card(card, force, words_only=words_only)
        found[card["id"]] = meta
        print(f"  -> {meta['audioSource']} ({meta['bytes']} bytes)")
    if only or repair_articles:
        for sidecar in AUDIO_DIR.glob("*.json"):
            if sidecar.name == "summary.json":
                continue
            meta = json.loads(sidecar.read_text(encoding="utf-8"))
            found.setdefault(meta["id"], meta)
    wire_decks(found)
    write_attribution(found)
    human = sum(1 for meta in found.values() if meta["audioSource"] == "lingua-libre")
    print(f"Audio ready: {len(found)} cards, {human} human, {len(found) - human} neural")
    return 0


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--force", action="store_true")
    parser.add_argument("--only", nargs="*")
    parser.add_argument("--words-only", action="store_true", help="Leave example-sentence MP3s unchanged.")
    parser.add_argument(
        "--repair-articles",
        action="store_true",
        help="Regenerate noun MP3s whose current recording drops the leading article.",
    )
    args = parser.parse_args()
    return asyncio.run(run(args.force, args.only, args.words_only, args.repair_articles))


if __name__ == "__main__":
    raise SystemExit(main())
