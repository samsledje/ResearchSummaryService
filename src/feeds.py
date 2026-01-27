"""RSS feed parsing and paper tracking."""

import json
from dataclasses import dataclass
from datetime import datetime, timedelta

import feedparser

from config import Config, get_data_dir


@dataclass
class Paper:
    """Represents a scientific paper from RSS feed."""

    title: str
    authors: str
    abstract: str
    url: str
    published: datetime
    source: str  # Feed name

    def to_dict(self) -> dict:
        """Convert to dictionary for JSON serialization."""
        return {
            "title": self.title,
            "authors": self.authors,
            "abstract": self.abstract,
            "url": self.url,
            "published": self.published.isoformat(),
            "source": self.source,
        }

    @classmethod
    def from_dict(cls, data: dict) -> "Paper":
        """Create Paper from dictionary."""
        return cls(
            title=data["title"],
            authors=data["authors"],
            abstract=data["abstract"],
            url=data["url"],
            published=datetime.fromisoformat(data["published"]),
            source=data["source"],
        )


def fetch_new_papers(config: Config) -> list[Paper]:
    """
    Fetch new papers from RSS feeds.

    Args:
        config: Configuration object

    Returns:
        List of new Paper objects not yet processed
    """
    all_papers = []
    cutoff_date = datetime.now() - timedelta(days=config.processing.days_to_check)

    # Fetch from each feed
    for feed_config in config.feeds:
        print(f"Fetching papers from {feed_config.name}...")
        try:
            papers = _parse_feed(feed_config.url, feed_config.name, cutoff_date)
            all_papers.extend(papers)
            print(f"  Found {len(papers)} recent papers")
        except Exception as e:
            print(f"  Failed to fetch {feed_config.name}: {e}")
            raise

    # Filter out already processed papers
    processed_urls = _load_processed_papers()
    new_papers = [p for p in all_papers if p.url not in processed_urls]

    print(f"\nTotal new papers to process: {len(new_papers)}")
    return new_papers


def mark_papers_processed(papers: list[Paper]):
    """
    Mark papers as processed to avoid re-analyzing.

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
    with open(processed_file, "w") as f:
        json.dump(data, f, indent=2)

    print(f"Marked {len(papers)} papers as processed")


def _parse_feed(feed_url: str, feed_name: str, cutoff_date: datetime) -> list[Paper]:
    """
    Parse a single RSS feed.

    Args:
        feed_url: URL of the RSS feed
        feed_name: Name of the feed for tracking
        cutoff_date: Only return papers published after this date

    Returns:
        List of Paper objects
    """
    feed = feedparser.parse(feed_url)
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
        print(f"Failed to load processed papers: {e}")
        return set()
