import os
import yaml
import json
from .llm_client import LLMClient
from core.models import Article
from utils.logger import Logger

class ContentClassifier:
    def __init__(self, config_path=None, api_key=None):
        self.logger = Logger("ContentClassifier")
        self.llm = LLMClient(api_key=api_key)
        
        # Load prompts
        base_dir = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
        self.config_path = config_path or os.path.join(base_dir, 'config', 'prompts.yaml')
        self.prompts = self._load_prompts()

    def _load_prompts(self):
        try:
            with open(self.config_path, 'r') as f:
                return yaml.safe_load(f)
        except Exception as e:
            self.logger.error(f"Failed to load prompts from {self.config_path}: {e}")
            return {}

    def classify(self, article: Article) -> Article:
        """
        Classify the article using LLM. Updates article.raw_data with AI results.
        Returns the modified article.
        """
        if not self.prompts:
            self.logger.error("Prompts not loaded, skipping classification")
            return article

        system_prompt = self.prompts.get('classification', {}).get('system', '')
        user_template = self.prompts.get('classification', {}).get('user_template', '')

        # Truncate content to avoid token limits (heuristics: ~4000 chars for better analysis)
        content_snippet = article.content[:4000] + "..." if len(article.content) > 4000 else article.content
        
        user_prompt = user_template.format(
            title=article.title,
            source=article.source_name,
            content=content_snippet
        )

        messages = [
            {"role": "system", "content": system_prompt},
            {"role": "user", "content": user_prompt}
        ]

        self.logger.info(f"Classifying: {article.title[:50]}...")
        response_text = self.llm.chat_completion(messages, json_mode=True)

        if response_text:
            try:
                result = json.loads(response_text)
                # Merge AI result into article raw_data
                article.raw_data['ai_analysis'] = result
                
                # Check for topic match (new format)
                matched = result.get('matched', False)
                score = result.get('score', 0)
                
                if matched:
                    topics = result.get('matched_topics', [])
                    topic_names = [t.get('category', '') for t in topics]
                    self.logger.info(f"✓ Matched '{article.title[:30]}...' -> Score: {score} | Topics: {', '.join(topic_names)}")
                else:
                    self.logger.info(f"✗ Skipped '{article.title[:30]}...' (no topic match)")
                
            except json.JSONDecodeError:
                self.logger.error("Failed to parse AI response as JSON")
        else:
            self.logger.warning("No response from LLM")

        return article
