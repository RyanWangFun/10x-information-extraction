import feedparser
import sys
import os

# Add src to path to allow imports if needed
sys.path.append(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from utils.logger import Logger
from core.models import Article

class RSSFetcher:
    def __init__(self):
        self.logger = Logger("RSSFetcher")

    def fetch(self, url):
        self.logger.info(f"Fetching {url}...")
        
        import time
        import random
        
        max_retries = 3
        retry_delay = 2
        
        for attempt in range(max_retries):
            try:
                # Set timeout to avoid hanging - feedparser doesn't support timeout natively easily without socket
                # but we rely on the library defaults or underlying socket timeout.
                # Ideally, we should set socket.setdefaulttimeout() globally in main, but let's trust the env for now.
                
                feed = feedparser.parse(url, agent='100x-Knowledge-Bot/1.0')
                
                # Check for bozo error (malformed XML), but proceed if entries exist
                if feed.bozo:
                    self.logger.info(f"Notice: Feed {url} parsed with potential issues: {feed.bozo_exception}")

                if not feed.entries and feed.bozo:
                     # This might be a connection error disguised as a bozo exception in some cases
                     # Check exception type or just retry if it's the last attempt
                     if attempt < max_retries - 1:
                         self.logger.warning(f"Failed to parse feed {url} (Attempt {attempt+1}/{max_retries}): {feed.bozo_exception}. Retrying...")
                         time.sleep(retry_delay * (2 ** attempt) + random.uniform(0, 1))
                         continue
                     else:
                         self.logger.error(f"Failed to parse feed {url} after {max_retries} attempts: {feed.bozo_exception}")
                         return []

                status = getattr(feed, 'status', 200)
                if status >= 400:
                     if attempt < max_retries - 1:
                         self.logger.warning(f"HTTP Error {status} fetching {url} (Attempt {attempt+1}/{max_retries}). Retrying...")
                         time.sleep(retry_delay * (2 ** attempt) + random.uniform(0, 1))
                         continue
                     else:
                         self.logger.error(f"HTTP Error {status} fetching {url} after {max_retries} attempts")
                         return []

                self.logger.info(f"Successfully fetched {len(feed.entries)} entries from '{feed.feed.get('title', url)}'")
                
                # Convert to Article objects
                articles = []
                source_name = feed.feed.get('title', 'Unknown Source')
                
                for entry in feed.entries:
                    # Handle content: prefer content > summary > description
                    content = ""
                    if hasattr(entry, 'content'):
                        content = entry.content[0].value
                    elif hasattr(entry, 'summary'):
                        content = entry.summary
                    elif hasattr(entry, 'description'):
                         content = entry.description
                    
                    art = Article(
                        title=entry.get('title', 'No Title'),
                        url=entry.get('link', ''),
                        content=content,
                        source_name=source_name,
                        published_date=None, # Parser logic for date can be added if needed
                        author=entry.get('author', None)
                    )
                    articles.append(art)
                    
                return articles
            
            except Exception as e:
                if attempt < max_retries - 1:
                    self.logger.warning(f"Exception fetching {url} (Attempt {attempt+1}/{max_retries}): {e}. Retrying...")
                    time.sleep(retry_delay * (2 ** attempt) + random.uniform(0, 1))
                else:
                    self.logger.error(f"Exception fetching {url} after {max_retries} attempts: {e}")
                    return []
        return []

