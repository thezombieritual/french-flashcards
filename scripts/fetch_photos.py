#!/usr/bin/env python3
"""Fetch openly licensed Wikimedia Commons photos for concrete French noun cards.

The script searches Commons, keeps JPEG/PNG/WebP files with an open license,
rejects drawings/logos/maps, resizes to a lightweight WebP, writes attribution,
and wires `photo` / `photoCredit` onto the matching deck cards.
"""

from __future__ import annotations

import argparse
import io
import json
import re
import sys
from pathlib import Path

import time

from PIL import Image, UnidentifiedImageError

from wikimedia import (
    attribution_required,
    download_bytes,
    license_ok,
    meta_value,
    request_json,
    strip_html,
)

ROOT = Path(__file__).resolve().parents[1]
DECKS = ROOT / "decks"
PHOTO_DIR = ROOT / "public" / "photos"
QUERY_FILE = Path(__file__).with_name("photo_queries.json")
OVERRIDE_FILE = Path(__file__).with_name("photo_overrides.json")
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
ALLOWED_MIME = {"image/jpeg", "image/png", "image/webp"}
REJECT_TITLE = re.compile(
    r"\b(logo|icon|diagram|flag|coat of arms|signature|svg|chart|clipart|"
    r"drawing|illustration|cartoon|schema|pictogram|screenshot|nude|naked|"
    r"porn|sexy|lingerie|painting|museum|statue|engraving|chart|graph|"
    r"market share|art project|book page|pottery|ceramic|jar|sculpture|"
    r"archaeolog|artifact|artefact|reconstruction|mummy|fossil|skull|"
    r"karahan|lacma|walters)\b",
    re.I,
)
STOPWORDS = {
    "a", "an", "the", "of", "with", "and", "in", "on", "home", "fresh", "food",
    "fruit", "vegetable", "interior", "exterior", "residential", "metal", "wooden",
}
MAX_WIDTH = 560
WEBP_QUALITY = 72


def load_cards() -> dict[str, dict]:
    cards: dict[str, dict] = {}
    for name in FRENCH_DECKS:
        data = json.loads((DECKS / name).read_text(encoding="utf-8"))
        for card in data["cards"]:
            cards[card["id"]] = card
    return cards


def search_images(query: str, limit: int = 16) -> list[dict]:
    payload = request_json(
        {
            "action": "query",
            "generator": "search",
            "gsrsearch": f"{query} filetype:bitmap",
            "gsrnamespace": "6",
            "gsrlimit": str(limit),
            "prop": "imageinfo",
            "iiprop": "url|mime|size|extmetadata",
            "iiurlwidth": str(MAX_WIDTH + 40),
        }
    )
    pages = (payload.get("query") or {}).get("pages") or {}
    for attempt in range(4):
        if pages:
            break
        time.sleep(1.4 * (attempt + 1))
        payload = request_json(
            {
                "action": "query",
                "generator": "search",
                "gsrsearch": f"{query} filetype:bitmap",
                "gsrnamespace": "6",
                "gsrlimit": str(limit),
                "prop": "imageinfo",
                "iiprop": "url|mime|size|extmetadata",
                "iiurlwidth": str(MAX_WIDTH + 40),
            }
        )
        pages = (payload.get("query") or {}).get("pages") or {}
    ranked = sorted(pages.values(), key=lambda page: page.get("index", 999))
    return ranked


def query_tokens(query: str) -> set[str]:
    words = re.findall(r"[a-z0-9]+", query.lower())
    return {word for word in words if word not in STOPWORDS and len(word) > 2}


def title_score(title: str, query: str) -> int:
    tokens = query_tokens(query)
    hay = title.lower()
    return sum(1 for token in tokens if token in hay)


def candidate_ok(page: dict, query: str = "") -> tuple[bool, str]:
    title = str(page.get("title") or "")
    info = (page.get("imageinfo") or [None])[0]
    if not info:
        return False, "no imageinfo"
    mime = str(info.get("mime") or "")
    if mime not in ALLOWED_MIME:
        return False, f"mime {mime}"
    if REJECT_TITLE.search(title):
        allowed = False
        lowered = query.lower()
        if "flag" in lowered and re.search(r"\bflag\b", title, re.I):
            allowed = True
        if any(word in lowered for word in ("bust", "marianne", "statue")) and re.search(r"\b(statue|bust)\b", title, re.I):
            allowed = True
        if not allowed:
            return False, "rejected title"
    if re.search(r"\bmaps?\b", title, re.I) and "map" not in query.lower():
        return False, "map"
    width = int(info.get("thumbwidth") or info.get("width") or 0)
    height = int(info.get("thumbheight") or info.get("height") or 0)
    if width and width < 240:
        return False, "too small"
    if height and height < 180:
        return False, "too small"
    ext = info.get("extmetadata") or {}
    license_name = meta_value(ext, "LicenseShortName") or meta_value(ext, "License")
    license_url = meta_value(ext, "LicenseUrl")
    if not license_ok(license_name, license_url):
        return False, f"license {license_name or 'unknown'}"
    return True, license_name


