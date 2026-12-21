import random
import re
import time
from datetime import datetime

def parse_year(value):
    """Ambil tahun dari berbagai format waktu hasil scraping.

    Mendukung: ISO datetime ('2026-11-20T05:24:14'), epoch detik (int/str
    9-13 digit, dari API TikTok), atau teks yang memuat tahun ('Nov 15, 2024').

    Format relatif X seperti '15 Nov' / '2 jam' tidak memuat tahun ->
    return None (dianggap baru, tidak difilter).
    """
    if value in (None, ''):
        return None
    if isinstance(value, (int, float)):
        # int kecil (4 digit) kemungkinan sudah berupa tahun, bukan epoch
        if 1900 <= value <= 2199:
            return int(value)
        try:
            return datetime.fromtimestamp(value).year
        except Exception:
            return None
    s = str(value).strip()
    if re.fullmatch(r'\d{9,13}', s):
        try:
            return datetime.fromtimestamp(int(s[:10])).year
        except Exception:
            return None
    m = re.search(r'\b(19\d{2}|20\d{2})\b', s)
    if m:
        return int(m.group(1))
    iso = re.match(r'(\d{4})-\d{2}-\d{2}', s)
    if iso:
        return int(iso.group(1))
    return None

def meets_min_year(value, min_year):
    """True kalau item boleh disimpan (tahun None = tidak diketahui, lolos)."""
    if not min_year:
        return True
    year = parse_year(value)
    return year is None or year >= min_year

def random_delay(min_sec=2, max_sec=5):
    """Random delay between requests to avoid rate limiting"""
    delay = random.uniform(min_sec, max_sec)
    time.sleep(delay)
    return delay

def clean_text(text):
    """Clean text from extra whitespace and newlines"""
    if not text:
        return ""
    # Remove extra whitespace
    text = ' '.join(text.split())
    return text.strip()

def item_key(item):
    """Kunci unik untuk dedupe saat --resume (komentar/postingan)."""
    for k in ('comment_id', 'reply_id'):
        if item.get(k):
            return f"{k}:{item[k]}"
    for k in ('reply_url', 'comment_url', 'url'):
        if item.get(k):
            return f"{k}:{item[k]}"
    return 'text:' + str(item.get('text', ''))


def generate_filename(keyword, platform):
    """Generate filename for exported data"""
    # Sanitize keyword for filename
    safe_keyword = "".join(c for c in keyword if c.isalnum() or c in (' ', '-', '_')).rstrip()
    safe_keyword = safe_keyword.replace(' ', '_')
    timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    return f"{platform}_{safe_keyword}_{timestamp}"

def print_progress(current, total, platform):
    """Print progress indicator"""
    percent = (current / total) * 100 if total > 0 else 0
    print(f"[{platform.upper()}] Progress: {current}/{total} ({percent:.1f}%)")
