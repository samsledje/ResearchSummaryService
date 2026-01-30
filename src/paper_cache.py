"""
Per-paper LLM response caching.

This module provides granular caching of LLM analysis results for individual papers.
Unlike the batch-level prompt cache in llm.py, this cache stores results per paper URL,
allowing papers to be reused across runs even if they appear in different batches or feeds.

Cache Structure:
    paper_cache.json: {
        "https://arxiv.org/abs/1234.5678": {
            "relevance_score": 8,
            "summary": "Brief summary of the paper...",
            "key_findings": ["Finding 1", "Finding 2"],
            "timestamp": "2026-01-27T10:30:00",
            "source": "arXiv AI Feed"
        },
        ...
    }
"""

import json
from datetime import datetime
from pathlib import Path

CACHE_FILE = Path("data/paper_cache.json")


def load_paper_cache() -> dict[str, dict]:
    """
    Load the paper-level cache from disk.

    Returns:
        Dictionary mapping paper URLs to their cached analysis results.
        Returns empty dict if cache doesn't exist or is invalid.
    """
    if not CACHE_FILE.exists():
        return {}

    try:
        with open(CACHE_FILE) as f:
            return json.load(f)
    except (json.JSONDecodeError, OSError) as e:
        logger.warning(f"Could not load paper cache: {e}")
        return {}


def get_cached_analysis(url: str) -> dict | None:
    """
    Get cached LLM analysis for a specific paper URL.

    Args:
        url: The paper's URL (unique identifier)

    Returns:
        Dictionary with relevance_score, summary, key_findings if cached,
        None if not found in cache.
    """
    cache = load_paper_cache()
    return cache.get(url)


def save_paper_analysis(
    url: str, source: str, relevance_score: int, summary: str, key_findings: list[str]
) -> None:
    """
    Save LLM analysis result for a paper to the cache.

    Args:
        url: The paper's URL (unique identifier)
        source: The feed source name
        relevance_score: Relevance score (1-10) from LLM
        summary: Brief summary of the paper
        key_findings: List of key findings from the paper
    """
    cache = load_paper_cache()

    cache[url] = {
        "relevance_score": relevance_score,
        "summary": summary,
        "key_findings": key_findings,
        "source": source,
        "timestamp": datetime.now().isoformat(),
    }

    # Ensure data directory exists
    CACHE_FILE.parent.mkdir(exist_ok=True)

    with open(CACHE_FILE, "w") as f:
        json.dump(cache, f, indent=2)


def clear_paper_cache() -> None:
    """
    Delete the paper cache file.

    Useful for forcing fresh LLM analysis of all papers.
    """
    if CACHE_FILE.exists():
        CACHE_FILE.unlink()
        logger.info(f"Deleted paper cache: {CACHE_FILE}")
    else:
        logger.info(f"No paper cache to delete: {CACHE_FILE}")


def get_cache_stats() -> dict:
    """
    Get statistics about the paper cache.

    Returns:
        Dictionary with cache size, oldest entry, newest entry.
    """
    cache = load_paper_cache()

    if not cache:
        return {
            "total_papers": 0,
            "oldest_entry": None,
            "newest_entry": None,
        }

    timestamps = [datetime.fromisoformat(entry["timestamp"]) for entry in cache.values()]

    return {
        "total_papers": len(cache),
        "oldest_entry": min(timestamps).isoformat(),
        "newest_entry": max(timestamps).isoformat(),
    }
