# V2Ray / Sing-box Config Collector 🚀

جمع‌آوری خودکار، حذف تکراری‌ها، تست اتصال واقعی با **Sing-box**، تشخیص کشور خروجی، **تست در دسترس بودن Gemini** و تولید لینک‌های Subscription در فرمت‌های مختلف به‌صورت ساعتی با GitHub Actions.

## ✨ امکانات

- **منابع متنوع:** کانال‌های عمومی تلگرام (`t.me/s/...`) + لینک‌های Subscription و ریپوهای گیتهاب دیگر
- **پروتکل‌های پشتیبانی‌شده:** `VLESS` (و `Reality`)، `VMess`، `Trojan`، `Shadowsocks (SS)`، `Hysteria2 / hy2`، `TUIC`، `WireGuard`
- **تست واقعی اتصال و پینگ:** با هسته `sing-box` به‌صورت دسته‌ای (batch) و همزمان
- **تشخیص کشور خروجی:** با `cloudflare.com/cdn-cgi/trace` و نام‌گذاری با پرچم کشور
- **سقف تعداد سرورها (سبک برای کلاینت):** در خروجی نهایی حداکثر **۱۰ سرور** برتر قرار می‌گیرد (`max_export_servers: 10`)
- **سرور مخصوص یوتیوب بدون تبلیغ (`YT-AdFree`):** یک جایگاه برای بهترین سرور از کشورهای بدون تبلیغات یوتیوب (`AL`، `MD`، `MM`، `KH`، `RU`) رزرو می‌شود
- **تست Gemini:** بررسی کشور خروجی (حذف کشورهای تحریم‌شده مثل `IR`, `RU`, `CN`, `HK` و ...) + بررسی کامل HTML پاسخ `https://gemini.google.com/app` و جداسازی نودهای سازگار با Gemini
- **خروجی‌های آماده:**
  - `sub/all.txt` و `sub/all_base64.txt` — همه کانفیگ‌های سالم
  - `sub/gemini.txt` و `sub/gemini_base64.txt` — فقط کانفیگ‌های سازگار با Gemini
  - `sub/protocols/*.txt` و `*_base64.txt` — تفکیک‌شده بر اساس پروتکل (`vless`, `reality`, `vmess`, `trojan`, `ss`, `hysteria2`, `tuic`, `wireguard`)
  - `sub/countries/*.txt` و `*_base64.txt` — تفکیک‌شده بر اساس کشور
  - `sub/singbox.json` و `sub/singbox_gemini.json` — خروجی آماده برای **Sing-box**
  - `sub/clash.yaml` و `sub/clash_gemini.yaml` — خروجی آماده برای **Clash / Mihomo**
- **بروزرسانی خودکار:** هر ۱ ساعت از طریق GitHub Actions

## 📊 آمار آخرین آپدیت

<!-- STATS:START -->
- **آخرین آپدیت (Last Updated):** `2026-12-26 12:52 UTC`
- **تعداد کل کانفیگ‌های سالم:** `10`
- **کانفیگ‌های سازگار با Gemini:** `9`
- **تست اتصال (Sing-box):** `فعال`

| پروتکل | تعداد | لینک ساده | لینک Base64 |
| :--- | :---: | :--- | :--- |
| `vless` | 1 | [txt](sub/protocols/vless.txt) | [base64](sub/protocols/vless_base64.txt) |
| `vmess` | 7 | [txt](sub/protocols/vmess.txt) | [base64](sub/protocols/vmess_base64.txt) |
| `ss` | 2 | [txt](sub/protocols/ss.txt) | [base64](sub/protocols/ss_base64.txt) |
| `reality` | 1 | [txt](sub/protocols/reality.txt) | [base64](sub/protocols/reality_base64.txt) |

| کشور | تعداد | لینک ساده | لینک Base64 |
| :--- | :---: | :--- | :--- |
| 🇺🇸 United States (`US`) | 6 | [txt](sub/countries/US.txt) | [base64](sub/countries/US_base64.txt) |
| 🇨🇦 Canada (`CA`) | 3 | [txt](sub/countries/CA.txt) | [base64](sub/countries/CA_base64.txt) |
| 🇬🇧 United Kingdom (`GB`) | 1 | [txt](sub/countries/GB.txt) | [base64](sub/countries/GB_base64.txt) |

<!-- STATS:END -->

## ⚙️ تنظیمات و منابع

برای اضافه یا حذف کردن کانال‌های تلگرام و لینک‌های سابسکریپشن، فایل [`sources.json`](sources.json) را ویرایش کنید:

- `telegram_channels`: آیدی کانال‌های عمومی تلگرام (بدون `@`)
- `subscription_urls`: لینک‌های مستقیم ساب (Plain یا Base64)
- `settings.max_configs_to_test`: حداکثر تعداد کانفیگ برای تست در هر اجرا (پیش‌فرض: `400`)
- `settings.max_latency_ms`: حداکثر پینگ مجاز به میلی‌ثانیه (پیش‌فرض: `2500`)
- `settings.gemini_test`: فعال/غیرفعال کردن تست Gemini (`true`/`false`)
- `settings.tag_prefix`: برچسب دلخواه در انتهای نام کانفیگ‌ها

## 🏃 اجرا روی سیستم خودتان

```bash
pip install -r requirements.txt

# اجرای بدون تست اتصال (فقط جمع‌آوری و تفکیک)
python collector.py --no-test

# اجرای کامل (نیاز به نصب sing-box دارد)
python collector.py
```

## 🔧 راه‌اندازی روی GitHub

1. این ریپو را روی گیتهاب خود Push کنید.
2. از تب **Settings → Actions → General** گزینه **Read and write permissions** را فعال کنید.
3. از تب **Actions** روی `Update Subscriptions` کلیک کرده و **Run workflow** را بزنید تا اولین خروجی ساخته شود.
4. از طریق لینک‌های `raw.githubusercontent.com/<USER>/<REPO>/main/sub/...` در کلاینت خود استفاده کنید.

> **نکته:** در `sources.json` می‌توانید نام `github_raw_base` و `tag_prefix` را به دلخواه خود تنظیم کنید.
