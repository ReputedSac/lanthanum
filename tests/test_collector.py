"""Unit tests for V2Ray/Sing-box collector parsing, conversion, and export."""

from __future__ import annotations

import base64
import json
import tempfile
import unittest
from pathlib import Path

import yaml

from src.clash_converter import build_clash_yaml
from src.exporter import export_all, is_iran_friendly, select_top_nodes, update_readme_stats
from src.fetcher import extract_uris
from src.flags import country_code_to_flag
from src.parser import parse_and_deduplicate, parse_uri, with_remark
from src.singbox_converter import build_singbox_client_config
from src.tester import _parse_cf_trace_country


def _sample_vmess(ps: str = "test-vmess") -> str:
    payload = {
        "v": "2",
        "ps": ps,
        "add": "example.com",
        "port": "443",
        "id": "11111111-2222-3333-4444-555555555555",
        "aid": "0",
        "scy": "auto",
        "net": "ws",
        "type": "none",
        "host": "example.com",
        "path": "/ws",
        "tls": "tls",
        "sni": "example.com",
    }
    return "vmess://" + base64.b64encode(json.dumps(payload).encode()).decode()


SAMPLE_URIS = [
    "vless://11111111-2222-3333-4444-555555555555@1.2.3.4:443?encryption=none&security=reality&sni=www.cloudflare.com&fp=chrome&pbk=AbCdEfGhIjKlMnOpQrStUvWxYz1234567890&sid=abcd&type=tcp&flow=xtls-rprx-vision#Node1",
    "vless://11111111-2222-3333-4444-555555555555@1.2.3.4:443?encryption=none&security=reality&sni=www.cloudflare.com&fp=chrome&pbk=AbCdEfGhIjKlMnOpQrStUvWxYz1234567890&sid=abcd&type=tcp&flow=xtls-rprx-vision#DuplicateRemark",
    _sample_vmess("VMess1"),
    "trojan://secretpass@trojan.example.com:443?security=tls&sni=trojan.example.com&type=grpc&serviceName=grpc#Trojan1",
    "ss://" + base64.b64encode(b"aes-256-gcm:mysecret").decode() + "@5.6.7.8:8388#SS1",
    "hy2://hy2pass@hy.example.com:443?sni=hy.example.com&obfs=salamander&obfs-password=obfspw&insecure=1#HY2",
    "tuic://11111111-2222-3333-4444-555555555555:tuicpass@tuic.example.com:443?sni=tuic.example.com&congestion_control=bbr&alpn=h3#TUIC1",
    "wireguard://privkey123=@162.159.192.1:2408?publickey=pubkey456=&address=172.16.0.2/32&reserved=1,2,3&mtu=1280#WG1",
]


