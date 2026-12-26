"""Fetch raw proxy URIs from public Telegram channels and subscription URLs."""

from __future__ import annotations

import base64
import html
import re
from concurrent.futures import ThreadPoolExecutor, as_completed
from typing import Iterable

import requests

USER_AGENT = (
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
    "AppleWebKit/537.36 (KHTML, like Gecko) "
    "Chrome/124.0.0.0 Safari/537.36"
)

URI_PATTERN = re.compile(
    r"(?:vless|vmess|trojan|ss|hysteria2|hy2|tuic|wireguard|wg)://[^\s\"'<>`\\]+",
    re.IGNORECASE,
)

MESSAGE_POST_PATTERN = re.compile(r'data-post="[^/]+/(\d+)"')
PROTOCOL_HINT_PATTERN = re.compile(
    r"(?:vless|vmess|trojan|ss|hysteria2|hy2|tuic|wireguard|wg)://",
    re.IGNORECASE,
)


def _try_base64_decode(text: str) -> str | None:
    stripped = "".join(text.strip().split())
    if len(stripped) < 16:
        return None
    # Reject obvious plain URI lists
    if PROTOCOL_HINT_PATTERN.search(stripped[:120]):
        return None
    # Base64URL or standard base64
    normalized = stripped.replace("-", "+").replace("_", "/")
    padding = (-len(normalized)) % 4
    normalized += "=" * padding
    try:
        decoded = base64.b64decode(normalized, validate=False).decode("utf-8", errors="ignore")
    except Exception:
        return None
    if PROTOCOL_HINT_PATTERN.search(decoded):
        return decoded
    return None


def extract_uris(text: str) -> list[str]:
    """Extract all supported proxy URIs from raw text, HTML, or base64 content."""
    unescaped = html.unescape(text)
    candidates = [unescaped]
    decoded = _try_base64_decode(unescaped)
    if decoded:
        candidates.append(decoded)

    found: list[str] = []
    for chunk in candidates:
        for match in URI_PATTERN.findall(chunk):
            cleaned = match.strip().rstrip(".,;)]}")
            if cleaned:
                found.append(cleaned)
    return found


def fetch_telegram_channel(
    channel: str,
    max_pages: int = 1,
    timeout: int = 15,
) -> list[str]:
    """Fetch proxy URIs from a public Telegram channel web preview."""
    clean_channel = channel.strip().lstrip("@").strip("/")
    if clean_channel.startswith("https://t.me/s/"):
        clean_channel = clean_channel[len("https://t.me/s/") :].strip("/")
    elif clean_channel.startswith("https://t.me/"):
        clean_channel = clean_channel[len("https://t.me/") :].strip("/")

    if not clean_channel:
        return []

    uris: list[str] = []
    before_id: str | None = None
    session = requests.Session()
    session.headers.update({"User-Agent": USER_AGENT})

    for _ in range(max(1, max_pages)):
        url = f"https://t.me/s/{clean_channel}"
        if before_id:
            url = f"{url}?before={before_id}"
        try:
            resp = session.get(url, timeout=timeout)
            if resp.status_code != 200:
                break
        except requests.RequestException:
            break

        body = resp.text
        uris.extend(extract_uris(body))

        ids = [int(x) for x in MESSAGE_POST_PATTERN.findall(body)]
        if not ids:
            break
        oldest = str(min(ids))
        if oldest == before_id:
            break
        before_id = oldest

    return uris


def fetch_subscription_url(url: str, timeout: int = 15) -> list[str]:
    """Fetch proxy URIs from a plain-text or base64 subscription URL."""
    target = url.strip()
    if not target:
        return []
    try:
        resp = requests.get(target, headers={"User-Agent": USER_AGENT}, timeout=timeout)
        if resp.status_code != 200:
            return []
        return extract_uris(resp.text)
    except requests.RequestException:
        return []


def fetch_all_sources(
    telegram_channels: Iterable[str],
    subscription_urls: Iterable[str],
    max_pages_per_channel: int = 1,
    timeout: int = 15,
    max_workers: int = 10,
) -> tuple[list[str], dict[str, int]]:
    """Concurrently fetch URIs from all Telegram channels and subscription URLs."""
    channels = [c for c in telegram_channels if c and c.strip()]
    subs = [u for u in subscription_urls if u and u.strip()]

    all_uris: list[str] = []
    stats = {
        "telegram_channels": len(channels),
        "telegram_ok": 0,
        "telegram_uris": 0,
        "subscription_urls": len(subs),
        "subscription_ok": 0,
        "subscription_uris": 0,
    }

    with ThreadPoolExecutor(max_workers=max(1, max_workers)) as pool:
        future_map = {}
        for ch in channels:
            fut = pool.submit(fetch_telegram_channel, ch, max_pages_per_channel, timeout)
            future_map[fut] = ("telegram", ch)
        for url in subs:
            fut = pool.submit(fetch_subscription_url, url, timeout)
            future_map[fut] = ("subscription", url)

        for fut in as_completed(future_map):
            kind, source = future_map[fut]
            try:
                result = fut.result()
            except Exception as exc:
                print(f"[fetch] {kind} failed ({source}): {exc}")
                continue
            if result:
                if kind == "telegram":
                    stats["telegram_ok"] += 1
                    stats["telegram_uris"] += len(result)
                else:
                    stats["subscription_ok"] += 1
                    stats["subscription_uris"] += len(result)
                all_uris.extend(result)
                print(f"[fetch] {kind} {source}: {len(result)} URIs")
            else:
                print(f"[fetch] {kind} {source}: 0 URIs")

    return all_uris, stats
