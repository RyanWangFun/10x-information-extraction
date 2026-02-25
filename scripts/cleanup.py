#!/usr/bin/env python3
"""
Cleanup Script for Article Lifecycle Management
Scans rssinbox directory and permanently deletes files marked with delete: true
"""

import os
import sys
import re
import json
import argparse
from datetime import datetime

# Add project root to path
PROJECT_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, PROJECT_ROOT)


def setup_logging():
    """Setup simple file logging."""
    log_dir = os.path.join(PROJECT_ROOT, 'logs')
    os.makedirs(log_dir, exist_ok=True)
    log_file = os.path.join(log_dir, 'cleanup.log')
    return log_file


def log(message: str, log_file: str):
    """Write log message with timestamp."""
    timestamp = datetime.now().strftime('%Y-%m-%d %H:%M:%S')
    log_line = f"[{timestamp}] {message}\n"
    print(log_line.strip())
    with open(log_file, 'a', encoding='utf-8') as f:
        f.write(log_line)


def parse_frontmatter(filepath: str) -> dict:
    """
    Parse YAML frontmatter from a markdown file.
    Returns empty dict if parsing fails.
    """
    try:
        with open(filepath, 'r', encoding='utf-8') as f:
            content = f.read()
        
        # Check for frontmatter delimiters
        if not content.startswith('---'):
            return {}
        
        # Find the closing delimiter
        end_match = re.search(r'\n---\s*\n', content[3:])
        if not end_match:
            return {}
        
        frontmatter_str = content[3:end_match.start() + 3]
        
        # Simple YAML parsing for the fields we care about
        result = {}
        for line in frontmatter_str.split('\n'):
            line = line.strip()
            if line.startswith('delete:'):
                value = line.split(':', 1)[1].strip().lower()
                result['delete'] = value in ('true', 'yes', '1')
            elif line.startswith('save:'):
                value = line.split(':', 1)[1].strip().lower()
                result['save'] = value in ('true', 'yes', '1')
        
        return result
    except Exception as e:
        return {}


def get_rssinbox_path() -> str:
    """Get rssinbox path from settings.json."""
    settings_path = os.path.join(PROJECT_ROOT, 'config', 'settings.json')
    try:
        with open(settings_path, 'r', encoding='utf-8') as f:
            settings = json.load(f)
        return settings.get('obsidian_vault_path', 'os.environ.get('OBSIDIAN_VAULT_PATH', './output/rssinbox')')
    except Exception:
        return 'os.environ.get('OBSIDIAN_VAULT_PATH', './output/rssinbox')'


def cleanup(dry_run: bool = False):
    """
    Main cleanup function.
    Scans rssinbox and deletes files marked with delete: true
    """
    log_file = setup_logging()
    rssinbox_path = get_rssinbox_path()
    
    log(f"Starting cleanup scan: {rssinbox_path}", log_file)
    log(f"Mode: {'DRY-RUN' if dry_run else 'LIVE'}", log_file)
    
    if not os.path.exists(rssinbox_path):
        log(f"ERROR: rssinbox path does not exist: {rssinbox_path}", log_file)
        return
    
    deleted_count = 0
    scanned_count = 0
    
    for filename in os.listdir(rssinbox_path):
        if not filename.endswith('.md'):
            continue
        
        filepath = os.path.join(rssinbox_path, filename)
        if not os.path.isfile(filepath):
            continue
        
        scanned_count += 1
        frontmatter = parse_frontmatter(filepath)
        
        if frontmatter.get('delete', False):
            if dry_run:
                log(f"[DRY-RUN] Would delete: {filename}", log_file)
            else:
                try:
                    os.remove(filepath)
                    log(f"Deleted: {filename}", log_file)
                    deleted_count += 1
                except Exception as e:
                    log(f"ERROR deleting {filename}: {e}", log_file)
    
    log(f"Cleanup complete. Scanned: {scanned_count}, Deleted: {deleted_count}", log_file)


def main():
    parser = argparse.ArgumentParser(description='Cleanup articles marked for deletion')
    parser.add_argument('--dry-run', action='store_true', 
                        help='List files that would be deleted without actually deleting')
    args = parser.parse_args()
    
    cleanup(dry_run=args.dry_run)


if __name__ == '__main__':
    main()
