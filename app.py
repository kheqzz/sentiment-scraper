#!/usr/bin/env python3
"""
Web UI for Sentiment Scraper Bot
"""
import os
import sys
import json
import glob
import tempfile
import zipfile
import shutil
from pathlib import Path
from flask import Flask, render_template, request, jsonify, send_file

sys.path.append(os.path.dirname(os.path.abspath(__file__)))

from scrapers.x_scraper import XScraper
from scrapers.tiktok_scraper import TikTokScraper
from utils.exporter import Exporter
from utils.helpers import generate_filename, item_key

app = Flask(__name__)
app.config['MAX_CONTENT_LENGTH'] = 16 * 1024 * 1024

DATA_DIR = Path('data')
DATA_DIR.mkdir(exist_ok=True)


def save_session(cookies_text):
    """Convert pasted Cookie-Editor JSON into a temp storage_state file."""
    if not cookies_text:
        return os.environ.get('STORAGE_STATE')
    try:
        src = json.loads(cookies_text)
    except Exception:
        return os.environ.get('STORAGE_STATE')
    cookies_in = src.get('cookies', src) if isinstance(src, dict) else src
    out = []
    for c in cookies_in:
        out.append({
            'name': c.get('name'),
            'value': c.get('value'),
            'domain': c.get('domain'),
            'path': c.get('path', '/'),
            'expires': c.get('expirationDate', c.get('expires', -1)),
            'httpOnly': c.get('httpOnly', False),
            'secure': c.get('secure', False),
            'sameSite': {'no_restriction': 'None', 'lax': 'Lax', 'strict': 'Strict'}.get(
                str(c.get('sameSite', 'lax')).lower(), 'Lax'),
        })
    fd, path = tempfile.mkstemp(suffix='.json')
    with os.fdopen(fd, 'w') as f:
        json.dump({'cookies': out, 'origins': []}, f)
    return path


def extract_extension(upload):
    """Extract an uploaded extension zip to a temp dir (session-only)."""
    if not upload or not upload.filename:
        return os.environ.get('EXTENSION_DIR')
    try:
        fd, path = tempfile.mkstemp(suffix='.zip')
        os.close(fd)
        upload.save(path)
        extract_dir = tempfile.mkdtemp(prefix='ext_')
        with zipfile.ZipFile(path, 'r') as z:
            z.extractall(extract_dir)
        os.remove(path)
        return extract_dir
    except Exception:
        return os.environ.get('EXTENSION_DIR')


@app.route('/')
def index():
    return render_template('index.html')


