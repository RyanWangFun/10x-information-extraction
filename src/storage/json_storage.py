import os
import json
import hashlib
from datetime import datetime
from typing import List, Set
from core.models import Article
from utils.logger import Logger

class JSONStorage:
    def __init__(self, data_dir: str):
        self.data_dir = data_dir
        self.raw_dir = os.path.join(data_dir, 'raw')
        self.history_file = os.path.join(data_dir, 'history.json')
        self.logger = Logger("JSONStorage")
        
        # Ensure directories exist
        os.makedirs(self.raw_dir, exist_ok=True)
        
        # Load history
        self.seen_ids: Set[str] = self._load_history()

    def _load_history(self) -> Set[str]:
        if os.path.exists(self.history_file):
            try:
                with open(self.history_file, 'r') as f:
                    data = json.load(f)
                    return set(data.get('seen_ids', []))
            except Exception as e:
                self.logger.error(f"Failed to load history: {e}")
                return set()
        return set()

    def _save_history(self):
        try:
            with open(self.history_file, 'w') as f:
                json.dump({'seen_ids': list(self.seen_ids), 'updated_at': str(datetime.now())}, f)
        except Exception as e:
            self.logger.error(f"Failed to save history: {e}")

    def is_seen(self, article: Article) -> bool:
        """Checks if an article has already been processed."""
        return article.id in self.seen_ids

    def mark_seen(self, article: Article):
        """Mark an article as seen without saving to file (batch operation)."""
        self.seen_ids.add(article.id)

    def save(self, articles: List[Article]):
        """Save new articles to daily JSON files and update history"""
        if not articles:
            return

        date_str = datetime.now().strftime('%Y-%m-%d')
        daily_dir = os.path.join(self.raw_dir, date_str)
        os.makedirs(daily_dir, exist_ok=True)
        
        new_count = 0
        
        # Group by source for cleaner files
        by_source = {}
        for article in articles:
            if self.is_seen(article):
                continue
            
            source = article.source_name.replace(' ', '_').lower()
            if source not in by_source:
                by_source[source] = []
            by_source[source].append(article)
            self.seen_ids.add(article.id)
            new_count += 1
            
        if new_count == 0:
            self.logger.info("No new articles to save.")
            return

        # Write to files
        for source, source_articles in by_source.items():
            filename = f"{source}_{int(datetime.now().timestamp())}.json"
            filepath = os.path.join(daily_dir, filename)
            
            try:
                # Convert articles to dict
                data = [self._article_to_dict(a) for a in source_articles]
                with open(filepath, 'w') as f:
                    json.dump(data, f, ensure_ascii=False, indent=2, default=str)
                self.logger.info(f"Saved {len(source_articles)} new articles from {source} to {filepath}")
            except Exception as e:
                self.logger.error(f"Failed to save articles for {source}: {e}")

        # Update history
        self._save_history()

    def _article_to_dict(self, article: Article) -> dict:
        # Simple serialization helper
        # We include raw_data now to persist AI analysis results
        d = {k: v for k, v in article.__dict__.items()}
        return d
