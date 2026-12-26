"""Parse, validate, deduplicate, and re-tag proxy URIs."""

from __future__ import annotations

import base64
import json
from typing import Any
from urllib.parse import parse_qs, quote, unquote, urlencode, urlsplit, urlunsplit


SUPPORTED_PROTOCOLS = (
    "vless",
    "vmess",
    "trojan",
    "ss",
    "hysteria2",
    "tuic",
    "wireguard",
)


def _b64decode_padded(value: str) -> str:
    clean = value.strip().replace("-", "+").replace("_", "/")
    clean += "=" * ((-len(clean)) % 4)
    return base64.b64decode(clean).decode("utf-8", errors="strict")


def _b64encode_std(value: str) -> str:
    return base64.b64encode(value.encode("utf-8")).decode("ascii")


def _first(qs: dict[str, list[str]], key: str, default: str = "") -> str:
    vals = qs.get(key)
    return vals[0] if vals else default


def _valid_host_port(host: Any, port: Any) -> tuple[str, int] | None:
    if not host:
        return None
    host_str = str(host).strip().strip("[]")
    if not host_str or " " in host_str or len(host_str) > 253:
        return None
    try:
        port_int = int(port)
    except (TypeError, ValueError):
        return None
    if not (1 <= port_int <= 65535):
        return None
    return host_str, port_int


def _parse_vless(uri: str) -> dict[str, Any] | None:
    parts = urlsplit(uri)
    hp = _valid_host_port(parts.hostname, parts.port)
    uuid = unquote(parts.username or "").strip()
    if not hp or not uuid:
        return None
    host, port = hp
    qs = parse_qs(parts.query, keep_blank_values=True)
    security = _first(qs, "security", "none").lower()
    network = _first(qs, "type", _first(qs, "net", "tcp")).lower()
    sni = _first(qs, "sni", _first(qs, "peer", ""))
    pbk = _first(qs, "pbk", "")
    sid = _first(qs, "sid", "")
    fp = _first(qs, "fp", "")
    path = _first(qs, "path", "")
    host_hdr = _first(qs, "host", "")
    service_name = _first(qs, "serviceName", "")
    flow = _first(qs, "flow", "")
    alpn = _first(qs, "alpn", "")
    insecure = _first(qs, "allowInsecure", _first(qs, "insecure", "0")) in ("1", "true", "True")

    is_reality = security == "reality" and bool(pbk)
    return {
        "protocol": "vless",
        "uri": uri,
        "host": host,
        "port": port,
        "uuid": uuid,
        "security": security,
        "is_reality": is_reality,
        "network": network,
        "sni": sni,
        "pbk": pbk,
        "sid": sid,
        "fp": fp,
        "path": path,
        "host_header": host_hdr,
        "service_name": service_name,
        "flow": flow,
        "alpn": [a.strip() for a in alpn.split(",") if a.strip()] if alpn else [],
        "insecure": insecure,
        "remark": unquote(parts.fragment or "").strip(),
        "query": {k: v[0] for k, v in qs.items() if v},
    }


def _parse_vmess(uri: str) -> dict[str, Any] | None:
    payload = uri[len("vmess://") :].strip()
    if "#" in payload:
        payload = payload.split("#", 1)[0]
    try:
        data = json.loads(_b64decode_padded(payload))
    except Exception:
        return None
    if not isinstance(data, dict):
        return None
    hp = _valid_host_port(data.get("add"), data.get("port"))
    uuid = str(data.get("id") or "").strip()
    if not hp or not uuid:
        return None
    host, port = hp
    try:
        aid = int(data.get("aid") or 0)
    except (TypeError, ValueError):
        aid = 0
    network = str(data.get("net") or "tcp").lower()
    tls = str(data.get("tls") or "").lower()
    sni = str(data.get("sni") or data.get("host") or "").strip()
    path = str(data.get("path") or "").strip()
    host_hdr = str(data.get("host") or "").strip()
    cipher = str(data.get("scy") or "auto").strip() or "auto"
    alpn_raw = str(data.get("alpn") or "").strip()
    fp = str(data.get("fp") or "").strip()

    return {
        "protocol": "vmess",
        "uri": uri,
        "host": host,
        "port": port,
        "uuid": uuid,
        "aid": aid,
        "cipher": cipher,
        "network": network,
        "security": "tls" if tls == "tls" else "none",
        "is_reality": False,
        "sni": sni,
        "path": path,
        "host_header": host_hdr,
        "fp": fp,
        "alpn": [a.strip() for a in alpn_raw.split(",") if a.strip()] if alpn_raw else [],
        "insecure": False,
        "remark": str(data.get("ps") or "").strip(),
        "raw_vmess": data,
    }


