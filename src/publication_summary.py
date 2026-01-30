"""
Generate and cache LLM-based summaries of user's publications.

This module creates a concise research background summary from all user publications,
caches it alongside the publications data, and regenerates when publications change.
The summary is used as context when analyzing new papers, reducing token usage.
"""

import hashlib
import json
import logging
from pathlib import Path

logger = logging.getLogger(__name__)

SUMMARY_CACHE_FILE = Path("data/publication_summary.json")


def _hash_publications(publications: list[str]) -> str:
    """
    Generate a hash of the publications list for cache validation.

    Args:
        publications: List of publication titles

    Returns:
        MD5 hash of the sorted publications list
    """
    sorted_pubs = sorted(publications)
    pub_string = "\n".join(sorted_pubs)
    return hashlib.md5(pub_string.encode()).hexdigest()


def load_summary_cache(publications: list[str]) -> str | None:
    """
    Load cached publication summary if it matches current publications.

    Args:
        publications: List of publication titles

    Returns:
        Cached summary if valid, None if cache miss or invalid
    """
    if not SUMMARY_CACHE_FILE.exists():
        return None

    try:
        with open(SUMMARY_CACHE_FILE) as f:
            cache = json.load(f)

        current_hash = _hash_publications(publications)
        if cache.get("publications_hash") == current_hash:
            logger.info("Using cached publication summary")
            return cache.get("summary")
        else:
            logger.info("Publications changed, will regenerate summary")
            return None
    except (json.JSONDecodeError, OSError) as e:
        logger.warning(f"Could not load summary cache: {e}")
        return None


def save_summary_cache(publications: list[str], summary: str) -> None:
    """
    Save publication summary to cache with hash for validation.

    Args:
        publications: List of publication titles
        summary: LLM-generated summary of research background
    """
    cache = {
        "publications_hash": _hash_publications(publications),
        "summary": summary,
        "publication_count": len(publications),
    }

    SUMMARY_CACHE_FILE.parent.mkdir(exist_ok=True)

    with open(SUMMARY_CACHE_FILE, "w") as f:
        json.dump(cache, f, indent=2)

    logger.info(f"Saved publication summary ({len(publications)} papers)")


def generate_publication_summary(publications: list[str], llm_provider) -> str:
    """
    Generate a concise research background summary using LLM.

    Args:
        publications: List of publication titles
        llm_provider: LLM provider instance (Anthropic or OpenAI)

    Returns:
        Concise summary of research interests and expertise
    """
    # Check cache first
    cached = load_summary_cache(publications)
    if cached:
        return cached

    logger.info(f"Generating publication summary for {len(publications)} papers...")

    # Build prompt for summarization
    prompt = _build_summary_prompt(publications)

    # Generate summary using LLM
    summary = llm_provider.generate_summary(prompt)

    # Cache the result
    save_summary_cache(publications, summary)

    return summary


def _build_summary_prompt(publications: list[str]) -> str:
    """
    Build the prompt for generating publication summary.

    Args:
        publications: List of publication titles

    Returns:
        Formatted prompt string
    """
    pub_list = "\n".join(f"{i + 1}. {title}" for i, title in enumerate(publications))

    prompt = f"""Based on these publication titles, provide a concise 3-4 sentence summary of the researcher's expertise, research interests, and areas of focus. This will be used to identify relevant new papers.

Publications:
{pub_list}

Provide a focused summary that captures:
1. Main research areas and methodologies
2. Key domains of expertise
3. Specific topics or problems of interest

Summary:"""

    return prompt
