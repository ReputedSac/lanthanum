/**
 * Lanthanum — Smart Universal Subscription Worker (Cloudflare Workers)
 *
 * - Opens in a browser (text/html) -> sleek dark-mode dashboard (from docs/index.html)
 * - Opens in Clash / Mihomo / Stash -> sub/clash.yaml
 * - Opens in Sing-box / SFA / SFI / SFM -> sub/singbox.json
 * - Opens in v2rayNG / Hiddify / Shadowrocket / Streisand / etc. -> sub/all_base64.txt
 * - Explicit overrides via ?format=base64|plain|gemini|clash|gemini-clash|singbox|gemini-singbox
 */

const REPO_RAW = "https://raw.githubusercontent.com/ReputedSac/lanthanum/main";

const FORMAT_MAP = {
  base64: { path: "sub/all_base64.txt", type: "text/plain; charset=utf-8", ext: "txt" },
  plain: { path: "sub/all.txt", type: "text/plain; charset=utf-8", ext: "txt" },
  gemini: { path: "sub/gemini_base64.txt", type: "text/plain; charset=utf-8", ext: "txt" },
  "gemini-plain": { path: "sub/gemini.txt", type: "text/plain; charset=utf-8", ext: "txt" },
  clash: { path: "sub/clash.yaml", type: "text/yaml; charset=utf-8", ext: "yaml" },
  "gemini-clash": { path: "sub/clash_gemini.yaml", type: "text/yaml; charset=utf-8", ext: "yaml" },
  singbox: { path: "sub/singbox.json", type: "application/json; charset=utf-8", ext: "json" },
  "gemini-singbox": { path: "sub/singbox_gemini.json", type: "application/json; charset=utf-8", ext: "json" },
};

function detectFormatFromUA(userAgent) {
  const ua = (userAgent || "").toLowerCase();
  if (!ua) return "base64";
  if (/(clash|mihomo|stash|verge|flclash|meta)/.test(ua)) return "clash";
  if (/(sing-box|singbox|\bsfa\b|\bsfi\b|\bsfm\b)/.test(ua)) return "singbox";
  if (
    /(v2ray|hiddify|nekobox|nekoray|shadowrocket|streisand|karing|loon|surge|quantumult|sagernet|matsuri|passwall|v2box|foxray|npv|fairvpn|rocket|httpcustom|go-http-client|curl|wget|python-requests)/.test(
      ua
    )
  ) {
    return "base64";
  }
  return null;
}

function isBrowserRequest(request) {
  const accept = (request.headers.get("accept") || "").toLowerCase();
  const ua = (request.headers.get("user-agent") || "").toLowerCase();
  const looksLikeBrowser = /(mozilla|chrome|safari|firefox|edg|opera)/.test(ua);
  const wantsHtml = accept.includes("text/html");
  return looksLikeBrowser && wantsHtml;
}

function subscriptionHeaders(contentType, origin, filename) {
  // base64("Lanthanum") = "TGFudGhhbnVt"
  return {
    "content-type": contentType,
    "content-disposition": `inline; filename="${filename}"`,
    "profile-title": "base64:TGFudGhhbnVt",
    "profile-update-interval": "1",
    "profile-web-page-url": origin,
    "subscription-userinfo": "upload=0; download=0; total=109951162777600; expire=0",
    "access-control-allow-origin": "*",
    "cache-control": "public, max-age=180",
  };
}

export default {
  async fetch(request) {
    const url = new URL(request.url);
    const formatParam = (url.searchParams.get("format") || "").toLowerCase().trim();
    const ua = request.headers.get("user-agent") || "";

    // 1. Explicit format requested via query param (?format=...)
    if (formatParam && FORMAT_MAP[formatParam]) {
      const target = FORMAT_MAP[formatParam];
      const upstream = await fetch(`${REPO_RAW}/${target.path}`, {
        cf: { cacheTtl: 180, cacheEverything: true },
      });
      if (!upstream.ok) {
        return new Response("Upstream subscription unavailable", { status: 502 });
      }
      const body = await upstream.text();
      return new Response(body, {
        status: 200,
        headers: subscriptionHeaders(
          target.type,
          url.origin,
          `lanthanum-${formatParam}.${target.ext}`
        ),
      });
    }

    // 2. VPN client User-Agent detection
    const detected = detectFormatFromUA(ua);
    if (detected && FORMAT_MAP[detected]) {
      const target = FORMAT_MAP[detected];
      const upstream = await fetch(`${REPO_RAW}/${target.path}`, {
        cf: { cacheTtl: 180, cacheEverything: true },
      });
      if (!upstream.ok) {
        return new Response("Upstream subscription unavailable", { status: 502 });
      }
      const body = await upstream.text();
      return new Response(body, {
        status: 200,
        headers: subscriptionHeaders(target.type, url.origin, `lanthanum.${target.ext}`),
      });
    }

    // 3. Human browser visit -> serve sleek dashboard HTML
    if (isBrowserRequest(request)) {
      const htmlRes = await fetch(`${REPO_RAW}/docs/index.html`, {
        cf: { cacheTtl: 300, cacheEverything: true },
      });
      if (htmlRes.ok) {
        let html = await htmlRes.text();
        html = html.replace(
          "<script>",
          "<script>window.__LANTHANUM_WORKER__ = true;</script>\n  <script>"
        );
        return new Response(html, {
          status: 200,
          headers: {
            "content-type": "text/html; charset=utf-8",
            "cache-control": "public, max-age=300",
          },
        });
      }
    }

    // 4. Fallback for unknown clients -> base64 subscription
    const fallback = FORMAT_MAP.base64;
    const upstream = await fetch(`${REPO_RAW}/${fallback.path}`, {
      cf: { cacheTtl: 180, cacheEverything: true },
    });
    if (!upstream.ok) {
      return new Response("Upstream subscription unavailable", { status: 502 });
    }
    return new Response(await upstream.text(), {
      status: 200,
      headers: subscriptionHeaders(fallback.type, url.origin, "lanthanum.txt"),
    });
  },
};
