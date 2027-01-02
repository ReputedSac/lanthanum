<p align="center">
  <img src="assets/banner.png" alt="Lanthanum Banner" width="100%">
</p>

<h1 align="center">⚡ Lanthanum — Smart V2Ray / Sing-box Collector</h1>

<p align="center">
  <a href="https://github.com/ReputedSac/lanthanum/actions/workflows/update.yml"><img src="https://github.com/ReputedSac/lanthanum/actions/workflows/update.yml/badge.svg" alt="Update Subscriptions"></a>
  <img src="https://img.shields.io/badge/Update-Every%201%20Hour-38bdf8?style=flat-square" alt="Every 1 Hour">
  <img src="https://img.shields.io/badge/Max%20Servers-10%20Clean-34d399?style=flat-square" alt="Max 10 Servers">
  <img src="https://img.shields.io/badge/Gemini-Tested-a78bfa?style=flat-square" alt="Gemini Tested">
  <img src="https://img.shields.io/badge/YouTube-AdFree%20Slot-fb7185?style=flat-square" alt="YouTube AdFree">
  <img src="https://img.shields.io/badge/License-MIT-94a3b8?style=flat-square" alt="MIT License">
</p>

<p align="center">
  <a href="#english">English</a> • <a href="#فارسی">فارسی</a> • <a href="https://reputedsac.github.io/lanthanum/">Live Dashboard</a>
</p>

---

## English

A fast, automated, and lightweight **V2Ray / Sing-box / Clash** config collector. Every hour, GitHub Actions gathers configs from **186 Telegram channels** and **13 verified GitHub subscriptions**, tests them live with **Sing-box** (auto-bisecting invalid batches), checks **exit country & Gemini availability**, reserves a **YouTube Ad-Free** server, and publishes only the **top 10 diverse servers** so clients stay crisp and fast.

### ✨ Highlights
- **Smart Cap (Max 10 Servers)**: Never floods your client with thousands of dead links.
- **Live Sing-box Testing**: Real connectivity, latency, and exit-country detection with automatic batch bisecting.
- **Country Diversity**: Caps each country (`max_per_country: 2`) so US runners don't fill all 10 slots with US servers.
- **Gemini Verified**: Filters sanctioned exit countries + checks full `gemini.google.com/app` HTML.
- **YouTube Ad-Free Slot**: Reserves 1 slot for `AL` / `MD` / `MM` / `KH` / `RU` when available.
- **Multi-Protocol**: `VLESS` (`Reality`), `VMess`, `Trojan`, `Shadowsocks`, `Hysteria2`, `TUIC`, `WireGuard`.
- **Smart Dashboard & Worker**: Includes a dark-mode web UI ([`docs/index.html`](docs/index.html)) and a User-Agent-aware Cloudflare Worker ([`worker/index.js`](worker/index.js)).

### 🔗 Subscription Links

