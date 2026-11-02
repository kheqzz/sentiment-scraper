# Sentiment Scraper Bot

Scraper bot sederhana untuk riset analisis sentimen. Bisa scraping publik dari **X (Twitter)** dan **TikTok** berdasarkan keyword/tema, lalu export jadi **CSV** atau **JSON**.

## Fitur

- Scrape postingan publik dari X dan TikTok
- Filter berdasarkan keyword/tema
- Ambil komentar (opsional, eksperimental)
- Scrape komentar dari 1 URL video/tweet langsung
- Export ke CSV & JSON
- CLI sederhana + Web UI
- Anti-captcha via extension NopeCHA (opsional)
- Session cookies untuk menghindari blokir

## Instalasi

```bash
cd sentiment-scraper
python3 -m venv venv
source venv/bin/activate
pip install -r requirements.txt
playwright install chromium
```

## (Opsional) Extension anti-captcha NopeCHA

1. Download `chromium_automation.zip` dari release NopeCHA.
2. Extract ke folder, mis. `/home/keq/Downloads/chromium_automation`.
3. Isi API key di `manifest.json` (kosongkan = free tier 100 req/hari).

## Login session

**TikTok:**

```bash
python main.py --save-session tiktok --storage-state tiktok_session.json --extension-dir /home/keq/Downloads/chromium_automation --no-headless
```

**X (Twitter):** X memblokir login otomatis. Export cookies dari Chrome:

1. Login ke x.com di Chrome biasa.
2. Pakai extension "Cookie-Editor" → Export → JSON → simpan `x_cookies.json`.
3. Konversi:

```bash
python main.py --convert-cookies x_cookies.json --storage-state x_session.json
```

## Scraping (keyword search)

```bash
# TikTok
python main.py --keyword "prabowo dicuekin" --platform tiktok --max 30 --storage-state tiktok_session.json

# X
python main.py --keyword "prabowo dicuekin" --platform x --max 30 --storage-state x_session.json

# Keduanya + komentar
python main.py --keyword "prabowo dicuekin" --platform both --max 30 --storage-state tiktok_session.json --include-comments

# Dengan extension anti-captcha
python main.py --keyword "prabowo dicuekin" --platform tiktok --max 30 --storage-state tiktok_session.json --extension-dir /home/keq/Downloads/chromium_automation

# Resume
 python main.py --platform tiktok --url "https://www.tiktok.com/@user/video/123" --max 50 --storage-state tiktok_session.json --resume
```

## Scrape komentar dari 1 URL

```bash
# TikTok
python main.py --platform tiktok --url "https://www.tiktok.com/@user/video/123" --max 50 --storage-state tiktok_session.json

# X
python main.py --platform x --url "https://x.com/user/status/123" --max 50 --storage-state x_session.json
```

Opsi:

- `--keyword` / `-k` : keyword/tema
- `--platform` / `-p` : `x`, `tiktok`, `both`
- `--max` / `-m` : jumlah post/komentar (default 100)
- `--include-comments` : ambil komentar saat search (eksperimental)
- `--storage-state` : path file session cookies
- `--extension-dir` : folder extension unpacked (NopeCHA)
- `--output` / `-o` : nama file custom
- `--headless` / `--no-headless` : mode browser
- `--save-session` : buka browser untuk login manual
- `--convert-cookies` : konversi export Cookie-Editor ke storage_state
- `--url` : URL video/tweet untuk scrape komentar langsung

## Web UI

```bash
STORAGE_STATE=tiktok_session.json EXTENSION_DIR=/home/keq/Downloads/chromium_automation python app.py
```

Buka `http://localhost:5000`

## Output

File tersimpan di folder `data/`:

- `x_<keyword>_<timestamp>.csv` / `.json`
- `tiktok_<keyword>_<timestamp>.csv` / `.json`
- `comments_<timestamp>.csv` / `.json` (mode --url)

## Catatan

- Hanya scraping data publik.
- X dan TikTok bisa mengubah struktur HTML sewaktu-waktu sehingga scraper perlu disesuaikan.
- Untuk penelitian, gunakan jumlah postingan yang wajar dan hormati terms of service platform.
