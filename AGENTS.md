# Research Summary Service - Agent Development Documentation

This document captures the development history, architecture decisions, and implementation details for the Research Summary Service (RSS) project. It serves as a guide for AI agents and developers working on this codebase.

## Project Overview

**Research Summary Service (RSS)** is an AI-powered scientific literature monitoring tool that:

- Scrapes RSS feeds for new scientific papers daily
- Uses LLMs to identify papers relevant to the user's research
- Sends formatted email summaries with the most relevant papers
- Maintains local HTML archives of reports

## Architecture & Design Principles

### Core Philosophy: KISS (Keep It Simple, Stupid)

The codebase prioritizes simplicity, readability, and maintainability over premature optimization. Key principles:

1. **Configuration-driven**: All settings in `config.yaml`, secrets in `.env`
2. **Single responsibility**: Each module has a clear, focused purpose
3. **Fail loudly during development**: Raise errors to surface issues quickly
4. **Minimal dependencies**: Only essential libraries, no over-engineering
5. **Easy to understand**: Code should be readable by future maintainers

### Technology Choices

- **Python 3.10+**: Modern Python features (type hints, pattern matching)
- **uv**: Fast, modern dependency management (replaces pip/poetry)
- **ruff**: All-in-one linter and formatter (replaces black, isort, flake8)
- **Pydantic**: Configuration validation and settings management
- **No database**: Simple JSON files for caching and state tracking

## Project Structure

```
ResearchSummaryService/
├── config.yaml              # User configuration (feeds, keywords, settings)
├── .env                     # Secrets (API keys, SMTP credentials)
├── pyproject.toml           # Project metadata and dependencies
├── Makefile                 # Common development tasks (setup, run, clean, etc.)
├── README.md                # User-facing documentation
├── AGENTS.md               # This file - development documentation
│
├── src/
│   ├── main.py             # Orchestrator - ties everything together
│   ├── config.py           # Configuration loading with Pydantic
│   ├── publications.py     # Fetch user's publications (3-tier fallback)
│   ├── publication_summary.py  # LLM-based publication summarization
│   ├── feeds_async.py      # Async RSS parsing and duplicate tracking
│   ├── feeds.py            # RSS Paper dataclass (legacy sync module)
│   ├── llm.py              # LLM provider abstraction layer
│   ├── paper_cache.py      # Per-paper LLM response caching
│   ├── validation.py       # Config and feed validation
│   └── email_sender.py     # Email generation and HTML reports
│
├── .github/
│   └── workflows/
│       └── daily-digest.yml  # GitHub Actions automation workflow
│
├── data/                   # Generated at runtime
│   ├── publications.json   # Cached publications (7-day TTL)
│   ├── publication_summary.json  # LLM summary of research background
│   ├── processed.json      # Tracking processed paper URLs
│   ├── paper_cache.json    # Per-paper LLM analysis results
│   └── llm_cache/          # Cached LLM responses by prompt hash (batch-level)
│
└── reports/                # Generated at runtime
    └── rss_*.html          # HTML reports (7-day retention)
```

## Module Details

### 1. Configuration System (`config.py`)

**Purpose**: Load and validate all configuration from YAML and environment variables.

**Key Features**:

- Pydantic models for type safety and validation
- Separate models for each config section (User, Feeds, LLM, Email, etc.)
- Environment variables loaded via `python-dotenv`
- Factory function `load_config()` returns tuple of (Config, EnvSettings)

**Design Decision**: Keep secrets in `.env`, user preferences in `config.yaml`. This allows versioning config.yaml while keeping .env gitignored.

### 2. Paper-Level Cache (`paper_cache.py`)

**Purpose**: Store and retrieve LLM analysis results for individual papers.

**Key Features**:

- Granular caching: One entry per paper URL
- Stores relevance score, summary, key findings, timestamp
- Complementary to batch-level LLM cache in `llm.py`
- Prevents re-analyzing same paper across runs or feeds

**Architecture**:

```python
paper_cache.json: {
    "https://arxiv.org/abs/1234.5678": {
        "relevance_score": 8,
        "summary": "Brief summary...",
        "key_findings": ["Finding 1", "Finding 2"],
        "timestamp": "2026-01-27T10:30:00",
        "source": "arXiv AI Feed"
    }
}
```

