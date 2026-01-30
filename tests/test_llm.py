"""Tests for LLM provider functionality."""

import pytest
import sys
import os
from unittest.mock import Mock, patch

# Add both directories to path
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "src"))
sys.path.insert(0, os.path.dirname(__file__))

from llm import get_llm_provider
from feeds import Paper
from test_utils import ConcreteLLMProvider


class TestSharedLLMMethods:
    """Test shared LLM provider methods."""

    def test_get_cache_key(self):
        """Test cache key generation."""
        provider = ConcreteLLMProvider("test-model", 1000)
        # Test the shared methods that don't require abstract implementation
        key1 = provider._get_cache_key("test prompt")
        key2 = provider._get_cache_key("another test prompt")

        assert key1 != key2
        assert len(key1) == 32  # MD5 hash length

    def test_parse_response_no_relevant_papers(self):
        """Test parsing when no relevant papers are found."""
        provider = ConcreteLLMProvider("test-model", 1000)
        papers = [
            Paper("Test 1", "Author", "Abstract", "http://example.com/1", None, "Test Feed"),
            Paper("Test 2", "Author", "Abstract", "http://example.com/2", None, "Test Feed"),
        ]

        result = provider._parse_response("NO RELEVANT PAPERS", papers)
        assert result == []

    def test_parse_response_valid_paper(self):
        """Test parsing of a valid paper response."""
        provider = ConcreteLLMProvider("test-model", 1000)
        papers = [
            Paper("Test 1", "Author", "Abstract", "http://example.com/1", None, "Test Feed"),
        ]

        response_text = """
        RELEVANT PAPER: Paper 1
        SCORE: 8
        SUMMARY: This is a test paper about important research.
        KEY FINDINGS:
        - Important finding 1
        - Important finding 2
        """

        result = provider._parse_response(response_text, papers)
        assert len(result) == 1
        assert result[0]["title"] == "Test 1"
        assert result[0]["relevance_score"] == 8
        assert "Important finding 1" in result[0]["key_findings"]


class TestLLMProviderFactory:
    """Test the LLM provider factory function."""

    def test_get_openai_provider(self, mock_config, mock_env):
        """Test OpenAI provider creation."""
        mock_config.llm.provider = "openai"
        mock_env.openai_api_key = "test-key"

        with patch("llm.OpenAIProvider") as mock_provider:
            provider = get_llm_provider(mock_config, mock_env)
            mock_provider.assert_called_once_with(
                api_key="test-key", model="gpt-3.5-turbo", max_tokens=1000
            )

    def test_get_anthropic_provider(self, mock_config, mock_env):
        """Test Anthropic provider creation."""
        mock_config.llm.provider = "anthropic"
        mock_env.anthropic_api_key = "test-key"

        with patch("llm.AnthropicProvider") as mock_provider:
            provider = get_llm_provider(mock_config, mock_env)
            mock_provider.assert_called_once_with(
                api_key="test-key", model="gpt-3.5-turbo", max_tokens=1000
            )

    def test_get_ollama_provider(self, mock_config, mock_env):
        """Test Ollama provider creation."""
        mock_config.llm.provider = "ollama"
        mock_config.llm.model = "llama3.2:3b"
        mock_config.llm.host = "http://localhost:11434"

        with patch("llm.OllamaProvider") as mock_provider:
            provider = get_llm_provider(mock_config, mock_env)
            mock_provider.assert_called_once_with(
                model="llama3.2:3b", host="http://localhost:11434", max_tokens=1000
            )

    def test_invalid_provider(self, mock_config, mock_env):
        """Test error handling for invalid provider."""
        mock_config.llm.provider = "invalid"

        with pytest.raises(ValueError, match="Unknown LLM provider: invalid"):
            get_llm_provider(mock_config, mock_env)

    def test_missing_api_key(self, mock_config, mock_env):
        """Test error handling for missing API keys."""
        mock_config.llm.provider = "openai"
        mock_env.openai_api_key = None

        with pytest.raises(ValueError, match="OPENAI_API_KEY not set in .env"):
            get_llm_provider(mock_config, mock_env)
