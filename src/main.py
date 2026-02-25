import argparse
import sys
import os
import json
from dotenv import load_dotenv
import logging
import concurrent.futures

# Load environment variables from .env
# Add src to path
sys.path.append(os.path.dirname(os.path.abspath(__file__)))

from utils.logger import Logger
from input.rss_fetcher import RSSFetcher
from input.youtube_fetcher import YouTubeFetcher
from input.clipper_fetcher import ClipperFetcher
from processing.classifier import ContentClassifier
from storage.json_storage import JSONStorage
from output.obsidian_writer import ObsidianWriter
from core.models import Article

# Setup logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s',
    handlers=[
        logging.FileHandler("logs/app.log"),
        logging.StreamHandler()
    ]
)
logger = logging.getLogger(__name__)

def process_feed(feed_config, rss_fetcher, youtube_fetcher, storage, classifier, writer, settings):
    name = feed_config['name']
    url = feed_config['url']
    tags = feed_config.get('tags', [])
    
    logger.info(f"Processing feed: {name}")
    
    all_articles_from_feed = [] # To collect all articles from this feed for processing
    
    # Check if it's a YouTube feed or standard RSS
    # Logic: If URL contains 'youtube.com' or 'youtu.be', treat as video source 
    # BUT: feedparser can also handle youtube RSS feeds (channel params). 
    # Decision: For now, if the item URL is a video, we fetch transcript.
    # Actually, the 'feed' itself might be an RSS of a channel.
    # Let's keep logic simple: Fetch RSS first. If items are youtube videos, fetch transcripts.
    
    articles = rss_fetcher.fetch(url) # feedparser handles youtube channel feeds too!
    
    if not articles:
        logger.warning(f"No articles fetched from {name}")
        return [] # Return empty list if no articles

    # Filter for NEW articles only (Optimization)
    new_articles = []
    for art in articles:
        if not storage.is_seen(art):
            new_articles.append(art)

    if not new_articles:
        logger.info(f"No new articles from {name}")
        return []

    # Apply max_articles_per_feed limit BEFORE fetching transcripts
    # This prevents fetching transcripts for articles we won't process anyway due to limits
    max_articles = settings.get('max_articles_per_feed', 3)
    
    if len(new_articles) > max_articles:
        logger.info(f"Found {len(new_articles)} new articles from {name}, limiting to {max_articles}")
        new_articles = new_articles[:max_articles]
    else:
        logger.info(f"Found {len(new_articles)} new articles from {name}")

    # Now fetch transcripts only for the articles we are actually going to process
    for art in new_articles:
        # If it's a YouTube video, try to enrich with transcript
        if "youtube.com" in art.url or "youtu.be" in art.url:
            video_id = youtube_fetcher.get_video_id(art.url)
            if video_id:
                logger.info(f"Fetching transcript for video: {art.title}")
                transcript = youtube_fetcher.fetch_transcript(video_id)
                if transcript:
                    # Format as a structured article for the Classifier
                    original_content = art.content
                    
                    # Construct rich context for AI
                    art.content = (
                        f"[VIDEO TRANSCRIPT]\n"
                        f"Title: {art.title}\n"
                        f"URL: {art.url}\n"
                        f"Platform: YouTube\n"
                        f"---\n\n"
                        f"{transcript}\n\n"
                        f"---\n"
                        f"[Original Description]\n{original_content}"
                    )
                else:
                    logger.warning(f"No transcript found for {art.title}, skipping content enrichment")
                    
                # Note: Rate limiting is now handled internally by YouTubeFetcher with a global lock.

    
    # Classify (only the limited set)
    processed_articles = []
    if classifier:
        for art in new_articles:
            processed_articles.append(classifier.classify(art))
    else:
        processed_articles = new_articles # If no classifier, just use original new articles

    # Save to JSON (Backup/Raw Data) - save all processed articles
    storage.save(processed_articles)
    
    # Save to Obsidian Markdown - only matched articles
    matched_articles_from_feed = []
    if classifier: # Only write to Obsidian if classifier is active and matched
        for art in processed_articles:
            # Check if article matched any topic (new logic)
            ai_analysis = art.raw_data.get('ai_analysis', {}) if art.raw_data else {}
            matched = ai_analysis.get('matched', False)
            
            if matched:
                matched_articles_from_feed.append(art)
                writer.write(art)
        logger.info(f"Wrote {len(matched_articles_from_feed)} matched articles from {name} to Obsidian.")
    else:
        logger.info(f"Classifier not active, skipping Obsidian writing for {name}.")

    return matched_articles_from_feed


def process_clipper(clipper_fetcher, storage, classifier, writer, max_articles=None):
    """处理00Inbox中的剪藏内容（实时模式：边分类边写入边删除）"""
    logger.info("Scanning Inbox for clipped articles...")

    articles = clipper_fetcher.scan()

    if not articles:
        logger.info("No new clipped articles found.")
        return []

    # 过滤已处理的文件
    new_articles = [art for art in articles if not storage.is_seen(art)]

    if not new_articles:
        logger.info("All clipped articles already processed.")
        return []

    # 应用数量限制
    if max_articles and len(new_articles) > max_articles:
        logger.info(f"Found {len(new_articles)} new clipped articles, limiting to {max_articles}")
        new_articles = new_articles[:max_articles]
    else:
        logger.info(f"Found {len(new_articles)} new clipped articles.")

    # 实时处理：每篇文章完成 AI分析 → 保存JSON → 写入Obsidian → 删除原文件
    matched_articles = []
    total = len(new_articles)
    
    for idx, art in enumerate(new_articles, 1):
        try:
            # Step 1: AI分类
            if classifier:
                processed_art = classifier.classify(art)
            else:
                processed_art = art
            
            # Step 2: 保存到JSON备份（单篇）
            storage.save([processed_art])
            
            # Step 3: 写入Obsidian（剪藏内容强制保存）
            source_type = processed_art.raw_data.get('source_type', 'rss')
            
            if source_type == 'clipper':
                writer.write(processed_art)
                matched_articles.append(processed_art)
                
                # Step 4: 写入成功后立即删除原始文件
                clipper_fetcher.cleanup(processed_art)
                
                logger.info(f"[{idx}/{total}] Processed: {processed_art.title[:40]}...")
            else:
                # 非clipper来源，按matched判断
                ai_analysis = processed_art.raw_data.get('ai_analysis', {})
                if ai_analysis.get('matched', False):
                    writer.write(processed_art)
                    matched_articles.append(processed_art)
                    
        except Exception as e:
            logger.error(f"[{idx}/{total}] Failed to process {art.title[:30]}: {e}")
            continue  # 继续处理下一篇，不中断整个流程

    logger.info(f"Processed {len(matched_articles)} clipped articles to Obsidian.")
    return matched_articles


