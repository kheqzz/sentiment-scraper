#!/bin/bash
# Quick test script for "prabowo dicuekin" theme
cd "$(dirname "$0")"
source venv/bin/activate 2>/dev/null || python3 -m venv venv && source venv/bin/activate
pip install -q -r requirements.txt
playwright install chromium --with-deps 2>/dev/null || playwright install chromium
python main.py --keyword "prabowo dicuekin" --platform both --max 30 --no-headless
