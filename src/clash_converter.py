"""Convert parsed proxy nodes to Clash / Mihomo YAML configuration."""

from __future__ import annotations

from typing import Any

import yaml


def node_to_clash_proxy(node: dict[str, Any], name: str) -> dict[str, Any] | None:
    """Convert a parsed node into a Clash/Mihomo proxy dictionary."""
    proto = node["protocol"]
    host = node["host"]
    port = int(node["port"])

    if proto == "vless":
        p: dict[str, Any] = {
            "name": name,
            "type": "vless",
            "server": host,
            "port": port,
            "uuid": node["uuid"],
            "udp": True,
        }
        if node.get("flow"):
            p["flow"] = node["flow"]
        security = (node.get("security") or "none").lower()
        if node.get("is_reality"):
            p["tls"] = True
            p["servername"] = node.get("sni") or host
            p["client-fingerprint"] = node.get("fp") or "chrome"
            p["reality-opts"] = {
                "public-key": node["pbk"],
                "short-id": node.get("sid") or "",
            }
        elif security == "tls":
            p["tls"] = True
            if node.get("sni"):
                p["servername"] = node["sni"]
            if node.get("insecure"):
                p["skip-cert-verify"] = True
            if node.get("fp"):
                p["client-fingerprint"] = node["fp"]
            if node.get("alpn"):
                p["alpn"] = list(node["alpn"])

        net = (node.get("network") or "tcp").lower()
        if net == "ws":
            p["network"] = "ws"
            ws_opts: dict[str, Any] = {"path": node.get("path") or "/"}
            if node.get("host_header"):
                ws_opts["headers"] = {"Host": node["host_header"]}
            p["ws-opts"] = ws_opts
        elif net == "grpc":
            p["network"] = "grpc"
            p["grpc-opts"] = {"grpc-service-name": node.get("service_name") or node.get("path") or ""}
        return p

    if proto == "vmess":
        p = {
            "name": name,
            "type": "vmess",
            "server": host,
            "port": port,
            "uuid": node["uuid"],
            "alterId": int(node.get("aid") or 0),
            "cipher": node.get("cipher") or "auto",
            "udp": True,
        }
        if (node.get("security") or "none").lower() == "tls":
            p["tls"] = True
            if node.get("sni"):
                p["servername"] = node["sni"]
            if node.get("fp"):
                p["client-fingerprint"] = node["fp"]
        net = (node.get("network") or "tcp").lower()
        if net == "ws":
            p["network"] = "ws"
            ws_opts = {"path": node.get("path") or "/"}
            if node.get("host_header"):
                ws_opts["headers"] = {"Host": node["host_header"]}
            p["ws-opts"] = ws_opts
        elif net == "grpc":
            p["network"] = "grpc"
            p["grpc-opts"] = {"grpc-service-name": node.get("path") or ""}
        return p

    if proto == "trojan":
        p = {
            "name": name,
            "type": "trojan",
            "server": host,
            "port": port,
            "password": node["password"],
            "udp": True,
        }
        if node.get("sni"):
            p["sni"] = node["sni"]
        if node.get("insecure"):
            p["skip-cert-verify"] = True
        if node.get("alpn"):
            p["alpn"] = list(node["alpn"])
        net = (node.get("network") or "tcp").lower()
        if net == "ws":
            p["network"] = "ws"
            ws_opts = {"path": node.get("path") or "/"}
            if node.get("host_header"):
                ws_opts["headers"] = {"Host": node["host_header"]}
            p["ws-opts"] = ws_opts
        elif net == "grpc":
            p["network"] = "grpc"
            p["grpc-opts"] = {"grpc-service-name": node.get("service_name") or node.get("path") or ""}
        return p

    if proto == "ss":
        return {
            "name": name,
            "type": "ss",
            "server": host,
            "port": port,
            "cipher": node["method"],
            "password": node["password"],
            "udp": True,
        }

    if proto == "hysteria2":
        p = {
            "name": name,
            "type": "hysteria2",
            "server": host,
            "port": port,
            "password": node["password"],
            "udp": True,
        }
        if node.get("sni"):
            p["sni"] = node["sni"]
        if node.get("insecure"):
            p["skip-cert-verify"] = True
        if node.get("obfs") and node.get("obfs_password"):
            p["obfs"] = node["obfs"]
            p["obfs-password"] = node["obfs_password"]
        return p

    if proto == "tuic":
        p = {
            "name": name,
            "type": "tuic",
            "server": host,
            "port": port,
            "uuid": node["uuid"],
            "password": node.get("password", ""),
            "congestion-controller": node.get("cc") or "bbr",
            "udp-relay-mode": node.get("udp_relay_mode") or "native",
        }
        if node.get("sni"):
            p["sni"] = node["sni"]
        if node.get("insecure"):
            p["skip-cert-verify"] = True
        if node.get("alpn"):
            p["alpn"] = list(node["alpn"])
        return p

    if proto == "wireguard":
        addrs = node.get("addresses") or ["172.16.0.2/32"]
        ipv4 = next((a.split("/")[0] for a in addrs if "." in a), "172.16.0.2")
        p = {
            "name": name,
            "type": "wireguard",
            "server": host,
            "port": port,
            "ip": ipv4,
            "private-key": node["private_key"],
            "public-key": node["public_key"],
            "udp": True,
            "mtu": int(node.get("mtu") or 1408),
        }
        if node.get("preshared_key"):
            p["pre-shared-key"] = node["preshared_key"]
        if node.get("reserved"):
            p["reserved"] = node["reserved"]
        return p

    return None


