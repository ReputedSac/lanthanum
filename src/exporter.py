"""Export collected proxy nodes into subscription files, Sing-box, Clash, and README stats."""

from __future__ import annotations

import base64
import json
import shutil
from collections import defaultdict
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from .clash_converter import build_clash_yaml
from .flags import country_code_to_flag, country_name
from .parser import SUPPORTED_PROTOCOLS, with_remark
from .singbox_converter import build_singbox_client_config


def _to_base64(lines: list[str]) -> str:
    payload = "\n".join(lines).encode("utf-8")
    return base64.b64encode(payload).decode("ascii")


def _write_sub_pair(base_path: Path, uris: list[str]) -> None:
    """Write both plain URI list (<name>.txt) and base64 (<name>_base64.txt)."""
    base_path.parent.mkdir(parents=True, exist_ok=True)
    plain = "\n".join(uris) + ("\n" if uris else "")
    base_path.with_suffix(".txt").write_text(plain, encoding="utf-8")
    b64_path = base_path.parent / f"{base_path.name}_base64.txt"
    b64_path.write_text(_to_base64(uris), encoding="utf-8")


DEFAULT_YT_ADFREE_COUNTRIES = ("AL", "MD", "MM", "KH", "RU")
TLS_TRANSPORTS = {"ws", "grpc", "httpupgrade", "h2", "http"}


def is_iran_friendly(node: dict[str, Any]) -> bool:
    """Return True if the node uses clean TLS/Reality/QUIC encryption compatible with clients."""
    proto = (node.get("protocol") or "").lower()
    sec = (node.get("security") or "none").lower()
    net = (node.get("network") or "tcp").lower()
    sni = (node.get("sni") or "").lower()

    # Drop obvious troll/broken SNIs or incompatible Reality combos
    if any(bad in sni for bad in ("fuck.", "shit.", "localhost", "127.0.0.1")):
        return False
    if proto == "vless" and node.get("is_reality"):
        if net == "raw":
            return False
        if "h3" in [a.lower() for a in (node.get("alpn") or [])] and net == "tcp":
            return False
        return True
    if proto == "vless":
        return sec in ("tls", "reality")
    if proto in ("hysteria2", "tuic", "trojan"):
        return True
    if proto == "vmess":
        return sec == "tls"
    if proto == "wireguard":
        return True
    # Raw Shadowsocks (ss) without TLS/plugin is rapidly dropped by DPI
    return False


def protocol_priority(node: dict[str, Any]) -> int:
    """Lower rank = stronger censorship resistance and better real-world reliability."""
    proto = (node.get("protocol") or "").lower()
    sec = (node.get("security") or "none").lower()
    net = (node.get("network") or "tcp").lower()
    if proto == "vless" and node.get("is_reality"):
        return 0
    if proto in ("hysteria2", "tuic"):
        return 1
    if proto == "vless" and sec == "tls" and net in TLS_TRANSPORTS:
        return 2
    if proto == "trojan":
        return 3
    if proto == "vmess" and sec == "tls" and net in TLS_TRANSPORTS:
        return 4
    if proto == "vless" and sec == "tls":
        return 5
    if proto == "vmess" and sec == "tls":
        return 6
    if proto == "wireguard":
        return 7
    return 9


def credential_key(node: dict[str, Any]) -> str | None:
    """Return a shared-credential signature to prevent exporting cloned servers with the same UUID/password."""
    proto = (node.get("protocol") or "").lower()
    if proto == "vless":
        ident = (node.get("uuid") or "").strip().lower()
        pbk = (node.get("pbk") or "").strip()
        return f"vless:{ident}:{pbk}" if ident else None
    if proto in ("vmess", "tuic"):
        ident = (node.get("uuid") or "").strip().lower()
        return f"{proto}:{ident}" if ident else None
    if proto in ("trojan", "hysteria2", "ss"):
        pwd = (node.get("password") or "").strip()
        return f"{proto}:{pwd}" if pwd else None
    if proto == "wireguard":
        pk = (node.get("private_key") or "").strip()
        return f"wg:{pk}" if pk else None
    return None


