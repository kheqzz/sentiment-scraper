#!/usr/bin/env python3
"""
Web UI for Sentiment Scraper Bot
"""

import os
import sys
from flask import Flask, render_template, request, jsonify, send_file
from pathlib import Path
import json
from datetime import datetime

# Add current directory to path
sys.path.append(os.path.dirname(os.path.abspath(__file__)))

from scrapers.x_scraper import XScraper
from scrapers.tiktok_scraper import TikTokScraper
from utils.exporter import Exporter
from utils.helpers import generate_filename

app = Flask(__name__)
app.config['MAX_CONTENT_LENGTH'] = 16 * 1024 * 1024

DATA_DIR = Path('data')
DATA_DIR.mkdir(exist_ok=True)

@app.route('/')
def index():
    return render_template('index.html')

@app.route('/api/scrape', methods=['POST'])
def scrape():
    try:
        data = request.get_json()
        keyword = data.get('keyword', '').strip()
        platform = data.get('platform', 'both')
        max_posts = int(data.get('max_posts', 50))
        include_comments = data.get('include_comments', False)
        
        if not keyword:
            return jsonify({'success': False, 'error': 'Keyword tidak boleh kosong'}), 400
        
        all_data = []
        
        if platform in ['x', 'both']:
            try:
                x_scraper = XScraper(headless=True)
                x_data = x_scraper.search_posts(keyword, max_posts, include_comments)
                all_data.extend(x_data)
            except Exception as e:
                print(f"X scraper error: {e}")
        
        if platform in ['tiktok', 'both']:
            try:
                tiktok_scraper = TikTokScraper(headless=True)
                tiktok_data = tiktok_scraper.search_posts(keyword, max_posts, include_comments)
                all_data.extend(tiktok_data)
            except Exception as e:
                print(f"TikTok scraper error: {e}")
        
        if not all_data:
            return jsonify({'success': False, 'error': 'Tidak ada data yang berhasil dikumpulkan'}), 400
        
        # Export
        exporter = Exporter()
        filename_base = generate_filename(keyword, platform)
        csv_file = f"{filename_base}.csv"
        json_file = f"{filename_base}.json"
        
        exporter.export_csv(all_data, filename=csv_file, platform=platform)
        exporter.export_json(all_data, filename=json_file, platform=platform)
        
        return jsonify({
            'success': True,
            'count': len(all_data),
            'csv_file': csv_file,
            'json_file': json_file,
            'keyword': keyword
        })
        
    except Exception as e:
        return jsonify({'success': False, 'error': str(e)}), 500

@app.route('/download/<filename>')
def download(filename):
    try:
        file_path = DATA_DIR / filename
        if file_path.exists():
            return send_file(file_path, as_attachment=True)
        else:
            return jsonify({'error': 'File tidak ditemukan'}), 404
    except Exception as e:
        return jsonify({'error': str(e)}), 500

if __name__ == '__main__':
    app.run(host='0.0.0.0', port=5000, debug=True)
