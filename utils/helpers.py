import random
import time
from datetime import datetime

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
