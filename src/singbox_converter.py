"""Convert parsed proxy nodes to Sing-box outbounds and full client configs."""

from __future__ import annotations

from typing import Any


def _build_transport(node: dict[str, Any]) -> dict[str, Any] | None:
    net = (node.get("network") or "tcp").lower()
    if net == "ws":
        transport: dict[str, Any] = {"type": "ws", "path": node.get("path") or "/"}
        host_hdr = node.get("host_header") or node.get("sni")
        if host_hdr:
            transport["headers"] = {"Host": host_hdr}
        return transport
    if net == "grpc":
        return {
            "type": "grpc",
            "service_name": node.get("service_name") or node.get("path") or "",
        }
    if net in ("h2", "http"):
        transport = {"type": "http", "path": node.get("path") or "/"}
        host_hdr = node.get("host_header")
        if host_hdr:
            transport["host"] = [h.strip() for h in host_hdr.split(",") if h.strip()]
        return transport
    if net == "httpupgrade":
        transport = {"type": "httpupgrade", "path": node.get("path") or "/"}
        host_hdr = node.get("host_header") or node.get("sni")
        if host_hdr:
            transport["host"] = host_hdr
        return transport
    return None


def _build_tls(node: dict[str, Any], force_enable: bool = False) -> dict[str, Any] | None:
    security = (node.get("security") or "none").lower()
    is_reality = bool(node.get("is_reality"))
    if not force_enable and security not in ("tls", "reality") and not is_reality:
        return None

    tls: dict[str, Any] = {"enabled": True}
    sni = node.get("sni") or node.get("host")
    if sni:
        tls["server_name"] = sni
    if node.get("insecure"):
        tls["insecure"] = True
    alpn = node.get("alpn")
    if alpn:
        tls["alpn"] = list(alpn)
    fp = node.get("fp")
    if fp:
        tls["utls"] = {"enabled": True, "fingerprint": fp}
    elif is_reality:
        tls["utls"] = {"enabled": True, "fingerprint": "chrome"}

    if is_reality:
        reality: dict[str, Any] = {
            "enabled": True,
            "public_key": node["pbk"],
        }
        if node.get("sid"):
            reality["short_id"] = node["sid"]
        tls["reality"] = reality

    return tls


def node_to_singbox_outbound(node: dict[str, Any], tag: str) -> dict[str, Any] | None:
    """Convert a parsed node into a Sing-box outbound dict, or None if unsupported."""
    proto = node["protocol"]
    host = node["host"]
    port = int(node["port"])

    if proto == "vless":
        ob: dict[str, Any] = {
            "type": "vless",
            "tag": tag,
            "server": host,
            "server_port": port,
            "uuid": node["uuid"],
        }
        if node.get("flow"):
            ob["flow"] = node["flow"]
        tls = _build_tls(node)
        if tls:
            ob["tls"] = tls
        transport = _build_transport(node)
        if transport:
            ob["transport"] = transport
        return ob

    if proto == "vmess":
        ob = {
            "type": "vmess",
            "tag": tag,
            "server": host,
            "server_port": port,
            "uuid": node["uuid"],
            "security": node.get("cipher") or "auto",
            "alter_id": int(node.get("aid") or 0),
        }
        tls = _build_tls(node)
        if tls:
            ob["tls"] = tls
        transport = _build_transport(node)
        if transport:
            ob["transport"] = transport
        return ob

    if proto == "trojan":
        ob = {
            "type": "trojan",
            "tag": tag,
            "server": host,
            "server_port": port,
            "password": node["password"],
        }
        tls = _build_tls(node, force_enable=True)
        if tls:
            ob["tls"] = tls
        transport = _build_transport(node)
        if transport:
            ob["transport"] = transport
        return ob

    if proto == "ss":
        return {
            "type": "shadowsocks",
            "tag": tag,
            "server": host,
            "server_port": port,
            "method": node["method"],
            "password": node["password"],
        }

    if proto == "hysteria2":
        ob = {
            "type": "hysteria2",
            "tag": tag,
            "server": host,
            "server_port": port,
            "password": node["password"],
            "tls": _build_tls(node, force_enable=True),
        }
        if node.get("obfs") and node.get("obfs_password"):
            ob["obfs"] = {
                "type": node["obfs"],
                "password": node["obfs_password"],
            }
        return ob

    if proto == "tuic":
        ob = {
            "type": "tuic",
            "tag": tag,
            "server": host,
            "server_port": port,
            "uuid": node["uuid"],
            "password": node.get("password", ""),
            "congestion_control": node.get("cc") or "bbr",
            "udp_relay_mode": node.get("udp_relay_mode") or "native",
            "tls": _build_tls(node, force_enable=True),
        }
        return ob

    if proto == "wireguard":
        ob = {
            "type": "wireguard",
            "tag": tag,
            "server": host,
            "server_port": port,
            "local_address": node.get("addresses") or ["172.16.0.2/32"],
            "private_key": node["private_key"],
            "peer_public_key": node["public_key"],
            "mtu": int(node.get("mtu") or 1408),
        }
        if node.get("preshared_key"):
            ob["pre_shared_key"] = node["preshared_key"]
        if node.get("reserved"):
            ob["reserved"] = node["reserved"]
        return ob

    return None


def build_singbox_client_config(nodes: list[dict[str, Any]]) -> dict[str, Any]:
    """Build a complete, ready-to-import Sing-box client configuration."""
    outbounds: list[dict[str, Any]] = []
    tags: list[str] = []
    used_tags: set[str] = set()

    for idx, node in enumerate(nodes, start=1):
        base_tag = node.get("display_name") or f"{node['protocol']}-{idx}"
        tag = base_tag
        suffix = 2
        while tag in used_tags:
            tag = f"{base_tag} #{suffix}"
            suffix += 1
        ob = node_to_singbox_outbound(node, tag)
        if ob:
            used_tags.add(tag)
            tags.append(tag)
            outbounds.append(ob)

    selector_outbounds = ["auto", *tags, "direct"] if tags else ["direct"]
    header_outbounds: list[dict[str, Any]] = [
        {
            "type": "selector",
            "tag": "proxy",
            "outbounds": selector_outbounds,
        },
    ]
    if tags:
        header_outbounds.append(
            {
                "type": "urltest",
                "tag": "auto",
                "outbounds": tags,
                "url": "https://www.gstatic.com/generate_204",
                "interval": "3m",
                "tolerance": 100,
            }
        )

    return {
        "log": {"level": "info", "timestamp": True},
        "dns": {
            "servers": [
                {"tag": "remote", "address": "https://1.1.1.1/dns-query", "detour": "proxy"},
                {"tag": "local", "address": "local", "detour": "direct"},
            ],
            "strategy": "prefer_ipv4",
        },
        "inbounds": [
            {
                "type": "mixed",
                "tag": "mixed-in",
                "listen": "127.0.0.1",
                "listen_port": 2080,
                "sniff": True,
            }
        ],
        "outbounds": [
            *header_outbounds,
            *outbounds,
            {"type": "direct", "tag": "direct"},
            {"type": "block", "tag": "block"},
        ],
        "route": {
            "final": "proxy",
            "rules": [
                {"protocol": "dns", "outbound": "direct"},
                {"ip_is_private": True, "outbound": "direct"},
            ],
        },
    }