**Functions**:

- `load_paper_cache()`: Load entire cache from disk
- `get_cached_analysis(url)`: Get cached result for specific paper
- `save_paper_analysis(...)`: Save new analysis to cache
- `clear_paper_cache()`: Delete cache file
- `get_cache_stats()`: Return cache statistics (size, age range)

**Design Decision**: Two-tier caching strategy:

1. **Paper-level cache** (`paper_cache.json`): Reuse results for same paper across runs
2. **Batch-level cache** (`llm_cache/`): Avoid re-analyzing identical batches during development

This prevents duplicate API costs when:

- Same paper appears in multiple feeds
- Paper is re-encountered in future runs
- Developer iterates on downstream code

### 3. Publication Summarization (`publication_summary.py`)

**Purpose**: Generate and cache LLM-based summaries of all user publications.

**Key Features**:

- Summarizes ALL publications (not limited to 10)
- Uses LLM to create concise research background (3-4 sentences)
- Caches summary with hash validation
- Regenerates when publications list changes
- Reduces token usage in paper analysis prompts

**Architecture**:

```python
publication_summary.json: {
    "publications_hash": "abc123...",
    "summary": "The researcher focuses on...",
    "publication_count": 47
}
```

**Functions**:

- `generate_publication_summary(publications, llm_provider)`: Main entry point
- `load_summary_cache(publications)`: Load cached summary if hash matches
- `save_summary_cache(publications, summary)`: Save new summary with hash
- `_hash_publications(publications)`: MD5 hash of sorted publication list
- `_build_summary_prompt(publications)`: Build LLM prompt for summarization

**Design Decision**: Token efficiency and completeness

**Old Approach**: Send first 10 publication titles (raw text)

- Limited context: Missing most publications
- High token cost: Repeated in every batch prompt
- Lost information: Truncated publication list

**New Approach**: LLM-generated summary of ALL publications

- Complete context: Uses entire publication history
- Lower token cost: Concise summary vs. raw title list
- Cached: Generated once when publications change
- Better relevance: LLM extracts research themes/expertise

### 4. Publication Management (`publications.py`)

**Purpose**: Fetch user's publication list with intelligent fallback chain.

**Fallback Chain** (in order):

1. **Cache**: Load from `data/publications.json` if < 7 days old
2. **Google Scholar**: Scrape using `scholarly` library
3. **Website URL**: Parse HTML from user's publication page
4. **Manual List**: Use hardcoded list from `config.yaml`

**Caching Strategy**:

- 7-day cache to minimize Scholar scraping (rate-limited)
- Cache stores timestamp and publication list as JSON
- Invalid/expired cache triggers fresh fetch

**Website Scraping**:

- Best-effort HTML parsing (no user-specific selectors)
- Looks for common patterns: h3/h4/h5 tags, classes with "title" or "paper"
- Falls back to li elements if no headings found

### 5. RSS Feed Parsing (`feeds.py`)

**Purpose**: Fetch papers from RSS feeds and track which have been processed.

**Paper Dataclass**:

- Title, authors, abstract, URL, published date, source
- Serializable to/from JSON for caching

**Duplicate Prevention**:

- Tracks processed paper URLs in `data/processed.json`
- Only returns papers not yet analyzed
- Persists across runs to avoid re-analyzing same papers

**Date Handling**:

- Configurable lookback window (`processing.days_to_check`)
- Handles various RSS date formats (published_parsed, updated_parsed, etc.)
- Defaults to current time if no date found

### 6. LLM Provider Layer (`llm.py`)

**Purpose**: Abstract LLM interactions to support multiple providers.

**Architecture**:

- `LLMProvider` abstract base class
- `AnthropicProvider` and `OpenAIProvider` implementations
- Factory function `get_llm_provider()` returns correct provider based on config

**Key Features**:

1. **Batching**: Papers split into groups of 10 to avoid token limits
   - Prevents context overflow errors
   - Processes large feeds efficiently
   - Independent batches can fail without losing all work

