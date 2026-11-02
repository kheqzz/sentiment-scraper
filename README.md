# Sentiment Scraper Bot

Scraper bot sederhana untuk riset analisis sentimen. Bisa scraping publik dari **X (Twitter)** dan **TikTok** berdasarkan keyword/tema, lalu export jadi **CSV** atau **JSON**.

## Fitur

- ✅ Scrape postingan publik dari X dan TikTok
- ✅ Filter berdasarkan keyword/tema
- ✅ Ambil komentar (opsional)
- ✅ Export ke CSV & JSON
- ✅ CLI sederhana, mudah dipakai
- ✅ Data siap untuk olah sendiri

## Instalasi

```bash
# Clone atau extract project
cd sentiment-scraper-bot

# Buat virtual environment
python3 -m venv venv
source venv/bin/activate  # Linux/Mac
# atau
venv\Scripts\activate  # Windows

# Install dependencies
pip install -r requirements.txt

# Install browser untuk Playwright
playwright install chromium
```

## Cara Pakai

### Tes dengan tema "prabowo dicuekin"

```bash
# Scrape dari X saja
python main.py --keyword "prabowo dicuekin" --platform x --max 30

# Scrape dari TikTok saja
python main.py --keyword "prabowo dicuekin" --platform tiktok --max 30

# Scrape kedua platform sekaligus
python main.py --keyword "prabowo dicuekin" --platform both --max 50

# Lihat browser saat scraping (tidak headless)
python main.py --keyword "prabowo dicuekin" --platform x --max 20 --no-headless
```

### Opsi lain

- `--keyword` / `-k` : Keyword/tema yang dicari
- `--platform` / `-p` : `x`, `tiktok`, atau `both` (default: both)
- `--max` / `-m` : Jumlah maksimal postingan per platform (default: 100)
- `--include-comments` : Ambil komentar (opsional)
- `--no-headless` : Tampilkan browser saat scraping
- `--output` / `-o` : Nama file custom

## Output

File hasil scraping akan tersimpan di folder `data/`:

- `x_prabowo_dicuekin_YYYYMMDD_HHMMSS.csv`
- `x_prabowo_dicuekin_YYYYMMDD_HHMMSS.json`
- `tiktok_prabowo_dicuekin_YYYYMMDD_HHMMSS.csv`
- `tiktok_prabowo_dicuekin_YYYYMMDD_HHMMSS.json`

## Catatan

- Hanya scraping data **publik**. Bot ini tidak login atau mengambil data privat.
- X dan TikTok bisa mengubah struktur HTML sewaktu-waktu sehingga scraper perlu disesuaian.
- Untuk penelitian, disarankan menggunakan jumlah postingan yang wajar dan menghormati terms of service platform.
- Browser akan berjalan dengan resource terbatas agar aman di VM/laptop dengan spek terbatas.
