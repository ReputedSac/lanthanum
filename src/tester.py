"""Test proxy nodes via batched Sing-box instances (latency, country, Gemini)."""

from __future__ import annotations

import json
import os
import shutil
import socket
import subprocess
import tempfile
import time
from concurrent.futures import ThreadPoolExecutor, as_completed
from pathlib import Path
from typing import Any

import requests

from .singbox_converter import node_to_singbox_outbound

GEMINI_BLOCK_MARKERS = (
    "isn't currently supported in your country",
    "not currently supported in your country",
    "not available in your country",
    "gemini is not available",
    "unsupported country",
    "unsupported location",
    "region is not supported",
    "not supported in your region",
    "your region",
    "detected unusual traffic",
)

GEMINI_BLOCKED_COUNTRIES = {
    "IR",
    "RU",
    "BY",
    "CN",
    "HK",
    "MO",
    "KP",
    "SY",
    "CU",
    "VE",
    "XX",
}

GEMINI_BLOCK_URLS = (
    "support.google.com/gemini",
    "google.com/sorry",
    "gemini.google.com/faq",
    "policies.google.com",
)


def find_singbox_binary() -> str | None:
    """Locate the sing-box binary on PATH or inside ./bin/."""
    found = shutil.which("sing-box")
    if found:
        return found
    local_bin = Path(__file__).resolve().parent.parent / "bin" / "sing-box"
    if local_bin.exists() and os.access(local_bin, os.X_OK):
        return str(local_bin)
    return None


def _allocate_free_ports(count: int) -> list[int]:
    """Allocate `count` ephemeral localhost TCP ports."""
    sockets: list[socket.socket] = []
    ports: list[int] = []
    try:
        for _ in range(count):
            s = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
            s.bind(("127.0.0.1", 0))
            ports.append(s.getsockname()[1])
            sockets.append(s)
    finally:
        for s in sockets:
            s.close()
    return ports


def _wait_for_port(port: int, timeout: float = 5.0) -> bool:
    deadline = time.monotonic() + timeout
    while time.monotonic() < deadline:
        try:
            with socket.create_connection(("127.0.0.1", port), timeout=0.25):
                return True
        except OSError:
            time.sleep(0.1)
    return False


def _parse_cf_trace_country(text: str) -> str:
    for line in text.splitlines():
        if line.startswith("loc="):
            code = line.split("=", 1)[1].strip().upper()
            if len(code) == 2 and code.isalpha():
                return code
    return "XX"


def _check_gemini(proxies: dict[str, str], gemini_url: str, timeout: int) -> bool:
    """Return True if Gemini responds with HTTP 200 and no geo-restriction markers."""
    try:
        resp = requests.get(
            gemini_url,
            proxies=proxies,
            timeout=timeout,
            allow_redirects=True,
            headers={
                "User-Agent": (
                    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
                    "AppleWebKit/537.36 (KHTML, like Gecko) "
                    "Chrome/124.0.0.0 Safari/537.36"
                ),
                "Accept-Language": "en-US,en;q=0.9",
            },
        )
    except requests.RequestException:
        return False

    if resp.status_code != 200:
        return False

    final_url = (resp.url or "").lower()
    if any(marker in final_url for marker in GEMINI_BLOCK_URLS):
        return False

    body_sample = (resp.text or "").lower()
    if any(marker in body_sample for marker in GEMINI_BLOCK_MARKERS):
        return False

    return True


DEFAULT_GOOGLE_REAL_URL = "https://www.google.com/"
DEFAULT_YOUTUBE_CHECK_URL = "https://www.youtube.com/generate_204"
BROWSER_UA = (
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
    "AppleWebKit/537.36 (KHTML, like Gecko) "
    "Chrome/124.0.0.0 Safari/537.36"
)


