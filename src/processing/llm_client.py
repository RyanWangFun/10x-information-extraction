import os
import json
from openai import OpenAI
from utils.logger import Logger

class LLMClient:
    def __init__(self, api_key=None, base_url=None, model=None):
        self.logger = Logger("LLMClient")
        
        # Determine API Key and Base URL
        # Tries to use arguments first, then env vars, then defaults
        self.api_key = api_key or os.getenv("OPENAI_API_KEY")
        self.base_url = base_url or os.getenv("OPENAI_BASE_URL")
        self.model = model or os.getenv("LLM_MODEL", "gpt-4o-mini")

        if not self.api_key:
            self.logger.error("No API Key provided. Set OPENAI_API_KEY env var.")
            # We don't raise error here to allow dry-run testing if needed, checking later
            
        self.client = OpenAI(
            api_key=self.api_key,
            base_url=self.base_url
        )

    def chat_completion(self, messages, temperature=0.7, json_mode=False):
        """
        Send a chat completion request to the LLM.
        """
        if not self.api_key:
            return None

        try:
            kwargs = {
                "model": self.model,
                "messages": messages,
                "temperature": temperature,
            }
            if json_mode:
                kwargs["response_format"] = {"type": "json_object"}

            response = self.client.chat.completions.create(**kwargs)
            return response.choices[0].message.content
        except Exception as e:
            self.logger.error(f"LLM Request Failed: {e}")
            return None