def credit_line(page: dict) -> str:
    info = (page.get("imageinfo") or [{}])[0]
    ext = info.get("extmetadata") or {}
    title = str(page.get("title") or "").removeprefix("File:")
    artist = strip_html(meta_value(ext, "Artist") or meta_value(ext, "Credit") or "Unknown")
    license_name = meta_value(ext, "LicenseShortName") or meta_value(ext, "License")
    source = info.get("descriptionurl") or ""
    if attribution_required(license_name):
        return f"{title} — {artist} — {license_name} — {source}"
    return f"{title} — {artist} — {license_name} — {source}"


def compress_photo(raw: bytes, dest: Path) -> None:
    try:
        image = Image.open(io.BytesIO(raw))
        image.load()
    except (UnidentifiedImageError, OSError) as error:
        raise RuntimeError(f"not a readable image: {error}") from error
    if image.mode not in ("RGB", "L"):
        image = image.convert("RGB")
    elif image.mode == "L":
        image = image.convert("RGB")
    width, height = image.size
    if width < 200 or height < 150:
        raise RuntimeError(f"image too small: {width}x{height}")
    if width > MAX_WIDTH:
        height = max(1, round(height * (MAX_WIDTH / width)))
        image = image.resize((MAX_WIDTH, height), Image.Resampling.LANCZOS)
    dest.parent.mkdir(parents=True, exist_ok=True)
    image.save(dest, format="WEBP", quality=WEBP_QUALITY, method=6)


def page_for_title(title: str) -> dict | None:
    payload = request_json(
        {
            "action": "query",
            "titles": title,
            "prop": "imageinfo",
            "iiprop": "url|mime|size|extmetadata",
            "iiurlwidth": str(MAX_WIDTH + 40),
        }
    )
    pages = (payload.get("query") or {}).get("pages") or {}
    page = next(iter(pages.values()), None)
    if not page or page.get("missing") is not None:
        return None
    return page


