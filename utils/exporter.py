import csv
import json
import os
from datetime import datetime
from pathlib import Path

class Exporter:
    def __init__(self, output_dir="data"):
        self.output_dir = Path(output_dir)
        self.output_dir.mkdir(parents=True, exist_ok=True)
        
    def export_csv(self, data, filename=None, platform="all"):
        """Export data to CSV format"""
        if not data:
            print("[WARNING] No data to export")
            return None
        
        if filename is None:
            timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
            filename = f"scraped_{platform}_{timestamp}.csv"
        
        filepath = self.output_dir / filename
        
        # Get all unique keys
        all_keys = set()
        for item in data:
            all_keys.update(item.keys())
        
        fieldnames = sorted(list(all_keys))
        
        with open(filepath, 'w', newline='', encoding='utf-8-sig') as csvfile:
            writer = csv.DictWriter(csvfile, fieldnames=fieldnames)
            writer.writeheader()
            for item in data:
                writer.writerow(item)
        
        print(f"[SUCCESS] Data exported to {filepath} ({len(data)} rows)")
        return filepath
    
    def export_json(self, data, filename=None, platform="all"):
        """Export data to JSON format"""
        if not data:
            print("[WARNING] No data to export")
            return None
        
        if filename is None:
            timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
            filename = f"scraped_{platform}_{timestamp}.json"
        
        filepath = self.output_dir / filename
        
        with open(filepath, 'w', encoding='utf-8') as jsonfile:
            json.dump(data, jsonfile, ensure_ascii=False, indent=2)
        
        print(f"[SUCCESS] Data exported to {filepath} ({len(data)} rows)")
        return filepath
