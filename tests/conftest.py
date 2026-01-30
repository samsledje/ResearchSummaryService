"""Test configuration for pytest."""

import pytest


@pytest.fixture
def mock_config():
    """Create a mock configuration for testing."""
    from config import (
        Config,
        FeedConfig,
        UserConfig,
        PublicationsConfig,
        LLMConfig,
        EmailConfig,
        ProcessingConfig,
    )

    return Config(
        user=UserConfig(name="Test User", email="test@example.com"),
        feeds=[
            FeedConfig(name="Test Feed", url="http://example.com/rss"),
        ],
        keywords=["test", "research"],
        publications=PublicationsConfig(
            google_scholar_url="https://scholar.google.com/test",
            website_url="https://example.com/publications",
            manual_list=["Test Publication"],
        ),
        llm=LLMConfig(provider="openai", model="gpt-3.5-turbo", max_tokens=1000, batch_size=5),
        email=EmailConfig(
            smtp_server="smtp.example.com",
            smtp_port=587,
            from_address="test@example.com",
            subject="Test Report - {date}",
        ),
        processing=ProcessingConfig(days_to_check=1),
    )


@pytest.fixture
def mock_env():
    """Create mock environment settings for testing."""
    from config import EnvSettings

    return EnvSettings(
        anthropic_api_key="test-anthropic-key",
        openai_api_key="test-openai-key",
        smtp_username="test@example.com",
        smtp_password="test-password",
        email_from="test@example.com",
    )
