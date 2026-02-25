from dataclasses import dataclass, field
from datetime import datetime
from typing import Optional, List, Dict, Any

@dataclass
class Article:
    title: str
    url: str
    content: str  # content or summary
    source_name: str
    published_date: Optional[datetime] = None
    author: Optional[str] = None
    tags: List[str] = field(default_factory=list)
    raw_data: Dict[str, Any] = field(default_factory=dict) # Keep original data for debugging
    
    # Hash/ID for deduplication
    @property
    def id(self):
        return self.url  # Use URL as primary key for now
