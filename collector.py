#!/usr/bin/env python3
"""Main entrypoint for the V2Ray / Sing-box collector."""

from __future__ import annotations

import argparse
import json
import random
import sys
from pathlib import Path

from src.exporter import (
    DEFAULT_YT_ADFREE_COUNTRIES,
    export_all,
    is_iran_friendly,
    select_top_nodes,
    update_readme_stats,
)
from src.fetcher import fetch_all_sources
from src.parser import parse_and_deduplicate
from src.tester import find_singbox_binary, test_nodes


def load_config(path: Path) -> dict:
    with path.open("r", encoding="utf-8") as fh:
        return json.load(fh)


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Collect, test, and export V2Ray/Sing-box configs.")
    parser.add_argument(
        "--config",
        type=Path,
        default=Path("sources.json"),
        help="Path to sources.json configuration file.",
    )
    parser.add_argument(
        "--output",
        type=Path,
        default=Path("sub"),
        help="Output directory for generated subscriptions.",
    )
    parser.add_argument(
        "--no-test",
        action="store_true",
        help="Skip live sing-box connectivity/country/Gemini testing.",
    )
    parser.add_argument(
        "--no-gemini",
        action="store_true",
        help="Disable Gemini availability testing even if enabled in config.",
    )
    parser.add_argument(
        "--max-test",
        type=int,
        default=None,
        help="Override max_configs_to_test from sources.json.",
    )
    parser.add_argument(
        "--skip-telegram",
        action="store_true",
        help="Skip Telegram channels (useful when running from Iran where t.me is blocked).",
    )
    parser.add_argument(
        "--stop-at",
        type=int,
        default=0,
        help="Stop testing early once this many alive nodes are found (0 = test all).",
    )
    parser.add_argument(
        "--max-latency",
        type=int,
        default=None,
        help="Override max_latency_ms from sources.json.",
    )
    return parser.parse_args()


def main() -> int:
    args = parse_args()
    root = Path(__file__).resolve().parent
    config_path = args.config if args.config.is_absolute() else root / args.config
    output_dir = args.output if args.output.is_absolute() else root / args.output

    config = load_config(config_path)
    settings = config.get("settings", {})
    channels = [] if args.skip_telegram else config.get("telegram_channels", [])
    sub_urls = config.get("subscription_urls", [])

    print(f"[collector] Fetching from {len(channels)} Telegram channels and {len(sub_urls)} subscriptions...")
    raw_uris, fetch_stats = fetch_all_sources(
        telegram_channels=channels,
        subscription_urls=sub_urls,
        max_pages_per_channel=int(settings.get("max_pages_per_channel", 1)),
        timeout=int(settings.get("fetch_timeout", 15)),
    )
    print(f"[collector] Total raw URIs fetched: {len(raw_uris)}")

    nodes = parse_and_deduplicate(raw_uris)
    dedup_count = len(nodes)
    print(f"[collector] Valid unique nodes after deduplication: {dedup_count}")

    iran_friendly_only = bool(settings.get("iran_friendly_only", True))
    if iran_friendly_only:
        filtered = [n for n in nodes if is_iran_friendly(n)]
        print(
            f"[collector] Iran-friendly filter (drop raw SS & non-TLS): "
            f"{len(filtered)}/{dedup_count} kept"
        )
        if filtered:
            nodes = filtered

    tested = False
    if not args.no_test:
        binary = find_singbox_binary()
        if binary:
            max_to_test = args.max_test or int(settings.get("max_configs_to_test", 600))
            candidates = list(nodes)
            random.shuffle(candidates)
            if max_to_test > 0:
                candidates = candidates[:max_to_test]
            gemini_enabled = bool(settings.get("gemini_test", True)) and not args.no_gemini
            print(
                f"[collector] Testing {len(candidates)} nodes with {binary} "
                f"(gemini_test={gemini_enabled})..."
            )
            nodes = test_nodes(
                candidates,
                singbox_bin=binary,
                batch_size=int(settings.get("test_batch_size", 40)),
                timeout=int(settings.get("test_timeout", 6)),
                workers=int(settings.get("test_workers", 20)),
                max_latency_ms=args.max_latency or int(settings.get("max_latency_ms", 2500)),
                gemini_test=gemini_enabled,
                gemini_url=str(settings.get("gemini_url", "https://gemini.google.com/app")),
                country_check_url=str(
                    settings.get("country_check_url", "https://www.cloudflare.com/cdn-cgi/trace")
                ),
                stop_at=int(args.stop_at or 0),
                verify_real_traffic=bool(settings.get("verify_real_traffic", True)),
                real_download_bytes=int(settings.get("real_download_bytes", 50000)),
            )
            tested = True
            print(f"[collector] Alive nodes: {len(nodes)}")
        else:
            print("[collector] WARNING: sing-box not found; exporting untested nodes.")

    max_export = int(settings.get("max_export_servers", 10))
    max_per_country = int(settings.get("max_per_country", 2))
    max_per_protocol = int(settings.get("max_per_protocol", 4))
    yt_adfree_countries = settings.get("youtube_adfree_countries", list(DEFAULT_YT_ADFREE_COUNTRIES))
    selected_nodes = select_top_nodes(
        nodes,
        max_servers=max_export,
        youtube_adfree_countries=yt_adfree_countries,
        max_per_country=max_per_country,
        max_per_protocol=max_per_protocol,
        iran_friendly_only=iran_friendly_only,
    )
    print(f"[collector] Selected top {len(selected_nodes)} servers (limit={max_export})")

    stats = export_all(
        nodes=selected_nodes,
        output_dir=output_dir,
        tag_prefix=str(settings.get("tag_prefix", "Collector")),
        tested=tested,
        fetch_stats=fetch_stats,
        raw_count=len(raw_uris),
        dedup_count=dedup_count,
    )
    update_readme_stats(root / "README.md", stats)

    print(
        f"[collector] Done! Exported {stats['exported_total']} configs "
        f"({stats['gemini_total']} Gemini-ready) to {output_dir}"
    )
    return 0


if __name__ == "__main__":
    sys.exit(main())
