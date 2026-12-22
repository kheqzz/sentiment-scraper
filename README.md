# Sentiment Scraper Bot

Scraper bot sederhana untuk riset analisis sentimen. Bisa scraping publik dari **X (Twitter)** dan **TikTok** berdasarkan keyword/tema, lalu export jadi **CSV** atau **JSON**.
## Note
Web UI not updated yet use cli instead

## How To Use
1. Cookie editor extension (get the current session)
2. extract from cookie editor exported files (.json) using command --convert-cookies
3. start scraping use main.py to single keyword or loop.py to multiple keyword 

## Known issues
- when using tiktok scrape need manual approval (detected as bot)
## Fitur

- Scrape postingan publik dari X dan TikTok
- Filter berdasarkan keyword/tema
- Ambil komentar saat search (opsional, eksperimental)
- **Mode komentar saja** (`--comments-only`): cari post dari keyword, lalu panen komentarnya sampai target (mis. 1000-3000 baris)
- Scrape komentar dari 1 URL video/tweet langsung
- Export ke CSV & JSON dengan nama file custom (`--file-name`)
- Resume: lanjut scrape tanpa duplikat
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

X butuh session login untuk melihat reply, jadi selalu sertakan `--storage-state x_session.json` saat scraping komentar X.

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
```

Di mode ini `--max` = jumlah **post**.

## Scrape komentar saja (--comments-only)

Cari post/video dari keyword, lalu ambil **komentarnya** sampai jumlah target. Cocok untuk
dataset sentimen yang butuh 1000-3000 baris: thread sumbernya sedikit tapi reply-nya banyak,
dan komentar biasanya lebih pendek-pendek sehingga lebih ringan untuk labeling.

```bash
# X: target 2000 komentar dari 15 thread
python main.py --keyword "prabowo dicuekin" --platform x \
  --comments-only --max 2000 --max-posts 15 \
  --storage-state x_session.json --file-name komentar_x_prabowo

# TikTok: target 3000 komentar dari 20 video
python main.py --keyword "prabowo dicuekin" --platform tiktok \
  --comments-only --max 3000 --max-posts 20 \
  --file-name komentar_tiktok_prabowo

# Target 3000 + lanjutkan ke file yang sama besoknya
python main.py --keyword "prabowo dicuekin" --platform x \
  --comments-only --max 3000 --max-posts 25 \
  --storage-state x_session.json --file-name komentar_x_prabowo --resume
```

Cara kerja:

1. Cari post sumber dari keyword (X: tab **Populer**, fallback tab **Terbaru**; TikTok: hasil search video).
2. X: post diurutkan dari yang reply-nya paling banyak → target besar lebih cepat tercapai.
3. Buka tiap thread/video, lalu ambil komentar sampai `--max` tercapai atau semua post sumber habis.
4. X: klik tombol “Show more replies” / “Show additional replies”, scroll bertahap supaya tidak ada komentar terlewat, dan retry kalau X mengembalikan halaman kosong.

Opsi:

- `--comments-only` : target `--max` = jumlah **komentar** (bukan post)
- `--max-posts` : jumlah post/video sumber yang dicari dulu (default 20)
- `--file-name` : nama file output tanpa ekstensi (mis. `komentar_x_prabowo`)

Kolom hasil:

| Platform | Kolom |
|---|---|
| X | `platform`, `keyword`, `post_url`, `post_username`, `post_text`, `reply_id`, `reply_url`, `username`, `display_name`, `text`, `reply_time`, `likes`, `scraped_at` |
| TikTok | `platform`, `keyword`, `video_url`, `comment_id`, `username`, `nickname`, `text`, `likes`, `reply_count`, `comment_time`, `scraped_at` |

Dedupe memakai ID komentar (`reply_id` / `comment_id`), jadi komentar dengan teks sama dari
user berbeda tetap tersimpan. Kalau tidak ada ID, dipakai URL komentar, terakhir teks.

Catatan kecepatan & rate limit:

- Target 1000-3000 komentar bisa makan puluhan menit karena browser harus scroll tiap thread.
- X kadang membalas dengan timeline kosong kalau terlalu sering search. Scraper otomatis retry 3x;
  kalau masih kosong, tunggu 10-15 menit atau pakai `--no-headless` untuk cek manual.
- Kalau reply tidak termuat sama sekali, biasanya session X kadaluarsa → export cookies ulang.

## Scrape komentar dari 1 URL

```bash
# TikTok
python main.py --platform tiktok --url "https://www.tiktok.com/@user/video/123" --max 50 --storage-state tiktok_session.json

