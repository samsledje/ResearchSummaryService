"""Main entry point for LitReport daily execution."""

from datetime import datetime

from config import load_config
from email_sender import send_daily_report
from feeds import fetch_new_papers, mark_papers_processed
from llm import get_llm_provider
from paper_cache import get_cached_analysis, save_paper_analysis
from publication_summary import generate_publication_summary
from publications import load_publications


def main():
    """Main execution flow."""
    print("=" * 70)
    print("LitReport - Daily Literature Update")
    print(f"Started at: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}")
    print("=" * 70)

    # Load configuration
    print("\n1. Loading configuration...")
    config, env = load_config()
    print(f"   Monitoring {len(config.feeds)} RSS feeds")
    print(f"   Using {config.llm.provider} ({config.llm.model})")

    # Load user's publications
    print("\n2. Loading your publications...")
    publications = load_publications(config)
    print(f"   Loaded {len(publications)} publications")

    # Generate publication summary using LLM
    print("\n3. Generating research background summary...")
    llm_provider = get_llm_provider(config, env)
    publication_summary = generate_publication_summary(publications, llm_provider)

    # Fetch new papers from RSS feeds
    print("\n4. Fetching new papers from RSS feeds...")
    new_papers = fetch_new_papers(config)

    if not new_papers:
        print("\nNo new papers found. Exiting.")
        return

    # Check cache for previously analyzed papers
    print(f"\n5. Checking cache for {len(new_papers)} papers...")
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

    print(f"   Found {len(cached_results)} cached analyses")
    print(f"   Need to analyze {len(papers_to_analyze)} new papers")

    # Analyze uncached papers with LLM
    new_results = []
    if papers_to_analyze:
        print(f"\n6. Analyzing {len(papers_to_analyze)} papers for relevance...")
        new_results = llm_provider.analyze_papers(
            papers=papers_to_analyze,
            publication_summary=publication_summary,
            keywords=config.keywords,
        )

        # Cache the new results
        print("   Caching new LLM responses...")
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
    mark_papers_processed(new_papers)

    # Send email report
    print("\n7. Generating and sending email report...")
    send_daily_report(relevant_papers, config, env)

    print("\n" + "=" * 70)
    print(f"Completed at: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}")
    print(f"Total papers analyzed: {len(new_papers)}")
    print(f"Relevant papers found: {len(relevant_papers)}")
    print("=" * 70)


if __name__ == "__main__":
    main()