def build_clash_yaml(nodes: list[dict[str, Any]]) -> str:
    """Build a complete Clash / Mihomo YAML configuration string."""
    proxies: list[dict[str, Any]] = []
    names: list[str] = []
    gemini_names: list[str] = []
    used_names: set[str] = set()

    for idx, node in enumerate(nodes, start=1):
        base_name = node.get("display_name") or f"{node['protocol']}-{idx}"
        name = base_name
        suffix = 2
        while name in used_names:
            name = f"{base_name} #{suffix}"
            suffix += 1
        proxy = node_to_clash_proxy(node, name)
        if proxy:
            used_names.add(name)
            proxies.append(proxy)
            names.append(name)
            if node.get("gemini_ok"):
                gemini_names.append(name)

    groups: list[dict[str, Any]] = [
        {
            "name": "Proxy",
            "type": "select",
            "proxies": (["Auto", *names, "DIRECT"] if names else ["DIRECT"]),
        },
    ]
    if names:
        groups.append(
            {
                "name": "Auto",
                "type": "url-test",
                "proxies": names,
                "url": "https://www.gstatic.com/generate_204",
                "interval": 300,
                "tolerance": 100,
            }
        )
    if gemini_names:
        groups.append(
            {
                "name": "Gemini",
                "type": "url-test",
                "proxies": gemini_names,
                "url": "https://gemini.google.com/app",
                "interval": 300,
                "tolerance": 150,
            }
        )

    rules: list[str] = [
        "GEOIP,PRIVATE,DIRECT,no-resolve",
    ]
    if gemini_names:
        rules.extend(
            [
                "DOMAIN-SUFFIX,gemini.google.com,Gemini",
                "DOMAIN-SUFFIX,generativelanguage.googleapis.com,Gemini",
                "DOMAIN-SUFFIX,aistudio.google.com,Gemini",
            ]
        )
    rules.append("MATCH,Proxy")

    config: dict[str, Any] = {
        "mixed-port": 7890,
        "allow-lan": False,
        "mode": "rule",
        "log-level": "info",
        "proxies": proxies,
        "proxy-groups": groups,
        "rules": rules,
    }
    return yaml.safe_dump(config, allow_unicode=True, sort_keys=False, width=120)