@app.route('/api/scrape', methods=['POST'])
def scrape():
    ext_dir = None
    try:
        # Support both multipart (file upload) and JSON
        if request.content_type and 'multipart' in request.content_type:
            form = request.form
            files = request.files
        else:
            form = request.get_json() or {}
            files = {}

        keyword = (form.get('keyword') or '').strip()
        platform = form.get('platform', 'both')
        max_posts = int(form.get('max_posts', 50) or 50)
        include_comments = form.get('include_comments') in (True, 'on', 'true', '1')
        comments_only = form.get('comments_only') in (True, 'on', 'true', '1')
        source_posts = int(form.get('source_posts', 20) or 20)
        file_name = (form.get('file_name') or '').strip()
        url = (form.get('url') or '').strip()
        try:
            min_year = int(form.get('min_year', 0) or 0) or None
        except (TypeError, ValueError):
            min_year = None

        tiktok_state = save_session(form.get('tiktok_cookies', '') or '')
        x_state = save_session(form.get('x_cookies', '') or '')

        ext_dir = extract_extension(files.get('extension_zip'))

        headless = True
        resume = form.get('resume') in (True, 'on', 'true', '1')

        all_data = []

        if url:
            if 'tiktok' in platform:
                start_cursor = 0
                if resume:
                    sc_path = str(DATA_DIR / 'tiktok_comments.cursor')
                    if os.path.exists(sc_path):
                        try:
                            start_cursor = int(open(sc_path).read().strip())
                        except Exception:
                            start_cursor = 0
                ts = TikTokScraper(headless=headless, storage_state=tiktok_state, extension_dir=ext_dir, min_year=min_year)
                new_items = ts.scrape_comments(url, max_posts, start_cursor=start_cursor)
                all_data.extend(new_items)
                # write sidecar cursor (always)
                if new_items and hasattr(ts, 'last_cursor'):
                    sc_path = str(DATA_DIR / 'tiktok_comments.cursor')
                    try:
                        with open(sc_path, 'w') as f:
                            f.write(str(ts.last_cursor))
                    except Exception:
                        pass
            if platform == 'x':
                xs = XScraper(headless=headless, storage_state=x_state, extension_dir=ext_dir, min_year=min_year)
                all_data.extend(xs.scrape_comments(url, max_posts))
        else:
            if not keyword:
                return jsonify({'success': False, 'error': 'Keyword atau URL wajib diisi'}), 400
            if platform in ['x', 'both']:
                try:
                    xs = XScraper(headless=headless, storage_state=x_state, extension_dir=ext_dir, min_year=min_year)
                    if comments_only:
                        all_data.extend(xs.search_comments(keyword, max_posts, source_posts))
                    else:
                        all_data.extend(xs.search_posts(keyword, max_posts, include_comments))
                except Exception as e:
                    print(f"X scraper error: {e}")
            if platform in ['tiktok', 'both']:
                try:
                    ts = TikTokScraper(headless=headless, storage_state=tiktok_state, extension_dir=ext_dir, min_year=min_year)
                    if comments_only:
                        all_data.extend(ts.search_comments(keyword, max_posts, source_posts))
                    else:
                        all_data.extend(ts.search_posts(keyword, max_posts, include_comments))
                except Exception as e:
                    print(f"TikTok scraper error: {e}")

        if not all_data:
            return jsonify({'success': False, 'error': 'Tidak ada data yang berhasil dikumpulkan'}), 400

        # Resume: merge with previous data (skip duplicates)
        candidates = []
        latest = None
        if resume:
            import json
            import glob as _glob
            if file_name:
                # --file-name eksplisit: lanjut ke file itu
                explicit = DATA_DIR / f'{file_name}.json'
                candidates = [str(explicit)] if explicit.exists() else []
            else:
                safe_kw = (keyword or 'comments').replace(' ', '_')
                candidates = [f for f in _glob.glob(str(DATA_DIR / f'{platform}_*.json')) if safe_kw.split('_')[0].lower() in f.lower()]
                # fallback: any platform file
                if not candidates:
                    candidates = _glob.glob(str(DATA_DIR / f'{platform}_*.json'))
            if candidates:
                latest = max(candidates, key=os.path.getmtime)
                try:
                    with open(latest, encoding='utf-8') as f:
                        prev = json.load(f)
                    if isinstance(prev, list):
                        existing_texts = {item_key(p) for p in prev}
                        new_items = [d for d in all_data if item_key(d) not in existing_texts]
                        all_data = prev + new_items
                except Exception:
                    pass

        exporter = Exporter()
        filename_base = file_name or generate_filename(keyword or 'comments', platform)
        csv_file = f"{filename_base}.csv"
        json_file = f"{filename_base}.json"
        # In resume mode, overwrite the latest file instead of creating a new one
        if resume and candidates:
            latest_name = Path(latest).name
            json_file = latest_name
            csv_file = latest_name.replace('.json', '.csv')
        exporter.export_csv(all_data, filename=csv_file, platform=platform)
        exporter.export_json(all_data, filename=json_file, platform=platform)

        return jsonify({
            'success': True,
            'count': len(all_data),
            'csv_file': csv_file,
            'json_file': json_file,
            'keyword': keyword or url,
        })
    except Exception as e:
        return jsonify({'success': False, 'error': str(e)}), 500
    finally:
        # Clean up extracted extension dir (session-only)
        if ext_dir and os.path.isdir(ext_dir) and ext_dir.startswith(tempfile.gettempdir()):
            shutil.rmtree(ext_dir, ignore_errors=True)


@app.route('/api/files')
def list_files():
    files = []
    for p in sorted(DATA_DIR.iterdir(), key=lambda x: x.stat().st_mtime, reverse=True):
        if p.is_file():
            files.append({
                'name': p.name,
                'size': p.stat().st_size,
                'modified': p.stat().st_mtime,
            })
    return jsonify({'files': files})
@app.route('/download/<filename>')
def download(filename):
    try:
        file_path = DATA_DIR / filename
        if file_path.exists():
            return send_file(file_path, as_attachment=True)
        return jsonify({'error': 'File tidak ditemukan'}), 404
    except Exception as e:
        return jsonify({'error': str(e)}), 500


if __name__ == '__main__':
    app.run(host='0.0.0.0', port=5000, debug=True)
