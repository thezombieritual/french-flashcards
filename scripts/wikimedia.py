"""Shared Wikimedia Commons helpers for the French flashcards asset scripts."""

from __future__ import annotations

import json
import time
import urllib.error
import urllib.parse
import urllib.request
from typing import Any

API = "https://commons.wikimedia.org/w/api.php"
USER_AGENT = (
    "FrenchFlashcardsBot/1.0 "
    "(https://github.com/thezombieritual/french-flashcards; educational PWA; no paid APIs)"
)
OPEN_LICENSE_MARKERS = (
    "cc0",
    "cc-zero",
    "public domain",
    "no restrictions",
    "pd-",
    "pdm",
    "cc by",
    "cc-by",
    "creativecommons.org/licenses/by/",
    "creativecommons.org/publicdomain",
)
BLOCKED_LICENSE_MARKERS = (
    "nc",
    "nd",
    "noncommercial",
    "non-commercial",
    "noderiv",
    "no deriv",
    "fair use",
    "copyrighted",
    "all rights reserved",
)


def request_json(params: dict[str, str], retries: int = 5) -> dict[str, Any]:
    query = urllib.parse.urlencode({**params, "format": "json"})
    url = f"{API}?{query}"
    last_error: Exception | None = None
    for attempt in range(retries):
        req = urllib.request.Request(url, headers={"User-Agent": USER_AGENT, "Accept": "application/json"})
        try:
            with urllib.request.urlopen(req, timeout=45) as response:
                payload = json.loads(response.read().decode("utf-8"))
            error = payload.get("error") if isinstance(payload, dict) else None
            if isinstance(error, dict) and "too-busy" in str(error.get("code", "")):
                raise TimeoutError(error.get("info") or "Wikimedia search busy")
            time.sleep(0.28)
            return payload
        except (urllib.error.URLError, TimeoutError, json.JSONDecodeError) as error:
            last_error = error
            time.sleep(1.5 * (attempt + 1))
    raise RuntimeError(f"Wikimedia API failed for {params}: {last_error}")


def download_bytes(url: str, retries: int = 5) -> bytes:
    last_error: Exception | None = None
    for attempt in range(retries):
        req = urllib.request.Request(url, headers={"User-Agent": USER_AGENT})
        try:
            with urllib.request.urlopen(req, timeout=60) as response:
                data = response.read()
            time.sleep(0.08)
            return data
        except (urllib.error.URLError, TimeoutError) as error:
            last_error = error
            time.sleep(1.5 * (attempt + 1))
    raise RuntimeError(f"Download failed for {url}: {last_error}")


def meta_value(extmetadata: dict[str, Any] | None, key: str) -> str:
    if not extmetadata:
        return ""
    item = extmetadata.get(key) or {}
    value = item.get("value") if isinstance(item, dict) else ""
    return str(value or "").strip()


def strip_html(value: str) -> str:
    out = []
    skip = False
    for char in value:
        if char == "<":
            skip = True
            continue
        if char == ">":
            skip = False
            continue
        if not skip:
            out.append(char)
    return " ".join("".join(out).replace("&nbsp;", " ").split())


def license_ok(license_name: str, license_url: str = "") -> bool:
    blob = f"{license_name} {license_url}".lower()
    if not blob.strip():
        return False
    if any(marker in blob for marker in BLOCKED_LICENSE_MARKERS):
        # "cc by" contains neither nc nor nd as whole tokens, but "cc by-nc" does.
        # Reject only when the blocked marker is actually present as a license flag.
        if "nc" in blob or "nd" in blob or "noncommercial" in blob or "noderiv" in blob:
            return False
        if "fair use" in blob or "all rights reserved" in blob:
            return False
    return any(marker in blob for marker in OPEN_LICENSE_MARKERS)


def attribution_required(license_name: str) -> bool:
    blob = license_name.lower()
    if "cc0" in blob or "public domain" in blob or blob.startswith("pd"):
        return False
    return "cc" in blob or "by" in blob
