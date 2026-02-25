from datetime import datetime
from typing import List, Optional
import time
from email.utils import parsedate_to_datetime

from core.models import Article
from utils.logger import Logger

class RSSAdapter:
    def __init__(self):
        self.logger = Logger("RSSAdapter")

    def adapt(self, feed_data: Any, source_name: str, tags: List[str] = None) -> List[Article]:
        """Convert feedparser result to list of Articles"""
        if not feed_data or not hasattr(feed_data, 'entries'):
            return []

        articles = []
        for entry in feed_data.entries:
            try:
                article = self._convert_entry(entry, source_name, tags or [])
                articles.append(article)
            except Exception as e:
                self.logger.error(f"Failed to adapt entry {entry.get('link', 'unknown')}: {e}")
        
        return articles

    def _convert_entry(self, entry: Any, source_name: str, tags: List[str]) -> Article:
        # Extract title
        title = entry.get('title', 'No Title')
        
        # Extract URL
        url = entry.get('link', '')
        
        # Extract Content (prefer full content, fallback to summary)
        content = ''
        if hasattr(entry, 'content') and entry.content:
            content = entry.content[0].value
        elif hasattr(entry, 'summary'):
            content = entry.summary
        else:
            content = entry.get('description', '')

        # Extract Date
        published_date = None
        if hasattr(entry, 'published_parsed') and entry.published_parsed:
             published_date = datetime.fromtimestamp(time.mktime(entry.published_parsed))
        elif hasattr(entry, 'updated_parsed') and entry.updated_parsed:
             published_date = datetime.fromtimestamp(time.mktime(entry.updated_parsed))

        # Extract Author
        author = entry.get('author', None)

        return Article(
            title=title,
            url=url,
            content=content,
            source_name=source_name,
            published_date=published_date,
            author=author,
            tags=tags,
            raw_data=dict(entry)
        )

# Fix for type hinting 'Any' which requires import
from typing import Any