def main():
    # Load environment variables
    load_dotenv()
    
    logger.info("Starting 100x Knowledge Extraction System...")
    
    # Record run history
    try:
        log_dir = os.path.join(os.path.dirname(os.path.dirname(__file__)), 'logs')
        os.makedirs(log_dir, exist_ok=True)
        history_path = os.path.join(log_dir, 'run_history.log')
        with open(history_path, 'a') as f:
            from datetime import datetime
            f.write(f"{datetime.now().strftime('%Y-%m-%d %H:%M:%S')} - Run Started\n")
    except Exception as e:
        logger.error(f"Failed to write run history: {e}")
    
    # Parse arguments
    parser = argparse.ArgumentParser(description='100x Knowledge Extraction System')
    parser.add_argument('--config', type=str, default=None, help='Path to feeds config JSON file')
    args = parser.parse_args()
    
    # Load config settings
    settings = {}
    params_path = os.path.join(os.path.dirname(os.path.dirname(__file__)), 'config', 'settings.json')
    try:
        with open(params_path, 'r') as f:
            settings = json.load(f)
    except Exception:
        pass
        
    storage_path = settings.get('storage_path', './data')
    
    # Load feeds config
    feeds_config = []
    try:
        if args.config:
            config_path = args.config
        else:
            config_path = os.path.join(os.path.dirname(os.path.dirname(__file__)), 'config', 'feeds.json')
            
        logger.info(f"Loading feeds from: {config_path}")
        with open(config_path, 'r') as f:
            data = json.load(f)
            feeds_config = data.get('feeds', [])
            logger.info(f"Loaded {len(feeds_config)} feeds configuration.")
    except Exception as e:
        logger.error(f"Failed to load config: {e}")
    
    # Initialize components
    logger.info("Initializing components...")
    rss_fetcher = RSSFetcher()
    youtube_fetcher = YouTubeFetcher()
    storage = JSONStorage(settings.get('storage_path', './data'))
    
    # Initialize Classifier (skips if API key missing)
    OPENROUTER_API_KEY = os.getenv('OPENROUTER_API_KEY')
    classifier = None
    if OPENROUTER_API_KEY:
        try:
            classifier = ContentClassifier(api_key=OPENROUTER_API_KEY)
            logger.info("Content Classifier initialized.")
        except Exception as e:
            logger.error(f"Failed to initialize Classifier: {e}")
    else:
        logger.warning("OPENROUTER_API_KEY not found. Skipping classification.")

    writer = ObsidianWriter(
        output_dir=settings.get('obsidian_vault_path', '../00Inbox/rssinbox')
    )
    logger.info(f"Obsidian Writer initialized. Output: {writer.output_dir}")

    # Process each feed
    total_matched_articles_count = 0
    all_matched_articles = []
    
    # Use concurrent execution for feeds
    # Increased max_workers to 10 to allow parallel RSS fetching while YouTube is rate-locked
    with concurrent.futures.ThreadPoolExecutor(max_workers=10) as executor:
        future_to_feed = {
            executor.submit(
                process_feed, 
                feed_config, 
                rss_fetcher, 
                youtube_fetcher, 
                storage, 
                classifier, 
                writer, 
                settings
            ): feed_config 
            for feed_config in feeds_config
        }
        
        for future in concurrent.futures.as_completed(future_to_feed):
            feed_config = future_to_feed[future]
            try:
                matched_articles = future.result()
                if matched_articles:
                    total_matched_articles_count += len(matched_articles)
                    all_matched_articles.extend(matched_articles)
            except Exception as exc:
                logger.error(f"Feed {feed_config.get('name')} generated an exception: {exc}")

    # Phase 2: 处理剪藏内容（EPIC-12新增）
    inbox_dir = settings.get('inbox_path', os.environ.get('INBOX_PATH', './output'))
    clipper_fetcher = ClipperFetcher(inbox_dir=inbox_dir)
    
    clipper_matched = process_clipper(
        clipper_fetcher, storage, classifier, writer,
        max_articles=settings.get('max_clipper_articles')
    )
    if clipper_matched:
        all_matched_articles.extend(clipper_matched)
        total_matched_articles_count += len(clipper_matched)

    # Generate Daily Digest (once for all matched articles)
    if settings.get('generate_digest', True) and all_matched_articles and classifier:
        try:
            writer.write_digest(all_matched_articles)
            logger.info(f"Generated digest with {len(all_matched_articles)} matched articles")
        except Exception as e:
            logger.error(f"Failed to generate digest: {e}")

    logger.info(f"Run completed. Total matched articles: {total_matched_articles_count}")

if __name__ == "__main__":
    main()