| Format | Raw | Subscription (Base64 / Ready) |
| :--- | :--- | :--- |
| **Mix (Top 10)** | [Raw](https://raw.githubusercontent.com/ReputedSac/lanthanum/main/sub/all.txt) | [Sub](https://raw.githubusercontent.com/ReputedSac/lanthanum/main/sub/all_base64.txt) |
| **✨ Gemini Ready** | [Raw](https://raw.githubusercontent.com/ReputedSac/lanthanum/main/sub/gemini.txt) | [Sub](https://raw.githubusercontent.com/ReputedSac/lanthanum/main/sub/gemini_base64.txt) |
| **📦 Sing-box** | [JSON](https://raw.githubusercontent.com/ReputedSac/lanthanum/main/sub/singbox.json) | [Gemini JSON](https://raw.githubusercontent.com/ReputedSac/lanthanum/main/sub/singbox_gemini.json) |
| **🐱 Clash / Mihomo** | [YAML](https://raw.githubusercontent.com/ReputedSac/lanthanum/main/sub/clash.yaml) | [Gemini YAML](https://raw.githubusercontent.com/ReputedSac/lanthanum/main/sub/clash_gemini.yaml) |
| **📊 Stats** | [JSON](https://raw.githubusercontent.com/ReputedSac/lanthanum/main/sub/stats.json) | [Dashboard](https://reputedsac.github.io/lanthanum/) |

---

## فارسی

یک جمع‌آوری‌کننده‌ی حرفه‌ای، سبک و هوشمند کانفیگ‌های **V2Ray / Sing-box / Clash**. هر **۱ ساعت** با GitHub Actions از **۱۸۶ کانال عمومی تلگرام** و **۱۳ لینک Subscription فعال گیتهاب** جمع‌آوری، با هسته‌ی **Sing-box** به‌صورت واقعی تست، بر اساس کشور و دسترسی **Gemini** بررسی و فقط **۱۰ سرور برتر و متنوع** (به‌همراه رزرو یک سرور **یوتیوب بدون تبلیغ**) منتشر می‌شود تا کلاینت هیچ‌وقت سنگین یا هنگ نکند.

### ✨ امکانات کلیدی
- **سقف ۱۰ سرور برتر**: هیچ‌وقت ساب سنگین و چند هزارتایی تحویل کلاینت نمی‌دهد.
- **تست زنده با Sing-box**: تشخیص پینگ و کشور واقعی + تقسیم خودکار (bisect) دسته‌هایی که نود خراب دارند.
- **تنوع کشورها**: حداکثر ۲ سرور از هر کشور (`max_per_country: 2`) تا خروجی فقط آمریکا نشود.
- **تست دقیق Gemini**: فیلتر کشورهای تحریم‌شده + بررسی کامل پاسخ HTML صفحه‌ی `gemini.google.com/app`.
- **سرور مخصوص یوتیوب بدون تبلیغ (`YT-AdFree`)**: رزرو یک جایگاه برای `AL` / `MD` / `MM` / `KH` / `RU`.
- **پشتیبانی از همه‌ی پروتکل‌ها**: `VLESS` (`Reality`)، `VMess`، `Trojan`، `Shadowsocks`، `Hysteria2`، `TUIC`، `WireGuard`.
- **داشبورد شیک و لینک واحد هوشمند**: هم داشبورد تاریک GitHub Pages ([`docs/index.html`](docs/index.html)) و هم Cloudflare Worker هوشمند بر اساس `User-Agent` ([`worker/index.js`](worker/index.js)).

### 🔗 لینک‌های Subscription

| فرمت | لینک خام | لینک سابسکریپشن (آماده) |
| :--- | :--- | :--- |
| **ترکیبی (۱۰ سرور برتر)** | [Raw](https://raw.githubusercontent.com/ReputedSac/lanthanum/main/sub/all.txt) | [Sub](https://raw.githubusercontent.com/ReputedSac/lanthanum/main/sub/all_base64.txt) |
| **✨ سازگار با Gemini** | [Raw](https://raw.githubusercontent.com/ReputedSac/lanthanum/main/sub/gemini.txt) | [Sub](https://raw.githubusercontent.com/ReputedSac/lanthanum/main/sub/gemini_base64.txt) |
| **📦 Sing-box** | [JSON](https://raw.githubusercontent.com/ReputedSac/lanthanum/main/sub/singbox.json) | [Gemini JSON](https://raw.githubusercontent.com/ReputedSac/lanthanum/main/sub/singbox_gemini.json) |
| **🐱 Clash / Mihomo** | [YAML](https://raw.githubusercontent.com/ReputedSac/lanthanum/main/sub/clash.yaml) | [Gemini YAML](https://raw.githubusercontent.com/ReputedSac/lanthanum/main/sub/clash_gemini.yaml) |
| **📊 آمار زنده** | [JSON](https://raw.githubusercontent.com/ReputedSac/lanthanum/main/sub/stats.json) | [داشبورد وب](https://reputedsac.github.io/lanthanum/) |

## 📊 آمار آخرین آپدیت (Live Stats)

<!-- STATS:START -->
- **آخرین آپدیت (Last Updated):** `2027-01-02 15:00 UTC`
- **تعداد کل کانفیگ‌های سالم:** `10`
- **کانفیگ‌های سازگار با Gemini:** `10`
- **تست اتصال (Sing-box):** `فعال`

| پروتکل | تعداد | لینک ساده | لینک Base64 |
| :--- | :---: | :--- | :--- |
| `vless` | 7 | [txt](sub/protocols/vless.txt) | [base64](sub/protocols/vless_base64.txt) |
| `vmess` | 2 | [txt](sub/protocols/vmess.txt) | [base64](sub/protocols/vmess_base64.txt) |
| `trojan` | 1 | [txt](sub/protocols/trojan.txt) | [base64](sub/protocols/trojan_base64.txt) |
| `reality` | 4 | [txt](sub/protocols/reality.txt) | [base64](sub/protocols/reality_base64.txt) |

| کشور | تعداد | لینک ساده | لینک Base64 |
| :--- | :---: | :--- | :--- |
| 🇺🇸 United States (`US`) | 2 | [txt](sub/countries/US.txt) | [base64](sub/countries/US_base64.txt) |
| 🇦🇹 Austria (`AT`) | 1 | [txt](sub/countries/AT.txt) | [base64](sub/countries/AT_base64.txt) |
| 🇨🇦 Canada (`CA`) | 1 | [txt](sub/countries/CA.txt) | [base64](sub/countries/CA_base64.txt) |
| 🇩🇪 Germany (`DE`) | 1 | [txt](sub/countries/DE.txt) | [base64](sub/countries/DE_base64.txt) |
| 🇩🇰 Denmark (`DK`) | 1 | [txt](sub/countries/DK.txt) | [base64](sub/countries/DK_base64.txt) |
| 🇱🇻 Latvia (`LV`) | 1 | [txt](sub/countries/LV.txt) | [base64](sub/countries/LV_base64.txt) |
| 🇳🇱 Netherlands (`NL`) | 1 | [txt](sub/countries/NL.txt) | [base64](sub/countries/NL_base64.txt) |
| 🇸🇪 Sweden (`SE`) | 1 | [txt](sub/countries/SE.txt) | [base64](sub/countries/SE_base64.txt) |
| 🇸🇬 Singapore (`SG`) | 1 | [txt](sub/countries/SG.txt) | [base64](sub/countries/SG_base64.txt) |

<!-- STATS:END -->

## ⚙️ داشبورد وب و لینک واحد هوشمند

- **GitHub Pages:** از `Settings → Pages` روی `main` / `/docs` فعالش کن → `https://reputedsac.github.io/lanthanum/`
- **Cloudflare Workers (تشخیص خودکار کلاینت با `User-Agent`):**
  ```bash
  cd worker && npx wrangler deploy
  ```
  مرورگر → داشبورد تاریک | Clash / Mihomo → `clash.yaml` | Sing-box → `singbox.json` | سایر کلاینت‌ها → `all_base64.txt`

## 🏃 اجرای لوکال

```bash
pip install -r requirements.txt
python collector.py --no-test   # بدون نیاز به sing-box
python collector.py             # تست کامل با sing-box
```

## Star History

<a href="https://www.star-history.com/?repos=ReputedSac%2Flanthanum&type=timeline&legend=bottom-right">
  <picture>
    <source media="(prefers-color-scheme: dark)" srcset="https://api.star-history.com/chart?repos=ReputedSac/lanthanum&type=timeline&theme=dark&legend=bottom-right" />
    <source media="(prefers-color-scheme: light)" srcset="https://api.star-history.com/chart?repos=ReputedSac/lanthanum&type=timeline&legend=bottom-right" />
    <img alt="Star History Chart" src="https://api.star-history.com/chart?repos=ReputedSac/lanthanum&type=timeline&legend=bottom-right" />
  </picture>
</a>

---

<p align="center">
  Made with ❤️ by <a href="https://github.com/ReputedSac">ReputedSac</a> • Licensed under <a href="LICENSE">MIT</a>
</p>