def _protocol_bucket(node: dict[str, Any]) -> str:
    proto = (node.get("protocol") or "").lower()
    if proto == "vless" and node.get("is_reality"):
        return "vless-reality"
    if proto == "vless":
        return "vless-tls"
    if proto == "vmess":
        return "vmess-tls"
    return proto


def select_top_nodes(
    nodes: list[dict[str, Any]],
    max_servers: int = 10,
    youtube_adfree_countries: list[str] | tuple[str, ...] = DEFAULT_YT_ADFREE_COUNTRIES,
    max_per_country: int = 2,
    max_per_protocol: int = 4,
    iran_friendly_only: bool = True,
) -> list[dict[str, Any]]:
    """Select at most `max_servers` diverse, non-cloned nodes, reserving 1 slot for YT Ad-Free."""
    if not nodes:
        return []
    pool = [n for n in nodes if is_iran_friendly(n)] if iran_friendly_only else list(nodes)
    if not pool:
        pool = list(nodes)

    limit = max(1, int(max_servers))
    adfree_priority = [c.upper() for c in youtube_adfree_countries if c]
    priority_rank = {cc: idx for idx, cc in enumerate(adfree_priority)}

    sort_key = lambda n: (protocol_priority(n), n.get("latency_ms", 999999))

    # Find best candidate for YouTube ad-free (country priority, protocol priority, lowest latency)
    adfree_candidates = [
        (idx, node)
        for idx, node in enumerate(pool)
        if (node.get("country") or "").upper() in priority_rank
    ]
    reserved_idx: int | None = None
    selected: list[dict[str, Any]] = []
    country_counts: dict[str, int] = defaultdict(int)
    proto_counts: dict[str, int] = defaultdict(int)
    seen_creds: set[str] = set()

    if adfree_candidates:
        adfree_candidates.sort(
            key=lambda item: (
                priority_rank[(item[1].get("country") or "").upper()],
                protocol_priority(item[1]),
                item[1].get("latency_ms", 999999),
            )
        )
        reserved_idx, best_yt = adfree_candidates[0]
        yt_copy = dict(best_yt)
        yt_copy["youtube_adfree"] = True
        selected.append(yt_copy)
        country_counts[(yt_copy.get("country") or "XX").upper()] += 1
        proto_counts[_protocol_bucket(yt_copy)] += 1
        ck = credential_key(yt_copy)
        if ck:
            seen_creds.add(ck)

    # Remaining nodes sorted by protocol priority, then fastest latency
    remaining = [(idx, node) for idx, node in enumerate(pool) if idx != reserved_idx]
    remaining.sort(key=lambda item: sort_key(item[1]))

    picked_indices: set[int] = set()
    # Pass 1: diversify BOTH countries and protocols, and skip cloned credentials
    for idx, node in remaining:
        if len(selected) >= limit:
            break
        cc = (node.get("country") or "XX").upper()
        bucket = _protocol_bucket(node)
        if country_counts[cc] >= max(1, max_per_country):
            continue
        if proto_counts[bucket] >= max(1, max_per_protocol):
            continue
        ck = credential_key(node)
        if ck and ck in seen_creds:
            continue
        selected.append(dict(node))
        country_counts[cc] += 1
        proto_counts[bucket] += 1
        if ck:
            seen_creds.add(ck)
        picked_indices.add(idx)

    # Pass 2: relax protocol cap (keep country cap + clone dedup)
    if len(selected) < limit:
        for idx, node in remaining:
            if len(selected) >= limit:
                break
            if idx in picked_indices:
                continue
            cc = (node.get("country") or "XX").upper()
            if country_counts[cc] >= max(1, max_per_country):
                continue
            ck = credential_key(node)
            if ck and ck in seen_creds:
                continue
            selected.append(dict(node))
            country_counts[cc] += 1
            if ck:
                seen_creds.add(ck)
            picked_indices.add(idx)

    # Pass 3: fill leftover slots ignoring country cap (still skip cloned credentials)
    if len(selected) < limit:
        for idx, node in remaining:
            if len(selected) >= limit:
                break
            if idx in picked_indices:
                continue
            ck = credential_key(node)
            if ck and ck in seen_creds:
                continue
            selected.append(dict(node))
            if ck:
                seen_creds.add(ck)
            picked_indices.add(idx)

    # Pass 4: absolute fallback if still under limit
    if len(selected) < limit:
        for idx, node in remaining:
            if len(selected) >= limit:
                break
            if idx in picked_indices:
                continue
            selected.append(dict(node))

    selected.sort(
        key=lambda n: (
            not bool(n.get("youtube_adfree")),
            protocol_priority(n),
            n.get("latency_ms", 999999),
        )
    )
    return selected