def _parse_trojan(uri: str) -> dict[str, Any] | None:
    parts = urlsplit(uri)
    hp = _valid_host_port(parts.hostname, parts.port)
    password = unquote(parts.username or "").strip()
    if not hp or not password:
        return None
    host, port = hp
    qs = parse_qs(parts.query, keep_blank_values=True)
    network = _first(qs, "type", "tcp").lower()
    sni = _first(qs, "sni", _first(qs, "peer", ""))
    path = _first(qs, "path", "")
    host_hdr = _first(qs, "host", "")
    service_name = _first(qs, "serviceName", "")
    fp = _first(qs, "fp", "")
    alpn = _first(qs, "alpn", "")
    insecure = _first(qs, "allowInsecure", _first(qs, "insecure", "0")) in ("1", "true", "True")

    return {
        "protocol": "trojan",
        "uri": uri,
        "host": host,
        "port": port,
        "password": password,
        "network": network,
        "security": _first(qs, "security", "tls").lower(),
        "is_reality": False,
        "sni": sni,
        "path": path,
        "host_header": host_hdr,
        "service_name": service_name,
        "fp": fp,
        "alpn": [a.strip() for a in alpn.split(",") if a.strip()] if alpn else [],
        "insecure": insecure,
        "remark": unquote(parts.fragment or "").strip(),
    }


def _parse_ss(uri: str) -> dict[str, Any] | None:
    body = uri[len("ss://") :].strip()
    remark = ""
    if "#" in body:
        body, frag = body.split("#", 1)
        remark = unquote(frag).strip()

    # Drop query params (e.g. plugin=) for core parsing, preserve if needed
    query = ""
    if "?" in body:
        body, query = body.split("?", 1)

    method = ""
    password = ""
    host = ""
    port: int | None = None

    if "@" in body:
        userinfo, hostport = body.rsplit("@", 1)
        if ":" in userinfo:
            method, password = userinfo.split(":", 1)
            method = unquote(method).strip()
            password = unquote(password)
        else:
            try:
                decoded = _b64decode_padded(userinfo)
                if ":" not in decoded:
                    return None
                method, password = decoded.split(":", 1)
            except Exception:
                return None
        parsed_hp = urlsplit(f"//{hostport}")
        hp = _valid_host_port(parsed_hp.hostname, parsed_hp.port)
        if not hp:
            return None
        host, port = hp
    else:
        try:
            decoded = _b64decode_padded(body)
        except Exception:
            return None
        if "@" not in decoded or ":" not in decoded:
            return None
        userinfo, hostport = decoded.rsplit("@", 1)
        if ":" not in userinfo:
            return None
        method, password = userinfo.split(":", 1)
        parsed_hp = urlsplit(f"//{hostport}")
        hp = _valid_host_port(parsed_hp.hostname, parsed_hp.port)
        if not hp:
            return None
        host, port = hp

    method = method.strip()
    if not method or not password:
        return None

    return {
        "protocol": "ss",
        "uri": uri,
        "host": host,
        "port": port,
        "method": method,
        "password": password,
        "plugin": parse_qs(query).get("plugin", [""])[0] if query else "",
        "is_reality": False,
        "remark": remark,
    }


def _parse_hysteria2(uri: str) -> dict[str, Any] | None:
    normalized = uri
    if uri.lower().startswith("hy2://"):
        normalized = "hysteria2://" + uri[len("hy2://") :]
    parts = urlsplit(normalized)
    hp = _valid_host_port(parts.hostname, parts.port)
    password = unquote(parts.username or "").strip()
    if parts.password:
        password = f"{password}:{unquote(parts.password)}"
    if not hp or not password:
        return None
    host, port = hp
    qs = parse_qs(parts.query, keep_blank_values=True)
    return {
        "protocol": "hysteria2",
        "uri": normalized,
        "host": host,
        "port": port,
        "password": password,
        "sni": _first(qs, "sni", ""),
        "obfs": _first(qs, "obfs", ""),
        "obfs_password": _first(qs, "obfs-password", ""),
        "insecure": _first(qs, "insecure", "0") in ("1", "true", "True"),
        "is_reality": False,
        "remark": unquote(parts.fragment or "").strip(),
    }


def _parse_tuic(uri: str) -> dict[str, Any] | None:
    parts = urlsplit(uri)
    hp = _valid_host_port(parts.hostname, parts.port)
    uuid = unquote(parts.username or "").strip()
    password = unquote(parts.password or "").strip()
    if not hp or not uuid:
        return None
    host, port = hp
    qs = parse_qs(parts.query, keep_blank_values=True)
    alpn = _first(qs, "alpn", "")
    return {
        "protocol": "tuic",
        "uri": uri,
        "host": host,
        "port": port,
        "uuid": uuid,
        "password": password,
        "sni": _first(qs, "sni", ""),
        "cc": _first(qs, "congestion_control", "bbr"),
        "udp_relay_mode": _first(qs, "udp_relay_mode", "native"),
        "alpn": [a.strip() for a in alpn.split(",") if a.strip()] if alpn else [],
        "insecure": _first(qs, "allow_insecure", _first(qs, "insecure", "0")) in ("1", "true", "True"),
        "is_reality": False,
        "remark": unquote(parts.fragment or "").strip(),
    }


