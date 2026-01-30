"""Publication management - fetch and cache user's publications."""

import json
import logging
from datetime import datetime, timedelta
from pathlib import Path

import requests
from bs4 import BeautifulSoup
from scholarly import scholarly

from config import Config, get_data_dir

logger = logging.getLogger(__name__)


def load_publications(config: Config) -> list[str]:
    """
    Load user's publications with caching.

    Tries in order:
    1. Load from cache if recent (< 7 days old)
    2. Fetch from Google Scholar
    3. Fetch from website URL
    4. Use manual list

    Args:
        config: Configuration object

    Returns:
        List of publication titles
    """
    cache_file = get_data_dir() / "publications.json"

    # Try to load from cache first
    publications = _load_from_cache(cache_file)
    if publications:
        logger.info(f"Loaded {len(publications)} publications from cache")
        return publications

    # Try Google Scholar
    if config.publications.google_scholar_url:
        try:
            publications = _fetch_from_google_scholar(config.publications.google_scholar_url)
            if publications:
                _save_to_cache(cache_file, publications)
                logger.info(f"Fetched {len(publications)} publications from Google Scholar")
                return publications
        except Exception as e:
            logger.warning(f"Failed to fetch from Google Scholar: {e}")

    # Try website URL
    if config.publications.website_url:
        try:
            publications = _fetch_from_website(config.publications.website_url)
            if publications:
                _save_to_cache(cache_file, publications)
                logger.info(f"Fetched {len(publications)} publications from website")
                return publications
        except Exception as e:
            logger.warning(f"Failed to fetch from website: {e}")

    # Fall back to manual list
    if config.publications.manual_list:
        publications = config.publications.manual_list
        _save_to_cache(cache_file, publications)
        logger.info(f"Using {len(publications)} publications from manual list")
        return publications

    raise ValueError(
        "No publications found. Configure google_scholar_url, website_url, or manual_list in config.yaml"
    )


def _load_from_cache(cache_file: Path, max_age_days: int = 7) -> list[str]:
    """Load publications from cache if recent enough."""
    if not cache_file.exists():
        return []

    try:
        with open(cache_file) as f:
            data = json.load(f)

        # Check cache age
        cached_date = datetime.fromisoformat(data["timestamp"])
        if datetime.now() - cached_date > timedelta(days=max_age_days):
            logger.info("Cache is too old, will refresh")
            return []

        return data["publications"]
    except Exception as e:
        logger.warning(f"Failed to load cache: {e}")
        return []


def _save_to_cache(cache_file: Path, publications: list[str]):
    """Save publications to cache."""
    data = {"timestamp": datetime.now().isoformat(), "publications": publications}
    with open(cache_file, "w") as f:
        json.dump(data, f, indent=2)


def _fetch_from_google_scholar(scholar_url: str) -> list[str]:
    """
    Fetch publications from Google Scholar.

    Args:
        scholar_url: Google Scholar profile URL

    Returns:
        List of publication titles
    """
    # Extract author ID from URL
    if "user=" not in scholar_url:
        raise ValueError("Invalid Google Scholar URL - must contain user= parameter")

    user_id = scholar_url.split("user=")[1].split("&")[0]

    # Fetch author profile
    author = scholarly.search_author_id(user_id)
    author = scholarly.fill(author, sections=["publications"])

    # Extract publication titles
    publications = []
    for pub in author.get("publications", []):
        title = pub.get("bib", {}).get("title", "")
        if title:
            publications.append(title)

    return publications


def _fetch_from_website(website_url: str) -> list[str]:
    """
    Fetch publications from a website URL.

    This is a best-effort attempt to extract paper titles from an HTML page.
    It looks for common patterns but may need customization.

    Args:
        website_url: URL to publications page

    Returns:
        List of publication titles
    """
    response = requests.get(website_url, timeout=10)
    response.raise_for_status()

    soup = BeautifulSoup(response.content, "html.parser")

    publications = []

    # Try common patterns for publication titles
    # Pattern 1: Look for <h3>, <h4> tags (common for paper titles)
    for tag in soup.find_all(["h3", "h4", "h5"]):
        text = tag.get_text(strip=True)
        if text and len(text) > 20:  # Likely a paper title
            publications.append(text)

    # Pattern 2: Look for elements with classes containing 'title' or 'paper'
    if not publications:
        for tag in soup.find_all(
            class_=lambda x: x and ("title" in x.lower() or "paper" in x.lower())
        ):
            text = tag.get_text(strip=True)
            if text and len(text) > 20:
                publications.append(text)

    # Pattern 3: Look for <li> items that might be publications
    if not publications:
        for li in soup.find_all("li"):
            text = li.get_text(strip=True)
            if text and len(text) > 30 and len(text) < 300:  # Reasonable title length
                publications.append(text)

    return publications