# X
python main.py --platform x --url "https://x.com/user/status/123" --max 50 --storage-state x_session.json

# Simpan dengan nama sendiri
python main.py --platform x --url "https://x.com/user/status/123" --max 500 --file-name komentar_thread_ini
```

## Resume

`--resume` melanjutkan hasil sebelumnya tanpa duplikat:

- Tanpa `--file-name` : merge ke file `data/<platform>_*.json` terbaru.
- Dengan `--file-name` : merge ke `data/<file-name>.json` (kalau sudah ada), lalu timpa file itu.

Dedupe memakai `comment_id` / `reply_id` → `reply_url` / `comment_url` / `url` → `text`.

## Daftar opsi

- `--keyword` / `-k` : keyword/tema
- `--platform` / `-p` : `x`, `tiktok`, `both`
- `--max` / `-m` : jumlah post **atau** jumlah komentar saat `--comments-only` (default 100)
- `--include-comments` : ambil komentar saat search (eksperimental)
- `--comments-only` : cari post dari keyword lalu ambil komentarnya saja sampai `--max`
- `--max-posts` : jumlah post/video sumber pada `--comments-only` (default 20)
- `--min-year` : hanya simpan post/komentar dari tahun ini ke atas, mis. `--min-year 2024`. Waktu tidak diketahui (mis. teks relatif "15 Nov") tetap disimpan.
- `--file-name` : nama file output tanpa ekstensi
- `--output` / `-o` : alias lama untuk nama file custom
- `--storage-state` : path file session cookies
- `--extension-dir` : folder extension unpacked (NopeCHA)
- `--headless` / `--no-headless` : mode browser
- `--save-session` : buka browser untuk login manual
- `--convert-cookies` : konversi export Cookie-Editor ke storage_state
- `--url` : URL video/tweet untuk scrape komentar langsung
- `--resume` : lanjut scrape sebelumnya tanpa duplikat

## Web UI

```bash
STORAGE_STATE=tiktok_session.json EXTENSION_DIR=/home/keq/Downloads/chromium_automation python app.py
```

Buka `http://localhost:5000`

Field di form:

- **Jumlah Post / Target Komentar** : isi 1000-3000 kalau memakai mode komentar saja
- **Jumlah Post Sumber** : berapa thread/video yang dicari dulu
- **Nama File** : nama file output (opsional)
- **Komentar saja** : centang untuk mode `--comments-only`
- **Ambil komentar saat search** : mode lama (maks 30 komentar per post)
- Cookies X/TikTok bisa di-paste langsung (JSON Cookie-Editor), tidak perlu file session

## Output

File tersimpan di folder `data/`:

- `x_<keyword>_<timestamp>.csv` / `.json` (mode post)
- `x_<keyword>_comments_<timestamp>.csv` / `.json` (mode komentar saja)
- `tiktok_<keyword>_<timestamp>.csv` / `.json`
- `comments_<platform>_<timestamp>.csv` / `.json` (mode `--url`)
- `data/<file-name>.csv` / `.json` kalau memakai `--file-name`

## Catatan

- Hanya scraping data publik.
- X dan TikTok bisa mengubah struktur HTML sewaktu-waktu sehingga scraper perlu disesuaikan.
- Untuk penelitian, gunakan jumlah postingan yang wajar dan hormati terms of service platform.