2. **Prompt Caching**:
   - Cache key = MD5 hash of full prompt
   - Saves to `data/llm_cache/{hash}.json`
   - Critical for development iteration (avoid repeated API costs)
   - Identical batches use cached results

3. **Structured Prompting**:
   - System: "You are a research assistant..."
   - User background: LLM-generated publication summary + keywords
   - Task: Identify relevant papers with score >= 6
   - Format: Structured output (paper number, score, summary, key findings)

4. **Response Parsing**:
   - Splits on "RELEVANT PAPER:" markers
   - Extracts paper number, score, summary, key findings
   - Robust error handling for malformed sections
   - Returns list of dicts with standardized keys

**Token Management**:

- Abstract truncation: 300 chars (reduced from 500 for token limits)
- Publication summary: LLM-generated concise background (replaces raw title list)
- Max tokens per response: 4096 (configurable in config.yaml)
- Batch size: 10 papers (optimal for LLM attention span - they get "lazy" beyond this)
- Relevance threshold: 6 (configurable, filters response parsing)

### 7. Email & Reporting (`email_sender.py`)

**Purpose**: Generate and send formatted email reports, maintain HTML archives.

**Email Generation**:

- HTML email with embedded CSS (no external stylesheets)
- Plain text fallback for email clients without HTML support
- Jinja2 templates for dynamic content

**HTML Report Strategy**:

- **Always** generate HTML file (not just on email failure)
- Saved to `reports/rss_{timestamp}.html`
- Automatic cleanup: Delete reports older than 7 days
- Provides local archive for reference

**Styling**:

