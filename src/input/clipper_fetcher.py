"""
Clipper Fetcher - 扫描00Inbox中的剪藏Markdown文件
"""

import os
import re
import logging
from typing import Optional
from core.models import Article

logger = logging.getLogger(__name__)


class ClipperFetcher:
    """扫描00Inbox根目录，将剪藏的Markdown文件转换为Article模型"""
    
    def __init__(self, inbox_dir: str, exclude_dirs: list[str] = None, min_content_length: int = 100):
        """
        Args:
            inbox_dir: 00Inbox目录路径
            exclude_dirs: 排除的子目录（如rssinbox、.obsidian）
            min_content_length: 最小内容长度（过滤过短的非文章类文件）
        """
        self.inbox_dir = inbox_dir
        self.exclude_dirs = exclude_dirs or ['rssinbox', '.obsidian', '.trash']
        self.min_content_length = min_content_length

    def scan(self) -> list[Article]:
        """扫描00Inbox根目录的.md文件，转换为Article列表"""
        articles = []
        
        if not os.path.exists(self.inbox_dir):
            logger.warning(f"Inbox directory not found: {self.inbox_dir}")
            return articles
            
        for filename in os.listdir(self.inbox_dir):
            filepath = os.path.join(self.inbox_dir, filename)

            # 只处理根目录的.md文件，跳过子目录
            if not os.path.isfile(filepath):
                continue
            if not filename.endswith('.md'):
                continue
            if filename.startswith('.'):  # 隐藏文件
                continue

            article = self._parse_markdown(filepath, filename)
            if article:
                articles.append(article)

        logger.info(f"Scanned {len(articles)} clipper articles from {self.inbox_dir}")
        return articles

    def _parse_markdown(self, filepath: str, filename: str) -> Optional[Article]:
        """解析Markdown文件为Article对象"""
        try:
            with open(filepath, 'r', encoding='utf-8') as f:
                content = f.read()
        except Exception as e:
            logger.error(f"Failed to read file {filepath}: {e}")
            return None

        # 过滤过短的文件（可能是待办清单、随手笔记等）
        if len(content.strip()) < self.min_content_length:
            logger.debug(f"Skipping short file ({len(content)} chars): {filename}")
            return None

        # 提取标题（优先用文件名，去掉.md后缀）
        title = filename.replace('.md', '').strip()

        # 如果内容以 # 开头，用第一个标题作为title
        lines = content.split('\n')
        for line in lines:
            if line.startswith('# '):
                title = line.lstrip('# ').strip()
                break

        # 尝试从frontmatter提取source URL
        source_url = self._extract_source_url(content)
        
        return Article(
            title=title,
            url=filepath,           # 用文件路径作为唯一ID（用于去重）
            content=content,
            source_name="Web Clipper",
            raw_data={
                'source_type': 'clipper',       # 关键标记
                'original_filepath': filepath,   # 记录原始路径（用于后续删除）
                'original_url': source_url       # 原始网页URL（如果有）
            }
        )

    def _extract_source_url(self, content: str) -> Optional[str]:
        """从frontmatter中提取source URL"""
        # 匹配YAML frontmatter
        frontmatter_match = re.match(r'^---\s*\n(.*?)\n---', content, re.DOTALL)
        if not frontmatter_match:
            return None
        
        frontmatter = frontmatter_match.group(1)
        
        # 尝试匹配 source: 或 url: 字段
        for pattern in [r'source:\s*(.+)', r'url:\s*(.+)', r'link:\s*(.+)']:
            match = re.search(pattern, frontmatter, re.IGNORECASE)
            if match:
                url = match.group(1).strip().strip('"').strip("'")
                if url.startswith('http'):
                    return url
        
        return None

    def cleanup(self, article: Article):
        """处理完成后删除原始剪藏文件"""
        original_path = article.raw_data.get('original_filepath')
        if original_path and os.path.exists(original_path):
            try:
                os.remove(original_path)
                logger.info(f"Deleted processed clipper file: {original_path}")
            except Exception as e:
                logger.error(f"Failed to delete file {original_path}: {e}")
