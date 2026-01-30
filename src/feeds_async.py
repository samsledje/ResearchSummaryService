"""Async RSS feed parsing and paper tracking."""

import asyncio
import json
import logging
from dataclasses import dataclass
from datetime import datetime, timedelta

import aiofiles
import aiohttp
import feedparser

from config import Config, get_data_dir
from feeds import Paper  # Reuse the Paper dataclass

logger = logging.getLogger(__name__)


async def fetch_new_papers_async(config: Config) -> list[Paper]:
    """
    Fetch papers from RSS feeds asynchronously.

    Args:
        config: Configuration object

    Returns:
        List of new Paper objects not yet processed
    """
    cutoff_date = datetime.now() - timedelta(days=config.processing.days_to_check)

    # Create async HTTP session
    timeout = aiohttp.ClientTimeout(total=30, connect=10)

    async with aiohttp.ClientSession(timeout=timeout) as session:
        # Fetch from all feeds concurrently
        tasks = [
            _parse_feed_async(session, feed_config.url, feed_config.name, cutoff_date)
            for feed_config in config.feeds
        ]

        logger.info(f"Fetching papers from {len(config.feeds)} RSS feeds concurrently...")
        results = await asyncio.gather(*tasks, return_exceptions=True)

        all_papers = []
        for i, result in enumerate(results):
            if isinstance(result, Exception):
                logger.error(f"Feed {config.feeds[i].name} failed: {result}")
            else:
                all_papers.extend(result)
                logger.info(f"  Found {len(result)} recent papers from {config.feeds[i].name}")

    # Filter out already processed papers
    processed_urls = _load_processed_papers()
    new_papers = [p for p in all_papers if p.url not in processed_urls]

    logger.info(f"Total new papers to process: {len(new_papers)}")
    return new_papers


async def _parse_feed_async(
    session: aiohttp.ClientSession, feed_url: str, feed_name: str, cutoff_date: datetime
) -> list[Paper]:
    """
    Parse a single RSS feed asynchronously.

    Args:
        session: aiohttp session
        feed_url: URL of the RSS feed
        feed_name: Name of the feed for tracking
        cutoff_date: Only return papers published after this date

    Returns:
        List of Paper objects
    """
    try:
        async with session.get(feed_url) as response:
            content = await response.text()

        # Parse RSS content (feedparser is sync)
        feed = feedparser.parse(content)
        papers = []

        for entry in feed.entries:
            # Parse publication date
            published = _parse_date(entry)
            if not published or published < cutoff_date:
                continue

            # Extract paper information
            title = entry.get("title", "").strip()
            authors = _extract_authors(entry)
            abstract = _extract_abstract(entry)
            url = entry.get("link", "")

            if title and url:
                paper = Paper(
                    title=title,
                    authors=authors,
                    abstract=abstract,
                    url=url,
                    published=published,
                    source=feed_name,
                )
                papers.append(paper)

        return papers

    except Exception as e:
        logger.error(f"Error parsing feed {feed_name}: {e}")
        return []


def _parse_date(entry) -> datetime:
    """Parse publication date from feed entry."""
    # Try different date fields
    for date_field in ["published_parsed", "updated_parsed", "created_parsed"]:
        if hasattr(entry, date_field):
            time_struct = getattr(entry, date_field)
            if time_struct:
                return datetime(*time_struct[:6])

    # Fallback to current time if no date found
    return datetime.now()


def _extract_authors(entry) -> str:
    """Extract author names from feed entry."""
    # arXiv style
    if hasattr(entry, "author"):
        return entry.author

    # Some feeds have authors list
    if hasattr(entry, "authors"):
        names = [a.get("name", "") for a in entry.authors]
        return ", ".join(filter(None, names))

    return "Unknown"


def _extract_abstract(entry) -> str:
    """Extract abstract/summary from feed entry."""
    # Try summary field
    if hasattr(entry, "summary"):
        return entry.summary.strip()

    # Try description
    if hasattr(entry, "description"):
        return entry.description.strip()

    # Some feeds have content
    if hasattr(entry, "content"):
        return entry.content[0].value.strip() if entry.content else ""

    return ""


def _load_processed_papers() -> set:
    """Load set of already processed paper URLs."""
    processed_file = get_data_dir() / "processed.json"

    if not processed_file.exists():
        return set()

    try:
        with open(processed_file) as f:
            data = json.load(f)
        return set(data.get("urls", []))
    except Exception as e:
        logger.warning(f"Failed to load processed papers: {e}")
        return set()


async def mark_papers_processed_async(papers: list[Paper]):
    """
    Mark papers as processed to avoid re-analyzing (async for future use).

    Args:
        papers: List of papers to mark as processed
    """
    processed_file = get_data_dir() / "processed.json"
    processed_urls = _load_processed_papers()

    # Add new URLs
    for paper in papers:
        processed_urls.add(paper.url)

    # Save back to file
    data = {"timestamp": datetime.now().isoformat(), "urls": list(processed_urls)}

    # Use aiofiles for async file writing (though for this small file, sync is fine)
    async with aiofiles.open(processed_file, "w") as f:
        await f.write(json.dumps(data, indent=2))

    logger.info(f"Marked {len(papers)} papers as processed")