def _build_display_name(node: dict[str, Any], prefix: str) -> str:
    parts: list[str] = []
    cc = node.get("country")
    if cc:
        parts.append(f"{country_code_to_flag(cc)} {cc}")
    else:
        parts.append(f"🌐 {node['protocol'].upper()}")

    if node.get("latency_ms") is not None:
        parts.append(f"{node['latency_ms']}ms")
    if node.get("speed_kbps"):
        parts.append(f"{node['speed_kbps']}KB/s")
    if node.get("youtube_adfree"):
        parts.append("YT-AdFree")
    if node.get("gemini_ok"):
        parts.append("Gemini")
    if node.get("is_reality"):
        parts.append("Reality")
    if prefix:
        parts.append(prefix)
    return " | ".join(parts)


def export_all(
    nodes: list[dict[str, Any]],
    output_dir: Path,
    tag_prefix: str = "Collector",
    tested: bool = True,
    fetch_stats: dict[str, int] | None = None,
    raw_count: int = 0,
    dedup_count: int = 0,
) -> dict[str, Any]:
    """Write all subscription outputs and return summary stats."""
    output_dir.mkdir(parents=True, exist_ok=True)

    # Clean stale split directories so deleted countries don't linger
    for sub_folder in ("protocols", "countries"):
        target = output_dir / sub_folder
        if target.exists():
            shutil.rmtree(target)
        target.mkdir(parents=True, exist_ok=True)

    # Decorate nodes with clean display names and updated URIs
    tagged_nodes: list[dict[str, Any]] = []
    all_uris: list[str] = []
    gemini_nodes: list[dict[str, Any]] = []
    gemini_uris: list[str] = []
    by_protocol: dict[str, list[str]] = defaultdict(list)
    by_country: dict[str, list[str]] = defaultdict(list)

    for node in nodes:
        copy = dict(node)
        display_name = _build_display_name(copy, tag_prefix)
        copy["display_name"] = display_name
        updated_uri = with_remark(copy, display_name)
        copy["exported_uri"] = updated_uri
        tagged_nodes.append(copy)
        all_uris.append(updated_uri)

        proto = copy["protocol"]
        by_protocol[proto].append(updated_uri)
        if copy.get("is_reality"):
            by_protocol["reality"].append(updated_uri)

        if copy.get("gemini_ok"):
            gemini_nodes.append(copy)
            gemini_uris.append(updated_uri)

        cc = (copy.get("country") or "").upper()
        if cc and cc != "XX":
            by_country[cc].append(updated_uri)

    # 1. All configs
    _write_sub_pair(output_dir / "all", all_uris)

    # 2. Gemini-accessible configs
    _write_sub_pair(output_dir / "gemini", gemini_uris)

    # 3. Protocol splits (+ reality)
    protocol_counts: dict[str, int] = {}
    for proto in (*SUPPORTED_PROTOCOLS, "reality"):
        uris = by_protocol.get(proto, [])
        if uris:
            _write_sub_pair(output_dir / "protocols" / proto, uris)
            protocol_counts[proto] = len(uris)

    # 4. Country splits
    country_counts: dict[str, int] = {}
    for cc, uris in sorted(by_country.items(), key=lambda kv: (-len(kv[1]), kv[0])):
        _write_sub_pair(output_dir / "countries" / cc, uris)
        country_counts[cc] = len(uris)

    # 5. Sing-box configs
    (output_dir / "singbox.json").write_text(
        json.dumps(build_singbox_client_config(tagged_nodes), ensure_ascii=False, indent=2),
        encoding="utf-8",
    )
    (output_dir / "singbox_gemini.json").write_text(
        json.dumps(build_singbox_client_config(gemini_nodes), ensure_ascii=False, indent=2),
        encoding="utf-8",
    )

    # 6. Clash / Mihomo configs
    (output_dir / "clash.yaml").write_text(build_clash_yaml(tagged_nodes), encoding="utf-8")
    (output_dir / "clash_gemini.yaml").write_text(build_clash_yaml(gemini_nodes), encoding="utf-8")

    # 7. Stats JSON
    updated_at = datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M UTC")
    stats: dict[str, Any] = {
        "updated_at": updated_at,
        "tested": tested,
        "raw_uris_fetched": raw_count,
        "unique_parsed_nodes": dedup_count,
        "exported_total": len(tagged_nodes),
        "gemini_total": len(gemini_nodes),
        "protocols": protocol_counts,
        "countries": country_counts,
        "fetch": fetch_stats or {},
    }
    (output_dir / "stats.json").write_text(
        json.dumps(stats, ensure_ascii=False, indent=2),
        encoding="utf-8",
    )
    return stats