def fetch_override(card_id: str, title: str) -> dict | None:
    dest = PHOTO_DIR / f"{card_id}.webp"
    sidecar = PHOTO_DIR / f"{card_id}.json"
    page = page_for_title(title)
    if not page:
        print(f"  override missing {title}", file=sys.stderr)
        return None
    ok, reason = candidate_ok(page, title)
    if not ok:
        print(f"  override rejected {title}: {reason}", file=sys.stderr)
        return None
    info = page["imageinfo"][0]
    url = info.get("thumburl") or info.get("url")
    raw = download_bytes(url)
    compress_photo(raw, dest)
    meta = {
        "id": card_id,
        "query": title,
        "path": f"photos/{card_id}.webp",
        "title": page.get("title"),
        "mime": info.get("mime"),
        "license": reason,
        "credit": credit_line(page),
        "source": info.get("descriptionurl"),
        "bytes": dest.stat().st_size,
    }
    sidecar.write_text(json.dumps(meta, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    return meta


def fetch_one(card_id: str, query: str, force: bool) -> dict | None:
    dest = PHOTO_DIR / f"{card_id}.webp"
    sidecar = PHOTO_DIR / f"{card_id}.json"
    if dest.exists() and sidecar.exists() and not force:
        meta = json.loads(sidecar.read_text(encoding="utf-8"))
        meta["path"] = f"photos/{card_id}.webp"
        return meta
    PHOTO_DIR.mkdir(parents=True, exist_ok=True)
    pages = search_images(query)
    ranked = sorted(pages, key=lambda page: (-title_score(str(page.get("title") or ""), query), page.get("index", 999)))
    errors: list[str] = []
    for page in ranked:
        ok, reason = candidate_ok(page, query)
        if not ok:
            errors.append(f"{page.get('title')}: {reason}")
            continue
        if title_score(str(page.get("title") or ""), query) == 0 and int(page.get("index") or 99) > 8:
            errors.append(f"{page.get('title')}: weak title match")
            continue
        info = page["imageinfo"][0]
        url = info.get("thumburl") or info.get("url")
        if not url:
            continue
        try:
            raw = download_bytes(url)
            compress_photo(raw, dest)
        except Exception as error:  # noqa: BLE001 — keep trying later candidates
            errors.append(f"{page.get('title')}: {error}")
            if dest.exists():
                dest.unlink()
            continue
        meta = {
            "id": card_id,
            "query": query,
            "path": f"photos/{card_id}.webp",
            "title": page.get("title"),
            "mime": info.get("mime"),
            "license": reason,
            "credit": credit_line(page),
            "source": info.get("descriptionurl"),
            "bytes": dest.stat().st_size,
        }
        sidecar.write_text(json.dumps(meta, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
        return meta
    print(f"  no photo for {card_id} ({query}); search hits {len(pages)}", file=sys.stderr)
    for item in errors[:6]:
        print(f"    {item}", file=sys.stderr)
    return None


def wire_decks(found: dict[str, dict]) -> None:
    for name in FRENCH_DECKS:
        path = DECKS / name
        data = json.loads(path.read_text(encoding="utf-8"))
        changed = False
        for card in data["cards"]:
            meta = found.get(card["id"])
            if not meta:
                if "photo" in card or "photoCredit" in card:
                    card.pop("photo", None)
                    card.pop("photoCredit", None)
                    changed = True
                continue
            if card.get("photo") != meta["path"] or card.get("photoCredit") != meta["credit"]:
                card["photo"] = meta["path"]
                card["photoCredit"] = meta["credit"]
                changed = True
        if changed:
            path.write_text(json.dumps(data, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


def write_attribution(found: dict[str, dict]) -> None:
    PHOTO_DIR.mkdir(parents=True, exist_ok=True)
    lines = [
        "French flashcards noun photos",
        "All files were downloaded from Wikimedia Commons and resized for this app.",
        "Each line is: card id — credit.",
        "",
    ]
    credits = []
    for card_id in sorted(found):
        meta = found[card_id]
        lines.append(f"{card_id}: {meta['credit']}")
        credits.append(meta)
    (PHOTO_DIR / "ATTRIBUTION.txt").write_text("\n".join(lines) + "\n", encoding="utf-8")
    (PHOTO_DIR / "credits.json").write_text(json.dumps(credits, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--force", action="store_true", help="Redownload photos even if they already exist")
    parser.add_argument("--only", nargs="*", help="Optional card ids to fetch")
    args = parser.parse_args()

    queries = json.loads(QUERY_FILE.read_text(encoding="utf-8"))
    overrides = json.loads(OVERRIDE_FILE.read_text(encoding="utf-8")) if OVERRIDE_FILE.exists() else {}
    cards = load_cards()
    missing = [card_id for card_id in queries if card_id not in cards]
    if missing:
        raise SystemExit(f"Unknown card ids in photo_queries.json: {missing}")

    wanted = args.only or list(queries)
    found: dict[str, dict] = {}
    PHOTO_DIR.mkdir(parents=True, exist_ok=True)
    for index, card_id in enumerate(wanted, start=1):
        query = queries[card_id]
        print(f"[{index}/{len(wanted)}] {card_id}: {query}")
        try:
            if card_id in overrides and (args.force or not (PHOTO_DIR / f"{card_id}.webp").exists()):
                meta = fetch_override(card_id, overrides[card_id])
            else:
                meta = fetch_one(card_id, query, args.force)
            if not meta:
                fallback = cards[card_id]["english"].split(";")[0].split("/")[0].strip()
                if fallback and fallback.lower() != query.lower():
                    print(f"  retry {card_id}: {fallback}")
                    meta = fetch_one(card_id, fallback, True)
        except Exception as error:  # noqa: BLE001 — keep going when Commons is busy
            print(f"  photo failed for {card_id}: {error}", file=sys.stderr)
            meta = None
        if meta:
            found[card_id] = meta
            print(f"  -> {meta['path']} ({meta.get('bytes', '?')} bytes) {meta.get('license')}")

    # Keep previously fetched photos that were not part of --only.
    if args.only:
        for sidecar in PHOTO_DIR.glob("*.json"):
            if sidecar.name == "credits.json":
                continue
            meta = json.loads(sidecar.read_text(encoding="utf-8"))
            found.setdefault(meta["id"], meta)

    wire_decks(found)
    write_attribution(found)
    total = sum((PHOTO_DIR / f"{card_id}.webp").stat().st_size for card_id in found)
    print(f"Photos ready: {len(found)} / {len(queries)}  ({total} bytes)")
    return 0 if found else 1


if __name__ == "__main__":
    raise SystemExit(main())