def _verify_real_traffic(
    proxies: dict[str, str],
    download_bytes: int,
    timeout: int,
) -> int | None:
    """Verify the proxy handles real browsing traffic (Google HTML + YouTube + 200KB download).

    Returns measured approximate throughput in KB/s, or None if throttled/blocked/broken.
    """
    headers = {"User-Agent": BROWSER_UA, "Accept-Language": "en-US,en;q=0.9"}

    # 1. Load real Google homepage HTML (not just a 204 ping) and reject sorry/captcha blocks
    try:
        g_resp = requests.get(
            DEFAULT_GOOGLE_REAL_URL,
            proxies=proxies,
            timeout=max(timeout, 8),
            allow_redirects=True,
            headers=headers,
        )
        if g_resp.status_code != 200:
            return None
        if "google.com/sorry" in (g_resp.url or "").lower():
            return None
        if len(g_resp.content or b"") < 10000:
            return None
    except requests.RequestException:
        return None

    # 2. Verify YouTube is reachable through the tunnel
    try:
        yt_resp = requests.get(
            DEFAULT_YOUTUBE_CHECK_URL,
            proxies=proxies,
            timeout=timeout,
            allow_redirects=False,
            headers=headers,
        )
        if yt_resp.status_code not in (200, 204):
            return None
    except requests.RequestException:
        return None

    if download_bytes <= 0:
        return 0

    # 3. Actually download `download_bytes` bytes (default 200 KB) to measure real throughput
    dl_url = f"https://speed.cloudflare.com/__down?bytes={int(download_bytes)}"
    start = time.monotonic()
    received = 0
    try:
        with requests.get(
            dl_url,
            proxies=proxies,
            timeout=max(timeout, 10),
            stream=True,
            headers={"User-Agent": BROWSER_UA},
        ) as resp:
            if resp.status_code != 200:
                return None
            for chunk in resp.iter_content(chunk_size=16384):
                if chunk:
                    received += len(chunk)
                if received >= download_bytes:
                    break
    except requests.RequestException:
        return None

    if received < download_bytes:
        return None

    elapsed = max(time.monotonic() - start, 0.05)
    return int((received / 1024.0) / elapsed)


def _probe_single_node(
    port: int,
    country_check_url: str,
    gemini_test: bool,
    gemini_url: str,
    timeout: int,
    max_latency_ms: int,
    verify_real_traffic: bool = True,
    real_download_bytes: int = 50000,
) -> dict[str, Any] | None:
    proxies = {
        "http": f"http://127.0.0.1:{port}",
        "https": f"http://127.0.0.1:{port}",
    }
    start = time.monotonic()
    try:
        resp = requests.get(
            country_check_url,
            proxies=proxies,
            timeout=timeout,
            headers={"User-Agent": "curl/8.5.0"},
        )
    except requests.RequestException:
        return None

    if resp.status_code != 200:
        return None

    latency_ms = int((time.monotonic() - start) * 1000)
    if latency_ms > max_latency_ms:
        return None

    speed_kbps: int | None = None
    if verify_real_traffic:
        speed_kbps = _verify_real_traffic(proxies, real_download_bytes, timeout=timeout)
        if speed_kbps is None:
            return None

    country = _parse_cf_trace_country(resp.text)
    gemini_ok = False
    if gemini_test and country not in GEMINI_BLOCKED_COUNTRIES:
        gemini_ok = _check_gemini(proxies, gemini_url, timeout=max(timeout, 8))

    result: dict[str, Any] = {
        "latency_ms": latency_ms,
        "country": country,
        "gemini_ok": gemini_ok,
    }
    if speed_kbps is not None:
        result["speed_kbps"] = speed_kbps
    return result