class CollectorTests(unittest.TestCase):
    def test_extract_uris_plain_and_base64(self) -> None:
        raw_text = "\n".join(SAMPLE_URIS)
        plain_found = extract_uris(raw_text)
        self.assertEqual(len(plain_found), len(SAMPLE_URIS))

        b64_text = base64.b64encode(raw_text.encode()).decode()
        b64_found = extract_uris(b64_text)
        self.assertEqual(len(b64_found), len(SAMPLE_URIS))

    def test_parse_all_protocols_and_dedup(self) -> None:
        nodes = parse_and_deduplicate(SAMPLE_URIS)
        # 8 input URIs minus 1 duplicate vless = 7 unique protocols
        self.assertEqual(len(nodes), 7)
        protocols = {n["protocol"] for n in nodes}
        self.assertEqual(
            protocols,
            {"vless", "vmess", "trojan", "ss", "hysteria2", "tuic", "wireguard"},
        )
        vless = next(n for n in nodes if n["protocol"] == "vless")
        self.assertTrue(vless["is_reality"])

    def test_with_remark(self) -> None:
        vless = parse_uri(SAMPLE_URIS[0])
        assert vless is not None
        renamed = with_remark(vless, "🇺🇸 US | 120ms | Gemini")
        self.assertTrue(renamed.startswith("vless://"))
        reparsed = parse_uri(renamed)
        assert reparsed is not None
        self.assertEqual(reparsed["remark"], "🇺🇸 US | 120ms | Gemini")

        vmess = parse_uri(_sample_vmess("old"))
        assert vmess is not None
        renamed_vmess = with_remark(vmess, "🇩🇪 DE | 95ms")
        reparsed_vmess = parse_uri(renamed_vmess)
        assert reparsed_vmess is not None
        self.assertEqual(reparsed_vmess["remark"], "🇩🇪 DE | 95ms")

    def test_singbox_and_clash_conversion(self) -> None:
        nodes = parse_and_deduplicate(SAMPLE_URIS)
        for idx, n in enumerate(nodes):
            n["display_name"] = f"Node {idx + 1}"
            n["gemini_ok"] = idx % 2 == 0

        sb_cfg = build_singbox_client_config(nodes)
        # selector + urltest + 7 nodes + direct + block = 11
        self.assertEqual(len(sb_cfg["outbounds"]), 11)

        clash_yaml = build_clash_yaml(nodes)
        parsed = yaml.safe_load(clash_yaml)
        self.assertEqual(len(parsed["proxies"]), 7)
        group_names = {g["name"] for g in parsed["proxy-groups"]}
        self.assertEqual(group_names, {"Proxy", "Auto", "Gemini"})

    def test_exporter_and_readme_update(self) -> None:
        nodes = parse_and_deduplicate(SAMPLE_URIS)
        for idx, n in enumerate(nodes):
            n["country"] = "US" if idx % 2 == 0 else "DE"
            n["latency_ms"] = 100 + idx * 10
            n["gemini_ok"] = idx % 2 == 0

        with tempfile.TemporaryDirectory() as tmp:
            out_dir = Path(tmp) / "sub"
            readme = Path(tmp) / "README.md"
            readme.write_text("# Test\n<!-- STATS:START -->\nold\n<!-- STATS:END -->\n", encoding="utf-8")

            stats = export_all(
                nodes=nodes,
                output_dir=out_dir,
                tag_prefix="Test",
                tested=True,
                raw_count=8,
                dedup_count=7,
            )
            update_readme_stats(readme, stats)

            self.assertEqual(stats["exported_total"], 7)
            self.assertEqual(stats["gemini_total"], 4)
            self.assertTrue((out_dir / "all.txt").exists())
            self.assertTrue((out_dir / "all_base64.txt").exists())
            self.assertTrue((out_dir / "gemini.txt").exists())
            self.assertTrue((out_dir / "protocols" / "reality.txt").exists())
            self.assertTrue((out_dir / "countries" / "US.txt").exists())
            self.assertTrue((out_dir / "singbox.json").exists())
            self.assertTrue((out_dir / "clash.yaml").exists())
            self.assertIn("کانفیگ‌های سازگار با Gemini", readme.read_text(encoding="utf-8"))

    def test_select_top_nodes_cap_and_yt_adfree(self) -> None:
        nodes = [
            {
                "protocol": "vless",
                "host": f"us{i}.example.com",
                "port": 443,
                "uuid": f"us-uuid-{i}",
                "security": "reality",
                "is_reality": True,
                "pbk": f"pbk-{i}",
                "country": "US",
                "latency_ms": 20 + i,
            }
            for i in range(15)
        ]
        nodes.extend(
            {
                "protocol": "vless",
                "host": f"de{i}.example.com",
                "port": 443,
                "uuid": f"de-uuid-{i}",
                "security": "tls",
                "network": "ws",
                "country": "DE",
                "latency_ms": 150 + i,
            }
            for i in range(5)
        )
        nodes.extend(
            {
                "protocol": "vmess",
                "host": f"nl{i}.example.com",
                "port": 443,
                "uuid": "shared-clone-uuid",
                "security": "tls",
                "network": "ws",
                "country": "NL",
                "latency_ms": 180 + i,
            }
            for i in range(5)
        )
        # Raw SS and plaintext VMess should be filtered out
        nodes.append({"protocol": "ss", "host": "rawss.example.com", "port": 8388, "password": "p", "country": "FR", "latency_ms": 10})
        nodes.append({"protocol": "vmess", "host": "notls.example.com", "port": 80, "uuid": "u", "security": "none", "country": "GB", "latency_ms": 12})
        nodes.append(
            {
                "protocol": "vless",
                "host": "al.example.com",
                "port": 443,
                "uuid": "al-uuid-1",
                "security": "tls",
                "network": "ws",
                "country": "AL",
                "latency_ms": 400,
            }
        )
        self.assertFalse(is_iran_friendly(nodes[-3]))  # raw ss
        self.assertFalse(is_iran_friendly(nodes[-2]))  # vmess without tls
        selected = select_top_nodes(
            nodes,
            max_servers=10,
            youtube_adfree_countries=["AL", "MD"],
            max_per_country=2,
            iran_friendly_only=True,
        )
        self.assertEqual(len(selected), 10)
        yt_nodes = [n for n in selected if n.get("youtube_adfree")]
        self.assertEqual(len(yt_nodes), 1)
        self.assertEqual(yt_nodes[0]["country"], "AL")
        # Pass 1 skips cloned NL nodes after the first one
        nl_nodes = [n for n in selected if n["country"] == "NL"]
        self.assertEqual(len(nl_nodes), 1)
        # No raw SS or plaintext VMess exported
        self.assertTrue(all(is_iran_friendly(n) for n in selected))

    def test_helpers(self) -> None:
        self.assertEqual(country_code_to_flag("US"), "🇺🇸")
        self.assertEqual(country_code_to_flag("XX"), "🌐")
        self.assertEqual(_parse_cf_trace_country("fl=123\nloc=DE\nts=1\n"), "DE")


if __name__ == "__main__":
    unittest.main()
