"""Main entry point for Research Summary Service daily execution."""

import asyncio
import logging
from datetime import datetime

from config import load_config, setup_logging
from email_sender import send_daily_report
from feeds_async import fetch_new_papers_async, mark_papers_processed_async
from llm import get_llm_provider
from paper_cache import get_cached_analysis, save_paper_analysis
from publication_summary import generate_publication_summary
from publications import load_publications
from validation import validate_config, validate_rss_feeds_at_startup

logger = logging.getLogger(__name__)


async def main():
    """Main execution flow."""
    # Setup logging first
    setup_logging()

    logger.info("=" * 70)
    logger.info("Research Summary Service - Daily Literature Update")
    logger.info(f"Started at: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}")
    logger.info("=" * 70)

    # Load and validate configuration
    logger.info("Loading and validating configuration...")
    config, env = load_config()

    # Validate all settings
    validation_errors = validate_config(config, env)
    if validation_errors:
        logger.error("Configuration validation failed:")
        for error in validation_errors:
            logger.error(f"  - {error}")
        raise ValueError("Please fix configuration errors before proceeding.")

    # Validate RSS feeds accessibility
    validate_rss_feeds_at_startup(config)

    logger.info(f"Monitoring {len(config.feeds)} RSS feeds")
    logger.info(f"Using {config.llm.provider} ({config.llm.model})")

    # Load user's publications
    logger.info("Loading your publications...")
    publications = load_publications(config)
    logger.info(f"Loaded {len(publications)} publications")

    # Generate publication summary using LLM
    logger.info("Generating research background summary...")
    llm_provider = get_llm_provider(config, env)
    publication_summary = generate_publication_summary(publications, llm_provider)

    # Fetch new papers from RSS feeds
    logger.info("Fetching new papers from RSS feeds...")
    new_papers = await fetch_new_papers_async(config)

    if not new_papers:
        logger.info("No new papers found. Exiting.")
        return

    # Check cache for previously analyzed papers
    logger.info(f"Checking cache for {len(new_papers)} papers...")
    cached_results = []
    papers_to_analyze = []

    for paper in new_papers:
        cached = get_cached_analysis(paper.url)
        if cached:
            # Use cached analysis
            cached_results.append(
                {
                    "paper": paper,
                    "relevance_score": cached["relevance_score"],
                    "summary": cached["summary"],
                    "key_findings": cached["key_findings"],
                    "published": paper.published,
                }
            )
        else:
            papers_to_analyze.append(paper)

    logger.info(f"Found {len(cached_results)} cached analyses")
    logger.info(f"Need to analyze {len(papers_to_analyze)} new papers")

    # Analyze uncached papers with LLM
    new_results = []
    if papers_to_analyze:
        logger.info(f"Analyzing {len(papers_to_analyze)} papers for relevance...")
        new_results = llm_provider.analyze_papers(
            papers=papers_to_analyze,
            publication_summary=publication_summary,
            keywords=config.keywords,
            batch_size=config.llm.batch_size,
            relevance_threshold=config.processing.relevance_threshold,
        )

        # Cache new results
        logger.info("Caching new LLM responses...")
        for result in new_results:
            save_paper_analysis(
                url=result["url"],
                source=result["source"],
                relevance_score=result["relevance_score"],
                summary=result["summary"],
                key_findings=result["key_findings"],
            )

    # Combine cached and new results
    relevant_papers = cached_results + new_results

    # Sort by relevance (descending) then by date (most recent first)
    relevant_papers.sort(key=lambda p: (-p["relevance_score"], -p["published"].timestamp()))

    # Mark all papers as processed (even if not relevant)
    await mark_papers_processed_async(new_papers)

    # Send email report
    logger.info("Generating and sending email report...")
    send_daily_report(relevant_papers, config, env)

    logger.info("=" * 70)
    logger.info(f"Completed at: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}")
    logger.info(f"Total papers analyzed: {len(new_papers)}")
    logger.info(f"Relevant papers found: {len(relevant_papers)}")
    logger.info("=" * 70)


if __name__ == "__main__":
    asyncio.run(main())