def _parse_wireguard(uri: str) -> dict[str, Any] | None:
    normalized = uri
    if uri.lower().startswith("wg://"):
        normalized = "wireguard://" + uri[len("wg://") :]
    parts = urlsplit(normalized)
    hp = _valid_host_port(parts.hostname, parts.port)
    private_key = unquote(parts.username or "").strip()
    if not hp or not private_key:
        return None
    host, port = hp
    qs = parse_qs(parts.query, keep_blank_values=True)
    public_key = _first(qs, "publickey", _first(qs, "publicKey", ""))
    if not public_key:
        return None
    address_raw = _first(qs, "address", "172.16.0.2/32")
    addresses = [a.strip() for a in address_raw.split(",") if a.strip()]
    reserved_raw = _first(qs, "reserved", "")
    reserved: list[int] = []
    if reserved_raw:
        try:
            reserved = [int(x.strip()) for x in reserved_raw.split(",") if x.strip()]
        except ValueError:
            reserved = []
    try:
        mtu = int(_first(qs, "mtu", "1408"))
    except ValueError:
        mtu = 1408

    return {
        "protocol": "wireguard",
        "uri": normalized,
        "host": host,
        "port": port,
        "private_key": private_key,
        "public_key": public_key,
        "preshared_key": _first(qs, "presharedkey", _first(qs, "psk", "")),
        "addresses": addresses,
        "reserved": reserved,
        "mtu": mtu,
        "is_reality": False,
        "remark": unquote(parts.fragment or "").strip(),
    }


def parse_uri(uri: str) -> dict[str, Any] | None:
    """Parse a single proxy URI into a normalized dictionary."""
    if not uri or "://" not in uri:
        return None
    scheme = uri.split("://", 1)[0].lower().strip()
    try:
        if scheme == "vless":
            return _parse_vless(uri)
        if scheme == "vmess":
            return _parse_vmess(uri)
        if scheme == "trojan":
            return _parse_trojan(uri)
        if scheme == "ss":
            return _parse_ss(uri)
        if scheme in ("hysteria2", "hy2"):
            return _parse_hysteria2(uri)
        if scheme == "tuic":
            return _parse_tuic(uri)
        if scheme in ("wireguard", "wg"):
            return _parse_wireguard(uri)
    except Exception:
        return None
    return None


def dedup_key(node: dict[str, Any]) -> tuple[Any, ...]:
    """Build a canonical deduplication key ignoring remarks."""
    proto = node["protocol"]
    base = (proto, node["host"].lower(), int(node["port"]))
    if proto == "vless":
        return base + (
            node["uuid"],
            node.get("security", ""),
            node.get("network", ""),
            node.get("sni", ""),
            node.get("path", ""),
            node.get("pbk", ""),
            node.get("sid", ""),
        )
    if proto == "vmess":
        return base + (
            node["uuid"],
            node.get("security", ""),
            node.get("network", ""),
            node.get("sni", ""),
            node.get("path", ""),
        )
    if proto == "trojan":
        return base + (
            node["password"],
            node.get("network", ""),
            node.get("sni", ""),
            node.get("path", ""),
        )
    if proto == "ss":
        return base + (node["method"], node["password"])
    if proto == "hysteria2":
        return base + (node["password"], node.get("sni", ""), node.get("obfs", ""))
    if proto == "tuic":
        return base + (node["uuid"], node.get("password", ""), node.get("sni", ""))
    if proto == "wireguard":
        return base + (node["private_key"], node["public_key"])
    return base


def parse_and_deduplicate(raw_uris: list[str]) -> list[dict[str, Any]]:
    """Parse raw URIs and remove duplicates while preserving first occurrence."""
    seen: set[tuple[Any, ...]] = set()
    nodes: list[dict[str, Any]] = []
    for raw in raw_uris:
        node = parse_uri(raw)
        if not node:
            continue
        key = dedup_key(node)
        if key in seen:
            continue
        seen.add(key)
        nodes.append(node)
    return nodes


def with_remark(node: dict[str, Any], remark: str) -> str:
    """Return the node's share URI with an updated remark/fragment."""
    proto = node["protocol"]
    if proto == "vmess":
        payload = dict(node.get("raw_vmess", {}))
        payload["ps"] = remark
        encoded = _b64encode_std(json.dumps(payload, ensure_ascii=False, separators=(",", ":")))
        return f"vmess://{encoded}"

    parts = urlsplit(node["uri"])
    return urlunsplit((parts.scheme, parts.netloc, parts.path, parts.query, quote(remark, safe="")))
