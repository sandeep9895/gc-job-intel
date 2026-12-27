"""LLM providers behind one small interface.

A provider turns (prompt, pydantic schema) into a validated schema object. Gemini is the default;
FakeProvider serves tests and local runs with no cloud access. Nothing here logs prompts or answers.
"""
import os
import time
from typing import Protocol

from pydantic import BaseModel


class ProviderError(Exception):
    """The model could not produce a valid answer after all retries."""


class LLMProvider(Protocol):
    name: str

    def ask(self, prompt: str, schema: type[BaseModel]) -> BaseModel: ...


class GeminiProvider:
    name = "gemini"

    def __init__(self, model=None, project=None, location="global", tries=3, client=None):
        self.model = model or os.environ.get("DEMO_MODEL", "gemini-3.8-flash")
        self.project = project or os.environ.get("GOOGLE_CLOUD_PROJECT", "gc-job-intel")
        self.location = location
        self.tries = tries
        self._client = client
        self.last_usage = None   # (input_tokens, output_tokens) of the last successful call, for cost reports

    def _get_client(self):
        if self._client is None:
            from google import genai   # imported late so tests and the fake provider need no cloud setup
            self._client = genai.Client(vertexai=True, project=self.project, location=self.location)
        return self._client

    def ask(self, prompt, schema):
        from google.genai import types
        config = types.GenerateContentConfig(
            temperature=0, response_mime_type="application/json", response_schema=schema)
        last = None
        for i in range(self.tries):
            try:
                r = self._get_client().models.generate_content(
                    model=self.model, contents=prompt, config=config)
                parsed = schema.model_validate_json(r.text)   # invalid JSON or wrong shape raises here
                u = getattr(r, "usage_metadata", None)
                self.last_usage = (getattr(u, "prompt_token_count", None) or 0,
                                   getattr(u, "candidates_token_count", None) or 0) if u else None
                return parsed
            except Exception as e:   # transient errors and invalid output are retried alike
                last = e
                if i < self.tries - 1:
                    time.sleep(2 ** i * 2)
        raise ProviderError(f"{self.name}: no valid answer after {self.tries} tries") from last


class FakeProvider:
    """Returns canned answers by schema class. Used by tests; never touches the network."""
    name = "fake"

    def __init__(self, answers):
        self.answers = answers          # {SchemaClass: object or callable(prompt) -> object}
        self.prompts = []

    def ask(self, prompt, schema):
        self.prompts.append(prompt)
        if schema not in self.answers:
            raise ProviderError(f"fake: no answer registered for {schema.__name__}")
        a = self.answers[schema]
        a = a(prompt) if callable(a) else a
        if isinstance(a, Exception):
            raise a
        return a


def default_provider() -> LLMProvider:
    kind = os.environ.get("DEMO_PROVIDER", "gemini")
    if kind == "gemini":
        return GeminiProvider()
    raise ValueError(f"unknown DEMO_PROVIDER {kind!r}")
