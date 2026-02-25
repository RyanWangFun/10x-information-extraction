import os
import yaml
import json
from .llm_client import LLMClient
from utils.logger import Logger

class DeepExtractor:
    def __init__(self, config_path=None, api_key=None):
        self.logger = Logger("DeepExtractor")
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

    def extract(self, title: str, source: str, content: str) -> dict:
        """
        Perform deep extraction on the article content using LLM.
        Returns a dictionary with extracted entities, summary, hidden facts, and quotes.
        """
        if not self.prompts:
            self.logger.error("Prompts not loaded, skipping deep extraction")
            return {}

        deep_prompts = self.prompts.get('deep_extraction', {})
        system_prompt = deep_prompts.get('system', '')
        user_template = deep_prompts.get('user_template', '')

        if not system_prompt or not user_template:
            self.logger.error("Deep extraction prompts missing in config")
            return {}

        # Construct prompt
        # Note: Deep extraction might need more context, so we use a larger truncation limit or full text
        # Assuming current models (gpt-4o-mini / deepseek) have large context windows (128k), 
        # we can likely send the whole article unless it's extremely long.
        # Let's cap at 30k chars to be safe but comprehensive.
        content_snippet = content[:30000] 
        
        user_prompt = user_template.format(
            title=title,
            source=source,
            content=content_snippet
        )

        messages = [
            {"role": "system", "content": system_prompt},
            {"role": "user", "content": user_prompt}
        ]

        self.logger.info(f"Deep Extracting: {title[:50]}...")
        response_text = self.llm.chat_completion(messages, json_mode=True)

        if response_text:
            try:
                result = json.loads(response_text)
                self.logger.info(f"✓ Deep Extraction successful for '{title[:30]}...'")
                return result
            except json.JSONDecodeError:
                self.logger.error("Failed to parse Deep Extraction response as JSON")
                return {}
        else:
            self.logger.warning("No response from LLM for deep extraction")
            return {}