def update_readme_stats(readme_path: Path, stats: dict[str, Any]) -> None:
    """Update the auto-generated stats block in README.md if markers are present."""
    if not readme_path.exists():
        return
    content = readme_path.read_text(encoding="utf-8")
    start_marker = "<!-- STATS:START -->"
    end_marker = "<!-- STATS:END -->"
    if start_marker not in content or end_marker not in content:
        return

    lines: list[str] = [
        start_marker,
        f"- **آخرین آپدیت (Last Updated):** `{stats['updated_at']}`",
        f"- **تعداد کل کانفیگ‌های سالم:** `{stats['exported_total']}`",
        f"- **کانفیگ‌های سازگار با Gemini:** `{stats['gemini_total']}`",
        f"- **تست اتصال (Sing-box):** `{'فعال' if stats['tested'] else 'غیرفعال'}`",
        "",
    ]

    if stats.get("protocols"):
        lines.append("| پروتکل | تعداد | لینک ساده | لینک Base64 |")
        lines.append("| :--- | :---: | :--- | :--- |")
        for proto, count in stats["protocols"].items():
            lines.append(
                f"| `{proto}` | {count} | [txt](sub/protocols/{proto}.txt) | [base64](sub/protocols/{proto}_base64.txt) |"
            )
        lines.append("")

    if stats.get("countries"):
        lines.append("| کشور | تعداد | لینک ساده | لینک Base64 |")
        lines.append("| :--- | :---: | :--- | :--- |")
        for cc, count in list(stats["countries"].items())[:25]:
            flag = country_code_to_flag(cc)
            name = country_name(cc)
            lines.append(
                f"| {flag} {name} (`{cc}`) | {count} | [txt](sub/countries/{cc}.txt) | [base64](sub/countries/{cc}_base64.txt) |"
            )
        lines.append("")

    lines.append(end_marker)
    block = "\n".join(lines)

    prefix = content.split(start_marker, 1)[0]
    suffix = content.split(end_marker, 1)[1]
    readme_path.write_text(prefix + block + suffix, encoding="utf-8")