- Paper titles: 22px, font-weight 900, dark color (#1a252f)
- Clear visual separation between papers
- Relevance score badges (colored, inline)
- Responsive design (max-width: 800px)

**SMTP Configuration**:

- Gmail requires app-specific password (not regular password)
- Must have 2FA enabled
- SMTP_USERNAME = full email address
- SMTP_PASSWORD = 16-character app password (no spaces)

**Error Handling**:

- Email failure doesn't stop report generation
- Prints report path on failure for manual access
- Re-raises exception after saving (fail loudly during development)

### 8. Main Orchestrator (`main.py`)

**Purpose**: Coordinate all modules in the daily execution flow.

**Execution Flow**:

1. Load configuration (config + env)
2. Load user's publications (with fallback chain)
3. **Generate publication summary** using LLM (cached)
4. Fetch new papers from RSS feeds
5. **Check paper cache** for previously analyzed papers
6. Analyze uncached papers with LLM (batched, using publication summary)
7. **Cache new LLM results** at paper level
8. **Sort papers** by relevance (descending) then date (newest first)
9. Mark papers as processed
10. Generate and send email report
11. Save HTML report and cleanup old reports

**Sorting Logic**:

```python
relevant_papers.sort(key=lambda p: (-p["relevance_score"], -p["published"].timestamp()))
```

- Primary: Relevance score (highest first)
- Secondary: Publication date (most recent first)
- Example order: 10-today, 10-yesterday, 9-today, 9-last-week, 8-today...

**Paper Cache Integration**:

Before sending papers to the LLM:

1. Check `paper_cache.json` for each paper URL
2. Use cached analysis if found (skip LLM API call)
3. Send only uncached papers to LLM
4. Save new LLM results to paper cache
5. Merge cached and new results for final report

This significantly reduces API costs when:

- Same paper appears in multiple feeds
- Papers are re-encountered in future runs
- Testing or iterating on downstream code

## Key Implementation Decisions

### Why JSON for State, Not a Database?

**Rationale**: Simple file-based storage is sufficient for single-user tool

- No concurrent access concerns
- Easy to inspect and debug
- No database server to manage
- Simple backups (just copy files)
- Can version control if needed

**Files**:

- `publications.json`: Cached pub list (small, ~KB)
- `publication_summary.json`: LLM summary of research background
- `processed.json`: Set of URLs (grows slowly, ~KB/month)
- `paper_cache.json`: LLM analysis per URL (grows with unique papers)
- `llm_cache/{hash}.json`: One file per unique prompt (grows with unique batches)

### Why Cache LLM Responses?

**Critical for Development**:

- Iterating on email formatting shouldn't cost API credits
- Debugging downstream code doesn't require re-analysis
- Testing with same papers is free after first run
- Can replay scenarios without re-fetching feeds
- Publication summary cached until publications change

**Cache Invalidation**:

- Batch cache: Prompt changes (new keywords, publication summary) create new hash
- Publication summary cache: Invalidated when publications list changes (MD5 hash)

### Why Batch Papers in Groups of 10?

LLM Attention Span Limitation**:

- LLMs exhibit "laziness" with repetitive structured tasks
- When given 15-20+ items to analyze, they thoroughly process the first ~8-12
- Then start giving generic responses or skipping items entirely
- This is especially true for structured output tasks like relevance scoring

**Empirical Findings**:

- Batch size of 20: LLM consistently analyzed only ~10 papers, ignored rest
- Batch size of 10: LLM reliably analyzes all papers thoroughly
- Smaller batches (5): Works but increases API calls unnecessarily

**Token Considerations** (secondary):

- GPT-4 max context: 8192 tokens
- Prompt overhead: ~1500 tokens (publications, instructions)
- 10 papers × 300 char abstracts × ~0.3 tokens/char ≈ 900 tokens
- Response: ~2000 tokens
- Total: ~4500 tokens (comfortable margin
- Total: ~4500 tokens (safe margin for 8192 limit)

**Failure Isolation**: One batch failing doesn't lose all work

### Why 7-Day Retention for Reports?

**Balance**:

- Week of history for review/comparison
- Doesn't accumulate indefinitely
- Enough time to notice patterns
- Limited disk usage (HTML files ~50-200KB each)

## Development Workflow

### Setting Up Development Environment

Using the Makefile (recommended):

```bash
# Install dependencies
make setup

# Run the reporter
make run

# Clear caches
make clear-cache        # Clear paper-level cache only
make clear-llm-cache    # Clear batch-level LLM cache
make clear-all          # Clear everything

# Code quality
make lint               # Run linter
make format             # Format code
make check              # Lint + format check

# Reports
make latest             # Show latest report as plain text
make stats              # Show cache statistics

# Help
make help               # Show all available targets
```

Or using uv directly:

```bash
# Install dependencies
uv sync

# Run linting
uv run ruff check src/

# Auto-fix lint issues
uv run ruff check --fix src/

# Format code
uv run ruff format src/

# Run main script
uv run python src/main.py
```

### Adding a New LLM Provider

1. Create new class in `llm.py` inheriting from `LLMProvider`
2. Implement `analyze_papers()` method
3. Reuse `_build_prompt()` from `AnthropicProvider` (or customize)
4. Add to `get_llm_provider()` factory function
5. Update `config.yaml` with new provider option
6. Document in README

### Adding a New RSS Feed

Simply add to `config.yaml`:

```yaml
feeds:
  - name: "Journal Name"
    url: "https://example.com/rss"
```

No code changes needed - feeds are dynamically loaded.

## Testing Strategy

### Current Approach: Development Mode

- All errors raise (no silent failures)
- Print statements show progress
- Paper-level cache prevents re-analyzing same papers
- Batch-level LLM cache prevents repeated API costs
- HTML reports provide visual inspection

### Future Improvements

Consider adding:

- Unit tests for parsing logic
- Integration tests with mock LLM responses
- Validation tests for config schema
- Email rendering tests

## Common Issues & Solutions

### Issue: Email Authentication Fails

**Symptoms**: `smtplib.SMTPAuthenticationError`

**Solutions**:

1. Verify app-specific password (not regular password)
2. Check 2FA is enabled on Google account
3. Ensure `SMTP_USERNAME` matches email address
4. Remove spaces from `SMTP_PASSWORD`

### Issue: Google Scholar Blocking Requests

**Symptoms**: `scholarly` library raises errors, empty publication list

**Solutions**:

1. Use cached publications (7-day TTL)
2. Fall back to website URL or manual list
3. Wait and retry (Scholar has rate limits)
4. Consider using Scholar RSS feeds instead

### Issue: Token Limit Exceeded

**Symptoms**: LLM API returns 400 error about context length

**Solutions**:

1. Already batched in groups of 10
2. Reduce `max_tokens` in config (currently 2000)
3. Reduce abstract truncation (currently 300 chars)
4. Reduce publications list limit (currently 10)

### Issue: Papers Not Marked Relevant

**Symptoms**: LLM returns "NO RELEVANT PAPERS" for obviously relevant work

**Solutions**:

1. Check keywords in `config.yaml` align with paper topics
2. Update manual publications list with recent work
3. Review LLM prompt in `_build_prompt()` for clarity
4. Try different LLM model (GPT-4 vs Claude)

## Future Enhancements

### Potential Features

1. **Web UI**: Browse reports, adjust settings, trigger runs
2. **Paper Deduplication**: Detect same paper from multiple feeds
3. **Full-Text Analysis**: Fetch PDFs and analyze beyond abstract
4. **Citation Tracking**: Monitor who cites your work
5. **Collaboration**: Multi-user support with different profiles
6. **Analytics**: Track relevance trends over time
7. **Mobile App**: Push notifications for high-relevance papers
8. **Integration**: Zotero, Mendeley, reference managers

### Architecture Evolution

**If scaling up**:

- Database (PostgreSQL) for multi-user support
- Celery for background task queue
- Redis for caching
- Docker for deployment
- API layer for web/mobile clients

**Current architecture is sufficient for**:

- Single user
- Daily execution
- <100 feeds
- <1000 papers/day

## Conventions & Style Guide

### Code Style

- **Formatting**: Managed by `ruff format`
- **Linting**: Enforced by `ruff check`
- **Type hints**: Use modern syntax (`list[str]` not `List[str]`)
- **Optional types**: Use `X | None` not `Optional[X]`
- **Docstrings**: Google style with Args, Returns, Raises
- **Line length**: 100 characters (ruff configured)

### Naming Conventions

- **Functions**: `snake_case`, descriptive verbs
- **Classes**: `PascalCase`, noun phrases
- **Private methods**: `_leading_underscore`
- **Constants**: `UPPER_SNAKE_CASE`
- **Files**: `snake_case.py`

### Import Organization

Managed by ruff (isort integration):

1. Standard library imports
2. Third-party imports
3. Local imports

### Error Handling

- **Development**: Raise exceptions (fail loudly)
- **Production**: Consider try/except with logging
- **Always**: Provide helpful error messages

## Version History

### v0.1.0 - Initial Implementation

**Features**:

- RSS feed parsing
- Google Scholar integration
- LLM analysis (Anthropic, OpenAI)
- Email sending
- HTML report generation

**Architecture**:

- uv for dependency management
- ruff for linting/formatting
- Pydantic for configuration
- JSON for state management

**Key Decisions**:

- Simple, single-user design
- Configuration-driven
- No database
- Two-tier LLM caching (paper-level + batch-level)
- 7-day report retention
- Makefile for development workflow

## Contributing Guidelines

### For AI Agents

When modifying this codebase:

1. **Maintain simplicity**: Don't add complexity without clear benefit
2. **Test changes**: Run `make run` or `uv run python src/main.py` after edits
3. **Format code**: Always run `make format` or `ruff format` before committing
4. **Update documentation**: Keep README and AGENTS.md in sync
5. **Preserve caching**: Don't break paper-level or batch-level caches
6. **Handle errors**: Raise during development, log in production

### For Humans

1. Fork repository
2. Create feature branch
3. Make changes, following style guide
4. Run linting: `uv run ruff check --fix src/`
5. Format: `uv run ruff format src/`
6. Test manually with your config
7. Update documentation
8. Submit pull request

## Contact & Support

**Primary User**: Samuel Sledzieski (<samslresearch@gmail.com>)

**Issues**: See README for common setup issues

**Development**: Refer to this AGENTS.md for architecture decisions

---

## Recent Changes

### v0.3.0 - Production Ready (February 2-3, 2026)

#### GitHub Actions Automation

- **Added GitHub Actions workflow** (`.github/workflows/daily-digest.yml`)
  - Scheduled daily execution at 6 AM UTC (1-2 AM EST)
  - Manual trigger option via `workflow_dispatch`
  - Cache strategy for persistent state (no git commits)
  - State files cached in GitHub Actions cache (7-day retention)
  - Works on private repositories (2,000 free minutes/month)

#### Configuration Enhancements

- **Added `relevance_threshold` parameter** to `processing` config
  - Allows users to adjust minimum relevance score (1-10) for email inclusion
  - Default: 6 (moderately relevant papers)
  - Lower values = more papers, higher values = fewer but more relevant
  - Passed to LLM prompt and response parser

- **Updated default LLM settings** for cost optimization
  - Default provider: `openai` (was mixed)
  - Default model: `gpt-4o-mini` (cost-effective for automation)
  - Batch size: 10 papers (optimized for LLM attention span)
  - Added comment explaining LLM laziness with larger batches

#### LLM Provider Improvements

- **Enhanced prompt clarity** in `_build_prompt()`
  - Explicitly instructs LLM to evaluate ALL papers in batch
  - Shows paper count in prompt: "Review ALL {len(papers)} papers below"
  - Prevents LLM from skipping papers in batches

- **Fixed f-string/format() mixing bug**
  - Removed `.format()` call that conflicted with f-string syntax
  - All template variables now use f-string interpolation
  - Resolved `ValueError: unexpected '{' in field name` error

- **Configurable relevance threshold** throughout stack
  - `_build_prompt()` accepts and uses `relevance_threshold` parameter
  - `_parse_response()` accepts and uses `relevance_threshold` for filtering
  - All three providers (Anthropic, OpenAI, Ollama) pass threshold through
  - Main orchestrator passes `config.processing.relevance_threshold` to LLM

#### Documentation Overhaul

- **Completely rewrote README.md** for user-friendliness
  - Removed technical implementation details
  - Added clear installation instructions (local + GitHub Actions)
  - Separated setup steps clearly
  - Added configuration reference section
  - Improved troubleshooting with common issues
  - Reduced from 500+ lines to 288 lines
  - Focus on user workflow, not developer internals
3.0 - Current State (February 3, 2026)

**Architecture**:

- GitHub Actions workflow for automated daily execution
- Async RSS feed processing with `feeds_async.py`
- Abstract `BaseLLMProvider` with three concrete implementations
- Structured logging throughout all modules
- Input validation with `validation.py`
- Paper-level and batch-level LLM caching
- Configurable relevance threshold system
- Test suite with `ConcreteLLMProvider` helper

**Working Features**:

- **Automated execution** via GitHub Actions (scheduled + manual triggers)
- Configuration loading with Pydantic (relevance_threshold, batch_size, etc.)
- Async RSS parsing (concurrent feed fetching)
- Publication fetching (3-tier fallback: cache → Scholar → website → manual)
- Publication summarization (LLM-based, hash-validated caching)
- Paper analysis (Anthropic, OpenAI, Ollama providers)
- **Relevance threshold filtering** (configurable 1-10 scale)
- Paper-level caching (per-URL results, prevents duplicate analysis)
- Batch-level caching (per-prompt hash, development optimization)
- Email generation and sending (HTML + plain text)
- HTML report generation and archival (7-day retention)
- Input validation at startup (feeds, API keys, config schema)
- Duplicate prevention (`processed.json` tracking)

**Default Configuration**:

- LLM: OpenAI GPT-4o-mini (cost-effective)
- Batch size: 10 papers (optimal for LLM attention)
- Relevance threshold: 6 (moderately relevant)
- Days to check: 5 (lookback window)
- Publication cache: 7 days
- Report retention: 7 days

**Known Issues**:

- Pydantic deprecation warning (class-based `config` syntax - cosmetic only)
- Limited test coverage (basic functionality only, no integration tests)

**Breaking Changes from v0.2.0**:

- `config.yaml` now includes `processing.relevance_threshold` parameter
- LLM provider methods now require `relevance_threshold` keyword argument
- Default LLM changed from Claude to GPT-4o-mini (update config if needed)
- Batch size reduced from 20 to 10 (better results, may need more API calls)

---

### v0.2.0 - Bug Fixes and Async (January 30, 2026)

### Critical Bug Fixes

- **Fixed duplicate `main()` function**: Removed second implementation that used print statements
- **Fixed OllamaProvider**: Corrected all 6 copy-paste errors from OpenAI provider
  - Updated docstrings and log messages
  - Renamed `_call_openai()` to `_call_ollama()`
  - Fixed API call to use `client.generate()` instead of OpenAI chat API
  - Corrected response parsing to use `response.get('response', '')`
- **Fixed test suite**: Updated to use `ConcreteLLMProvider` instead of instantiating abstract base class

### Async Integration

- **Integrated async RSS fetching**: `main.py` now uses `feeds_async.py` for concurrent feed processing
- **Added `aiofiles` dependency**: Fixed missing import in `feeds_async.py`
- **Converted main() to async**: Uses `asyncio.run(main())` for proper async execution
- **Async paper tracking**: Uses `mark_papers_processed_async()` for non-blocking I/O

### Logging Migration Completed

- **All modules now use structured logging**:
  - `paper_cache.py`: Added logger, replaced all print statements
  - `publication_summary.py`: Added logger, replaced all print statements
  - `publications.py`: Added logger, replaced all print statements
  - `email_sender.py`: Added logger, replaced all print statements
- **Logging setup**: Added `setup_logging()` call at start of `main()`
- **Consistent patterns**: `logger.info()` for normal flow, `logger.warning()` for issues, `logger.error()` for failures

### Architecture Improvements

- **BaseLLMProvider**: Abstract base class with shared functionality
  - `_build_prompt()`: Common prompt construction
  - `_parse_response()`: Shared response parsing logic
  - `_get_cache_key()` and cache management methods
  - Three concrete implementations: AnthropicProvider, OpenAIProvider, OllamaProvider
- **Batch size consistency**: All providers now accept `batch_size` as keyword-only parameter
- **Correct Ollama API usage**: Uses `client.generate()` with proper response structure

### Documentation Updates

- **IMPROVEMENTS.md**: Rewritten to show only future enhancements, removed false completion claims
- **AGENTS.md**: Updated with async architecture, BaseLLMProvider details, test infrastructure
- **Deleted demo_improvements.py**: Removed broken demo script

### Test Suite Status

- **All tests passing**: 8/8 tests pass
- **Fixed test assertions**: Updated to use keyword arguments matching actual implementations
- **Test infrastructure**: `ConcreteLLMProvider` helper in `test_utils.py` for testing abstract methods

---

## Deployment Guide

### GitHub Actions Deployment (Recommended)

**Prerequisites**:

1. GitHub account with repository (can be private)
2. OpenAI or Anthropic API key
3. Gmail account with 2FA enabled and app password

**Setup Steps**:

1. **Local setup and testing**:

   ```bash
   make setup
   cp .env.example .env
   # Edit .env with API keys
   # Edit config.yaml with feeds and keywords
   make run  # Test locally
   ```

2. **Push to GitHub**:

   ```bash
   git add .
   git commit -m "Initial setup"
   git push origin main
   ```

3. **Add repository secrets** (Settings → Secrets → Actions):
   - `OPENAI_API_KEY` or `ANTHROPIC_API_KEY`
   - `SMTP_USERNAME` (Gmail address)
   - `SMTP_PASSWORD` (Gmail app password)
   - `EMAIL_FROM` (same as SMTP_USERNAME)

4. **Enable workflow**:
   - Actions tab → Enable workflows
   - Daily Literature Digest → Run workflow (test)

5. **Monitor**:
   - Check Actions tab for run history
   - Enable email notifications for failures
   - Check logs for any issues

**Cost**: ~$0.04-0.20/month for LLM API calls, $0 for GitHub Actions

### Local Cron Deployment (Alternative)

**For users who prefer local execution:**

```bash
# Edit crontab
crontab -e

# Add daily execution at 8 AM
0 8 * * * cd /path/to/research-summary-service && make run >> /tmp/rss.log 2>&1
```

**Limitations**:

- Computer must be on and awake
- No automatic retries on failure
- Manual monitoring required

---

*Last Updated: February 3, 2026*
