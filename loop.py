import subprocess
import time
import os
import sys


def parse_input(raw_input):
    """Parse input format:
      keyword:cookie,keyword2:cookie2
    atau per baris:
      keyword1 cookie1
      keyword2 cookie2
    Cookie opsional; kalau kosong scraping akan berjalan tanpa --storage-state.
    """
    pairs = []
    for item in raw_input.replace("\n", ",").split(","):
        item = item.strip()
        if not item:
            continue
        if ":" in item:
            parts = item.split(":", 1)
        else:
            parts = item.split(None, 1)
        keyword = parts[0].strip()
        cookie = parts[1].strip() if len(parts) > 1 else None
        if keyword:
            pairs.append((keyword, cookie))
    return pairs


def loop(key_words, platform="x", headless=True, min_year=2026,
         max_posts=100, max_comments=2000, extension_dir=None):
    for idx, (param, cookie) in enumerate(key_words, 1):
        print(f"\n[{idx}/{len(key_words)}] keyword='{param}' cookie='{cookie}'")

        if cookie and not os.path.exists(cookie):
            print(f"  [SKIP] File cookie '{cookie}' tidak ditemukan.")
            continue

        cmd = [
            sys.executable, "main.py",
            "--keyword", param,
            "--platform", platform,
            "--comments-only",
            "--min-year", str(min_year),
            "--max-posts", str(max_posts),
            "--max", str(max_comments),
            "--file-name", f"{param.replace(' ', '_')}_{min_year}",
        ]
        if cookie:
            cmd.extend(["--storage-state", cookie])
        if not headless:
            cmd.append("--no-headless")
        if extension_dir:
            cmd.extend(["--extension-dir", extension_dir])

        print(f"  > {' '.join(cmd)}")
        res = subprocess.run(cmd, check=False)
        if res.returncode != 0:
            print(f"  [ERROR] Gagal: {param} (code: {res.returncode})")
            if input("  Lanjut ke keyword berikutnya? (y/n): ").lower() != "y":
                break
        else:
            print(f"  [SUCCESS] Selesai: {param}")
        time.sleep(3)


if __name__ == "__main__":
    print("=== Sentiment Scraper Loop ===")
    print("Step 1: masukkan keyword (pisahkan dengan koma)")
    print("Contoh: prabowo,gibran,caklintol")
    raw_keywords = input("Keywords: ")
    keywords = [k.strip() for k in raw_keywords.split(",") if k.strip()]
    if not keywords:
        print("Tidak ada keyword valid.")
        sys.exit(1)

    print("\nStep 2: masukkan file cookie untuk setiap keyword (kosongkan jika tidak ada)")
    print("Contoh: tiktok_cookie_session.json   <- satu cookie untuk semua keyword")
    print("       : x_session.json,tiktok_session.json  <- posisi-per-posisi")
    print("       (kosong = tanpa session untuk keyword tersebut)")
    print("session yang tersedia", [f for f in os.listdir(".") if f.endswith(".json")])
    raw_cookies = input("Cookies: ")
    cookie_list = [c.strip() or None for c in raw_cookies.split(",")]

    # Jika cuma satu cookie yang diisi, terapkan ke semua keyword
    # Jika lebih dari satu, cocokkan posisi-per-posisi
    non_none_cookies = [c for c in cookie_list if c]
    if len(non_none_cookies) == 1:
        cookies_for_all = non_none_cookies[0]
        key_words = [(kw, cookies_for_all) for kw in keywords]
    else:
        key_words = []
        for idx, kw in enumerate(keywords):
            cookie = cookie_list[idx] if idx < len(cookie_list) else None
            key_words.append((kw, cookie))

    print("\nPasangan yang akan diproses:")
    for kw, ck in key_words:
        print(f"  - {kw} -> cookie: {ck or '(tidak ada)'}")

    platform = input("\nPlatform (x/tiktok/both) [x]: ").strip() or "x"
    try:
        min_year = int(input("Min year [2026]: ").strip() or "2026")
    except ValueError:
        min_year = 2026
    try:
        max_posts = int(input("Max posts sumber [100]: ").strip() or "100")
    except ValueError:
        max_posts = 100
    try:
        max_comments = int(input("Target komentar [2000]: ").strip() or "2000")
    except ValueError:
        max_comments = 2000
    headless = input("Headless? (y/n) [y]: ").strip().lower() != "n"
    extension_dir = input("Extension dir (kosongkan jika tidak ada): ").strip() or None

    loop(key_words, platform=platform, headless=headless, min_year=min_year,
         max_posts=max_posts, max_comments=max_comments,
         extension_dir=extension_dir)
