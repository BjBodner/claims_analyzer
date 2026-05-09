from google import genai
import os
from typing import Optional

class GeminiClient:
    def __init__(self, api_key: str):
        self.client = genai.Client(api_key=api_key)
        self.model_name = 'gemini-1.5-flash'

    def translate_claims(self, text: str, source_lang: str) -> str:
        """
        Translates patent claims to English while maintaining legal structure.
        """
        prompt = f"""You are a professional patent translator. Translate the following patent claims from {source_lang} to English.
Maintain the exact numbering and legal terminology. Do not add any preamble or commentary.
Return ONLY the translated claims.

Claims:
{text}"""
        
        response = self.client.models.generate_content(
            model=self.model_name,
            contents=prompt
        )
        return response.text

    def analyze_claim_changes(self, old_claims: str, new_claims: str) -> str:
        """
        Analyzes and interprets changes between two versions of claims.
        """
        prompt = f"""You are an expert patent attorney. Compare the following two versions of patent claims.
Explain:
1. What are the key substantive changes?
2. What is the likely motivation for these changes (e.g., narrowing for novelty, clarifying, expanding scope)?
3. How do these changes affect the overall legal protection?

Version A (Original):
{old_claims}

Version B (Modified):
{new_claims}

Provide a concise, professional analysis in Hebrew."""

        response = self.client.models.generate_content(
            model=self.model_name,
            contents=prompt
        )
        return response.text