def _test_batch(
    singbox_bin: str,
    batch: list[dict[str, Any]],
    country_check_url: str,
    gemini_test: bool,
    gemini_url: str,
    timeout: int,
    max_latency_ms: int,
    workers: int,
    verify_real_traffic: bool = True,
    real_download_bytes: int = 50000,
) -> list[dict[str, Any]]:
    entries: list[tuple[dict[str, Any], int, dict[str, Any]]] = []
    ports = _allocate_free_ports(len(batch))

    inbounds: list[dict[str, Any]] = []
    outbounds: list[dict[str, Any]] = []
    rules: list[dict[str, Any]] = []

    for idx, (node, port) in enumerate(zip(batch, ports)):
        in_tag = f"in-{idx}"
        out_tag = f"out-{idx}"
        ob = node_to_singbox_outbound(node, out_tag)
        if not ob:
            continue
        inbounds.append(
            {
                "type": "http",
                "tag": in_tag,
                "listen": "127.0.0.1",
                "listen_port": port,
            }
        )
        outbounds.append(ob)
        rules.append({"inbound": [in_tag], "outbound": out_tag})
        entries.append((node, port, ob))

    if not entries:
        return []

    config = {
        "log": {"level": "fatal"},
        "inbounds": inbounds,
        "outbounds": [
            *outbounds,
            {"type": "direct", "tag": "direct"},
        ],
        "route": {
            "rules": rules,
            "final": "direct",
        },
    }

    with tempfile.NamedTemporaryFile("w", suffix=".json", delete=False, encoding="utf-8") as tmp:
        json.dump(config, tmp)
        config_path = tmp.name

    proc: subprocess.Popen[bytes] | None = None
    working: list[dict[str, Any]] = []
    config_failed = False
    try:
        # Fast pre-flight check so a single malformed outbound doesn't kill the whole batch
        check = subprocess.run(
            [singbox_bin, "check", "-c", config_path],
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
            timeout=10,
        )
        if check.returncode != 0:
            config_failed = True
        else:
            proc = subprocess.Popen(
                [singbox_bin, "run", "-c", config_path],
                stdout=subprocess.DEVNULL,
                stderr=subprocess.DEVNULL,
            )
            # Wait for the first inbound port to come up (or process exit on bad config)
            if not _wait_for_port(entries[0][1], timeout=4.0):
                if proc.poll() is not None:
                    config_failed = True
            if not config_failed:
                time.sleep(0.25)

                with ThreadPoolExecutor(max_workers=max(1, min(workers, len(entries)))) as pool:
                    future_map = {
                        pool.submit(
                            _probe_single_node,
                            port,
                            country_check_url,
                            gemini_test,
                            gemini_url,
                            timeout,
                            max_latency_ms,
                            verify_real_traffic,
                            real_download_bytes,
                        ): node
                        for node, port, _ in entries
                    }
                    for fut in as_completed(future_map):
                        node = future_map[fut]
                        try:
                            result = fut.result()
                        except Exception:
                            continue
                        if result:
                            enriched = dict(node)
                            enriched.update(result)
                            working.append(enriched)
    except subprocess.TimeoutExpired:
        config_failed = True
    finally:
        if proc and proc.poll() is None:
            proc.terminate()
            try:
                proc.wait(timeout=3)
            except subprocess.TimeoutExpired:
                proc.kill()
        try:
            os.unlink(config_path)
        except OSError:
            pass

    if config_failed:
        # Bisect the batch to isolate and skip only the invalid outbound(s)
        if len(batch) <= 1:
            return []
        mid = len(batch) // 2
        left = _test_batch(
            singbox_bin,
            batch[:mid],
            country_check_url,
            gemini_test,
            gemini_url,
            timeout,
            max_latency_ms,
            workers,
            verify_real_traffic,
            real_download_bytes,
        )
        right = _test_batch(
            singbox_bin,
            batch[mid:],
            country_check_url,
            gemini_test,
            gemini_url,
            timeout,
            max_latency_ms,
            workers,
            verify_real_traffic,
            real_download_bytes,
        )
        return left + right

    return working


def test_nodes(
    nodes: list[dict[str, Any]],
    singbox_bin: str | None = None,
    batch_size: int = 40,
    timeout: int = 6,
    workers: int = 20,
    max_latency_ms: int = 2500,
    gemini_test: bool = True,
    gemini_url: str = "https://gemini.google.com/app",
    country_check_url: str = "https://www.cloudflare.com/cdn-cgi/trace",
    stop_at: int = 0,
    verify_real_traffic: bool = True,
    real_download_bytes: int = 50000,
) -> list[dict[str, Any]]:
    """Test a list of parsed nodes using sing-box and return working ones sorted by latency."""
    binary = singbox_bin or find_singbox_binary()
    if not binary:
        raise RuntimeError(
            "sing-box binary not found. Install sing-box or pass --no-test."
        )

    all_working: list[dict[str, Any]] = []
    total = len(nodes)
    batch_size = max(1, batch_size)

    for start in range(0, total, batch_size):
        chunk = nodes[start : start + batch_size]
        batch_num = start // batch_size + 1
        total_batches = (total + batch_size - 1) // batch_size
        print(f"[test] Batch {batch_num}/{total_batches} ({len(chunk)} nodes)...")
        passed = _test_batch(
            singbox_bin=binary,
            batch=chunk,
            country_check_url=country_check_url,
            gemini_test=gemini_test,
            gemini_url=gemini_url,
            timeout=timeout,
            max_latency_ms=max_latency_ms,
            workers=workers,
            verify_real_traffic=verify_real_traffic,
            real_download_bytes=real_download_bytes,
        )
        print(f"[test] Batch {batch_num}/{total_batches}: {len(passed)} alive")
        all_working.extend(passed)
        if stop_at > 0 and len(all_working) >= stop_at:
            print(f"[test] Reached target of {stop_at} alive nodes; stopping early.")
            break

    all_working.sort(key=lambda n: n.get("latency_ms", 99999))
    return all_working
