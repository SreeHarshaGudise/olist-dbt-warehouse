import os
import time

from google import genai
from google.genai import errors, types


class QuotaExhausted(Exception):
    """Raised when the API keeps refusing requests (rate limit or credits)."""


class GeminiClient:
    def __init__(self, model: str | None = None):
        self.client = genai.Client(api_key=os.environ["GEMINI_API_KEY"])
        self.model = model or os.environ["GEMINI_MODEL"]
        self.tokens_in = 0
        self.tokens_out = 0

    def generate_json(self, system: str, user: str, schema, max_retries: int = 4):
        for attempt in range(1, max_retries + 1):
            try:
                response = self.client.models.generate_content(
                    model=self.model,
                    contents=user,
                    config=types.GenerateContentConfig(
                        system_instruction=system,
                        response_mime_type="application/json",
                        response_schema=schema,
                        temperature=0,
                    ),
                )
                usage = response.usage_metadata
                self.tokens_in += usage.prompt_token_count or 0
                self.tokens_out += (usage.candidates_token_count or 0) + (usage.thoughts_token_count or 0)
                return response.parsed
            except errors.APIError as e:
                if e.code == 402:
                    raise QuotaExhausted("Prepaid credits used up") from e
                if e.code == 429 or (e.code or 0) >= 500:
                    wait = 15 * attempt
                    print(f"  API error {e.code}, retry {attempt}/{max_retries} in {wait}s")
                    time.sleep(wait)
                    continue
                raise
        raise QuotaExhausted("Still failing after retries")
