import os
import re
import yaml
from datetime import datetime
from typing import Dict, Any, Optional
from core.models import Article
from utils.logger import Logger

class ObsidianWriter:
    def __init__(self, output_dir: str):
        self.output_dir = output_dir
        self.logger = Logger("ObsidianWriter")
        os.makedirs(output_dir, exist_ok=True)


    def write(self, article: Article) -> Optional[str]:
        """
        Writes the article to an Obsidian-compatible Markdown file.
        Returns the absolute path of the written file or None if failed.
        """
        try:
            # Prepare data
            filename = self._generate_filename(article)
            
            # Use flat structure or simple 'articles' folder
            # Design doc suggests: 知识萃取/articles/
            # Assuming output_dir is configured as .../知识萃取/articles
            # If not, we might need to adjust. For now, adhering to user's current paths
            # but ensuring we don't subfolder by date if we want a unified view.
            
            # Let's write to output_dir directly (no date subfolders)
            filepath = os.path.join(self.output_dir, filename)
            
            content = self._generate_markdown_content(article)
            
            with open(filepath, 'w', encoding='utf-8') as f:
                f.write(content)
                
            self.logger.info(f"Generated note: {filepath}")
            return filepath
        except Exception as e:
            self.logger.error(f"Failed to write Obsidian note for {article.title}: {e}")
            return None

    def _generate_filename(self, article: Article) -> str:
        """
        Generates a filename. Format: {YYYY-MM-DD}_{SanitizedTitle}.md
        Prefixing date helps file system sorting if Dataview fails.
        """
        title = self._sanitize_filename(article.title)
        date_str = datetime.now().strftime('%Y-%m-%d')
        
        # Using score prefix is also fine but user asked for time sort. 
        # Let's use date prefix for uniqueness and sorting.
        return f"{date_str}_{title}.md"

    def _sanitize_filename(self, filename: str) -> str:
        """Sanitizes the filename to be safe for file systems."""
        # Replace invalid characters with underscores
        filename = re.sub(r'[\\/*?:"<>|#\[\]]', '_', filename)
        # Remove whitespace from ends
        filename = filename.strip()
        # Truncate if too long (max 50 chars for title part)
        if len(filename) > 50:
            filename = filename[:50]
        return filename

    def _generate_markdown_content(self, article: Article) -> str:
        """Generates the full Markdown content with frontmatter."""
        
        analysis = {}
        if article.raw_data and 'ai_analysis' in article.raw_data:
            analysis = article.raw_data['ai_analysis']
        
        # Extract matched topic categories
        matched_topics = analysis.get('matched_topics', [])
        categories = [t.get('category', '') for t in matched_topics if t.get('category')]
        
        # Extract score breakdown
        score_breakdown = analysis.get('score_breakdown', {})
        plus_items = score_breakdown.get('plus', [])
        minus_items = score_breakdown.get('minus', [])
            
        # Title clean
        title_clean = analysis.get('title_clean', article.title)

        # Frontmatter
        frontmatter = {
            "title": article.title, # Original title
            "title_clean": title_clean, # AI Clean title
            "url": article.url,
            "source": article.source_name,
            "created": datetime.now().strftime('%Y-%m-%d %H:%M'),
            
            # AI Fields
            "score": analysis.get('score', 0),
            "score_plus": plus_items,
            "score_minus": minus_items,
            "summary": analysis.get('summary', ''),
            "matched_topics": categories,
            "word_count": analysis.get('word_count', 0),
            
            # Status Control (Boolean for Checkbox)
            "read": False,
            "deep_analysis": False,
            "deep_done": False,
            
            # Lifecycle Control (Boolean for Checkbox)
            "save": False,
            "delete": False,

            # Auto Article Generation
            "generate_article": False,
            "processed": False,

            # Placeholders for Deep Extraction (initialized for better UX)
            "entities": {
                "companies_international": [],
                "companies_domestic": [],
                "people_international": [],
                "people_domestic": [],
                "industry_upper": [],
                "industry_mid": [],
                "industry_lower": []
            },
            "summarize_paragraphs": [],
            "hidden_facts": [],
            "golden_quotes": []
        }
        
        # Build Markdown
        md = "---\n"
        md += yaml.dump(frontmatter, allow_unicode=True, default_flow_style=False, sort_keys=False)
        md += "---\n\n"
        
        md += f"# {title_clean}\n\n"
        
        # AI Summary Section
        if analysis.get('summary'):
            md += f"> [!summary] {analysis['summary']}\n\n"
        
        # Score Breakdown Section
        if plus_items or minus_items:
            md += f"**Score**: {analysis.get('score', 0)} (Base: 5)\n"
            if plus_items:
                md += f"- ✅ Plus: {', '.join(plus_items)}\n"
            if minus_items:
                md += f"- ❌ Minus: {', '.join(minus_items)}\n"
            md += "\n"
             
        md += f"[Read Original]({article.url})\n\n"
        
        md += "\n---\n"
        md += "## Content\n\n"
        md += article.content
        
        return md

    def update_dashboard(self, articles: list[Article]) -> Optional[str]:
        """
        Updates logic to generate a unified Dashboard.md instead of daily digests.
        This simply ensures the Dashboard.md exists with the correct Dataview query.
        """
        try:
            # Dashboard is usually at the root of the 'Knowledge Extraction' folder
            # Assuming output_dir is .../articles, parent is the root
            root_dir = os.path.dirname(self.output_dir)
            filepath = os.path.join(root_dir, "Dashboard.md")
            
            if os.path.exists(filepath):
                # Optionally update timestamp or just leave it
                return filepath
                
            # Create Dashboard if not exists
            content = f"""# 📊 Knowledge Extraction Dashboard

## 📥 Unread Articles
> Showing unread articles, sorted by newest first.

```dataview
TABLE WITHOUT ID
  link(file.link, title_clean) AS "标题",
  score AS "分",
  summary AS "摘要",
  matched_topics AS "话题",
  source AS "来源",
  dateformat(created, "MM-dd HH:mm") AS "时间",
  deep_analysis AS "深挖"
FROM "{os.path.basename(self.output_dir)}"
WHERE status = "unread"
SORT created DESC
```

## 🌟 Deep Extraction Ready
> Articles marked for deep analysis but not yet done.

```dataview
TABLE WITHOUT ID
  link(file.link, title_clean) AS "Title"
FROM "{os.path.basename(self.output_dir)}"
WHERE deep_analysis = true AND deep_done = false
```

## 💎 Hidden Insights (Completed)
> High value insights from deep extraction.

```dataview
TABLE WITHOUT ID
  link(file.link, title_clean) AS "Title",
  hidden_facts AS "Hidden Facts"
FROM "{os.path.basename(self.output_dir)}"
WHERE deep_done = true
SORT created DESC
LIMIT 10
```
"""
            with open(filepath, 'w', encoding='utf-8') as f:
                f.write(content)
                
            self.logger.info(f"Created Dashboard: {filepath}")
            return filepath
        except Exception as e:
            self.logger.error(f"Failed to update dashboard: {e}")
            return None

    # Deprecated for external calls but keeping method signature compatible if needed
    def write_digest(self, articles: list[Article]) -> Optional[str]:
        return self.update_dashboard(articles)

