import sys
import os
import time
import logging
import json
import frontmatter
from watchdog.observers import Observer
from watchdog.events import FileSystemEventHandler
from dotenv import load_dotenv

# Add src to path to allow imports
sys.path.append(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from processing.extractor import DeepExtractor
from output.obsidian_writer import ObsidianWriter # Reuse for saving? Or simple file write?
# Actually simpler to just use frontmatter library to write back

# Setup logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger("Watcher")

class DeepAnalysisHandler(FileSystemEventHandler):
    def __init__(self, extractor):
        self.extractor = extractor
        self.last_processed = {} # Dedup events: filepath -> timestamp

    def on_modified(self, event):
        if event.is_directory or not event.src_path.endswith('.md'):
            return
            
        # Debounce (Obsidian autosave triggers many events)
        now = time.time()
        last_time = self.last_processed.get(event.src_path, 0)
        if now - last_time < 2: 
            return
        
        self.process_file(event.src_path)
        self.last_processed[event.src_path] = now

    def process_file(self, filepath):
        try:
            # Read file
            with open(filepath, 'r', encoding='utf-8') as f:
                post = frontmatter.load(f)
            
            # Check triggers
            # Trigger 1: deep_analysis is True
            # Trigger A: deep_done is False/Missing
            if post.get('deep_analysis') is True and not post.get('deep_done'):
                logger.info(f"Triggering Deep Analysis for: {os.path.basename(filepath)}")
                self.perform_analysis(filepath, post)
                
        except Exception as e:
            logger.error(f"Error processing matching file {filepath}: {e}")

    def perform_analysis(self, filepath, post):
        try:
            # Extract content efficiently
            content = post.content
            title = post.get('title', os.path.basename(filepath).replace('.md', ''))
            source = post.get('source', 'Unknown')
            
            # Call LLM
            result = self.extractor.extract(title, source, content)
            
            if not result:
                logger.warning("Deep extraction returned empty result")
                return

            # Update Frontmatter
            post['deep_done'] = True
            
            # Update Entities
            if 'entities' in result:
                post['entities'] = result['entities']

            # Update other properties for DB Folder / Properties View
            if 'summarize_paragraphs' in result:
                post['summarize_paragraphs'] = result['summarize_paragraphs']
            
            if 'hidden_facts' in result:
                post['hidden_facts'] = result['hidden_facts']

            if 'golden_quotes' in result:
                post['golden_quotes'] = result['golden_quotes']
            
            # Append content
            new_content = "\n\n---\n## 🧠 深度提炼 (Deep Extraction)\n"
            
            # 1. Summary of Paragraphs
            if result.get('summarize_paragraphs'):
                new_content += "\n### 📝 逻辑段落精炼\n"
                for i, para in enumerate(result['summarize_paragraphs'], 1):
                    new_content += f"{i}. {para}\n"
            
            # 2. Hidden Facts (Water-under info)
            if result.get('hidden_facts'):
                new_content += "\n### 🧊 水下信息 (Hidden Insights)\n"
                for fact in result['hidden_facts']:
                    new_content += f"- {fact}\n"

            # 3. Golden Quotes
            if result.get('golden_quotes'):
                new_content += "\n### 💬 金句 (Golden Quotes)\n"
                for quote in result['golden_quotes']:
                    new_content += f"> {quote}\n"

            # Append to post content
            post.content += new_content
            
            # Write back
            # python-frontmatter's dump functionality
            with open(filepath, 'wb') as f:
                frontmatter.dump(post, f)
            
            logger.info(f"✅ Deep Analysis completed and saved for: {os.path.basename(filepath)}")
            
        except Exception as e:
            logger.error(f"Failed to perform analysis: {e}")

def main():
    load_dotenv()
    
    # Load settings to find vault path
    base_dir = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
    settings_path = os.path.join(base_dir, 'config', 'settings.json')
    vault_path = "../00Inbox/rssinbox" # Default
    
    try:
        with open(settings_path, 'r') as f:
            settings = json.load(f)
            vault_path = settings.get('obsidian_vault_path', vault_path)
    except:
        logger.warning("Could not load settings.json, using default path")

    # Resolve absolute path
    if not os.path.isabs(vault_path):
        vault_path = os.path.abspath(os.path.join(base_dir, vault_path))
    
    if not os.path.exists(vault_path):
        logger.error(f"Vault path does not exist: {vault_path}")
        return

    api_key = os.getenv("OPENROUTER_API_KEY") or os.getenv("OPENAI_API_KEY")
    if not api_key:
        logger.error("API Key not found!")
        return

    logger.info(f"Starting Watcher service on: {vault_path}")
    logger.info("Waiting for 'deep_analysis: true' in frontmatter...")

    extractor = DeepExtractor(api_key=api_key)
    event_handler = DeepAnalysisHandler(extractor)
    observer = Observer()
    observer.schedule(event_handler, vault_path, recursive=True)
    observer.start()
    
    try:
        while True:
            time.sleep(1)
    except KeyboardInterrupt:
        observer.stop()
    observer.join()

if __name__ == "__main__":
    main()
