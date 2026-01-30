"""Test utilities and concrete implementations for testing."""

from llm import BaseLLMProvider


class ConcreteLLMProvider(BaseLLMProvider):
    """Concrete LLM provider implementation for testing."""

    def __init__(self, model: str, max_tokens: int):
        super().__init__(model, max_tokens)
        # Initialize abstract methods with dummy implementations for testing
        self._cached_responses = {}

    def analyze_papers(self, papers, publication_summary, keywords, *, batch_size: int = 10):
        """Dummy implementation for testing - returns empty list."""
        return []

    def generate_summary(self, prompt: str) -> str:
        """Dummy implementation for testing - returns test summary."""
        return "test summary"

    def _build_prompt(self, papers, publication_summary, keywords):
        """Cache prompt building for testing."""
        # Create a simple cache key for testing
        content = f"Test prompt with {len(papers)} papers"
        return f"cache_key_{hash(content)}"
