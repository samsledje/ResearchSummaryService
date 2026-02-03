"""Input validation utilities for Research Summary Service configuration."""

import logging
import re
from urllib.error import URLError
from urllib.parse import urlparse
from urllib.request import urlopen

logger = logging.getLogger(__name__)


def validate_url(url: str) -> bool:
    """Validate URL format and accessibility."""
    if not url:
        return False

    try:
        parsed = urlparse(url)
        return bool(parsed.scheme and parsed.netloc)
    except Exception:
        return False


def validate_rss_feed(feed_url: str, feed_name: str) -> bool:
    """Validate RSS feed accessibility."""
    if not validate_url(feed_url):
        logger.error(f"Invalid RSS feed URL format: {feed_url}")
        return False

    try:
        logger.info(f"Testing RSS feed accessibility: {feed_name}")
        with urlopen(feed_url, timeout=10) as response:
            if response.status == 200:
                content = response.read(1024).decode("utf-8", errors="ignore")
                # Basic RSS format check
                if (
                    "<rss" in content.lower()
                    or "<feed" in content.lower()
                    or "<rdf" in content.lower()
                ):
                    logger.info(f"✓ RSS feed {feed_name} is accessible")
                    return True
                else:
                    logger.warning(f"RSS feed {feed_name} doesn't appear to be valid RSS format")
                    return False
            else:
                logger.warning(f"RSS feed {feed_name} returned status {response.status}")
                return False
    except URLError as e:
        logger.error(f"Cannot access RSS feed {feed_name}: {e}")
        return False
    except Exception as e:
        logger.error(f"Unexpected error validating RSS feed {feed_name}: {e}")
        return False


def validate_email_format(email: str) -> bool:
    """Validate email address format."""
    pattern = r"^[a-zA-Z0-9._%+-]+@[a-zA-Z0-9.-]+\.[a-zA-Z]{2,}$"
    return bool(re.match(pattern, email))


def validate_api_key_length(key: str | None, provider: str) -> bool:
    """Validate API key length format."""
    if not key:
        return False

    # Basic length validation - different APIs have different key lengths
    if provider == "anthropic":
        return len(key) >= 50  # Anthropic keys are quite long
    elif provider == "openai":
        return len(key) >= 40  # OpenAI keys are shorter
    else:
        return len(key) >= 20  # Minimum reasonable length


def validate_config(config, env) -> list[str]:
    """Validate all configuration settings."""
    errors = []

    # Validate email configuration
    if not config.email.from_address:
        errors.append("EMAIL_FROM environment variable not set")
    elif not validate_email_format(config.email.from_address):
        errors.append(f"Invalid email format: {config.email.from_address}")

    if not env.smtp_username:
        errors.append("SMTP_USERNAME environment variable not set")
    if not env.smtp_password:
        errors.append("SMTP_PASSWORD environment variable not set")

    # Validate LLM configuration
    if config.llm.provider == "anthropic":
        if not validate_api_key_length(env.anthropic_api_key, "anthropic"):
            errors.append("ANTHROPIC_API_KEY not set or invalid format")
    elif config.llm.provider == "openai":
        if not validate_api_key_length(env.openai_api_key, "openai"):
            errors.append("OPENAI_API_KEY not set or invalid format")
    elif config.llm.provider == "ollama":
        # Ollama doesn't need API key, but we validate server connectivity later
        pass
    else:
        errors.append(f"Unknown LLM provider: {config.llm.provider}")

    # Validate RSS feeds
    if not config.feeds:
        errors.append("No RSS feeds configured")
    else:
        for feed in config.feeds:
            if not validate_rss_feed(feed.url, feed.name):
                errors.append(f"RSS feed validation failed: {feed.name} ({feed.url})")

    # Validate keywords
    if not config.keywords:
        errors.append("No research keywords configured")

    return errors


def validate_rss_feeds_at_startup(config) -> None:
    """Validate RSS feeds at startup with better error handling."""
    logger.info("Validating RSS feeds...")
    valid_feeds = []

    for feed in config.feeds:
        if validate_rss_feed(feed.url, feed.name):
            valid_feeds.append(feed)
        else:
            logger.warning(f"Removing invalid RSS feed: {feed.name}")

    if not valid_feeds:
        raise ValueError("No valid RSS feeds found. Please check your configuration.")

    # Update config to only include valid feeds
    config.feeds = valid_feeds
    logger.info(f"✓ {len(valid_feeds)} RSS feeds validated successfully")
