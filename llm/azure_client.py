import os
import requests
from typing import List, Dict, Any

AZURE_API_KEY_ENV = 'AZURE_API_KEY'
AZURE_API_BASE_ENV = 'AZURE_API_BASE'
AZURE_API_VERSION_ENV = 'AZURE_API_VERSION'
AZURE_DEPLOYMENT_ENV = 'AZURE_DEPLOYMENT'  # optional, else path embedded in base

class AzureOpenAIClient:
    def __init__(self):
        self.api_key = os.getenv(AZURE_API_KEY_ENV)
        self.api_base = os.getenv(AZURE_API_BASE_ENV)
        self.api_version = os.getenv(AZURE_API_VERSION_ENV, '2024-08-01-preview')
        self.deployment = os.getenv(AZURE_DEPLOYMENT_ENV)
        if not self.api_key or not self.api_base:
            raise RuntimeError('Azure OpenAI environment variables missing (AZURE_API_KEY, AZURE_API_BASE).')

    def chat(self, messages: List[Dict[str, str]], temperature: float = 0.2, max_tokens: int = 1200) -> str:
        headers = {
            'Content-Type': 'application/json',
            'api-key': self.api_key,
        }
        # If user provided full endpoint including /openai/deployments/... just append query
        if '/openai/' in self.api_base and self.api_base.endswith('com') is False:
            url = f"{self.api_base}"  # user gave full path with params maybe
        elif self.deployment:
            url = f"{self.api_base}/openai/deployments/{self.deployment}/chat/completions?api-version={self.api_version}"
        else:
            # Assume user already included deployment path
            url = f"{self.api_base}?api-version={self.api_version}"

        body: Dict[str, Any] = {
            'messages': messages,
            'temperature': temperature,
            'max_tokens': max_tokens,
            'model': 'gpt-4o'
        }
        resp = requests.post(url, headers=headers, json=body, timeout=120)
        if resp.status_code >= 300:
            raise RuntimeError(f"Azure OpenAI error {resp.status_code}: {resp.text}")
        data = resp.json()
        # Azure style: choices[0].message.content
        return data['choices'][0]['message']['content']
