"""LLM provider abstraction for paper relevance analysis."""

import hashlib
import json
import logging
import re
from abc import ABC, abstractmethod
from datetime import datetime

import ollama
from anthropic import Anthropic
from openai import OpenAI
from tenacity import retry, retry_if_exception_type, stop_after_attempt, wait_exponential

from config import Config, EnvSettings, get_data_dir
from feeds import Paper

logger = logging.getLogger(__name__)


class LLMProvider(ABC):
    """Abstract base class for LLM providers."""

    @abstractmethod
    def analyze_papers(
        self,
        papers: list[Paper],
        publication_summary: str,
        keywords: list[str],
        *,
        batch_size: int = 10,
        relevance_threshold: int = 6,
    ) -> list[dict]:
        """
        Analyze papers for relevance.

        Args:
            papers: List of papers to analyze
            publication_summary: LLM-generated summary of user's research background
            keywords: Research keywords
            batch_size: Number of papers to process per batch
            relevance_threshold: Minimum score (1-10) to include papers

        Returns:
            List of dicts with keys: title, url, relevance_score, summary, key_findings
            Only includes papers deemed relevant
        """
        pass

    @abstractmethod
    def generate_summary(self, prompt: str) -> str:
        """
        Generate a text summary from a prompt.

        Args:
            prompt: The prompt to send to the LLM

        Returns:
            Generated text response
        """
        pass


class BaseLLMProvider(LLMProvider):
    """Base class with common functionality for all LLM providers."""

    def __init__(self, model: str, max_tokens: int):
        self.model = model
        self.max_tokens = max_tokens

    def _build_prompt(
        self,
        papers: list[Paper],
        publication_summary: str,
        keywords: list[str],
        relevance_threshold: int = 6,
    ) -> str:
        """Build prompt for paper analysis."""
        # Format keywords
        keywords_text = ", ".join(keywords)

        # Format papers to analyze
        papers_text = ""
        for i, paper in enumerate(papers, 1):
            papers_text += f"\n\n--- Paper {i} ---\n"
            papers_text += f"Title: {paper.title}\n"
            papers_text += f"Authors: {paper.authors}\n"
            papers_text += f"URL: {paper.url}\n"
            papers_text += f"Abstract: {paper.abstract[:300]}...\n"  # Truncate long abstracts

        prompt = f"""You are a research assistant helping to identify relevant scientific papers.

MY RESEARCH BACKGROUND:

Research Summary:
{publication_summary}

My Research Keywords: {keywords_text}

TASK:
Review the following papers and identify which ones are RELEVANT to my research. A paper is relevant if it:
1. Relates to my research keywords or topics
2. Builds upon or cites similar work to my publications
3. Uses similar methods or approaches
4. Could inform or advance my current research

For each RELEVANT paper, provide:
1. Paper number (e.g., "Paper 3")
2. Relevance score (1-10, where 10 is highly relevant)
3. Brief summary (2-3 sentences)
4. Key findings or contributions (2-4 bullet points)

Format your response as:

RELEVANT PAPER: Paper <number>
SCORE: <single digit 1-10, e.g., "7" not "7/10">
SUMMARY: <2-3 sentences>
KEY FINDINGS:
- <finding 1>
- <finding 2>
- <finding 3>

Only include papers with relevance score >= {relevance_threshold}. If no papers are relevant, respond with "NO RELEVANT PAPERS".

PAPERS TO REVIEW:
{papers_text}
""".format(relevance_threshold=relevance_threshold, papers_text=papers_text)
        return prompt

    def _parse_response(
        self, response_text: str, papers: list[Paper], relevance_threshold: int = 6
    ) -> list[dict]:
        """Parse LLM response into structured format with robust error handling."""
        if not response_text or not response_text.strip():
            logger.warning("Empty response from LLM")
            return []

        if "NO RELEVANT PAPERS" in response_text:
            return []

        relevant_papers = []
        sections = response_text.split("RELEVANT PAPER:")

        for section_num, section in enumerate(
            sections[1:], 1
        ):  # Skip first split (before first paper)
            try:
                # Skip empty sections
                if not section.strip():
                    continue

                # Extract paper number with better error handling
                paper_num = None
                lines = section.strip().split("\n")
                for line in lines:
                    if line.strip() and any(char.isdigit() for char in line):
                        # Extract first number found in the line
                        import re as re_module

                        match = re_module.search(r"(\d+)", line)
                        if match:
                            paper_num = int(match.group(1))
                            break

                if paper_num is None:
                    logger.warning(f"Section {section_num}: Could not extract paper number")
                    continue

                if paper_num < 1 or paper_num > len(papers):
                    logger.warning(f"Section {section_num}: Invalid paper number {paper_num}")
                    continue

                paper = papers[paper_num - 1]

                # Extract score with more robust parsing
                score = 1  # Default score if not found
                score_found = False
                for line in lines:
                    if "SCORE:" in line:
                        score_match = re.search(r"SCORE:\s*(\d+)", line)
                        if score_match:
                            try:
                                score = int(score_match.group(1))
                                # Validate score is in 1-10 range
                                score = max(1, min(10, score))
                                score_found = True
                            except ValueError:
                                logger.warning(f"Invalid score format in section {section_num}")
                        break

                if not score_found:
                    logger.warning(f"Section {section_num}: No score found, using default")

                # Extract summary with better bounds checking
                summary = ""
                try:
                    if "SUMMARY:" in section:
                        summary_start = section.find("SUMMARY:") + len("SUMMARY:")
                        summary_end = section.find("KEY FINDINGS:")
                        if summary_end == -1:
                            summary_end = len(section)
                        summary = section[summary_start:summary_end].strip()
                        # Clean up summary
                        summary = re.sub(r"\s+", " ", summary).strip()
                except Exception as e:
                    logger.warning(f"Error extracting summary in section {section_num}: {e}")

                # Extract key findings with better validation
                key_findings = []
                try:
                    if "KEY FINDINGS:" in section:
                        findings_start = section.find("KEY FINDINGS:")
                        findings_text = section[findings_start:]
                        for line in findings_text.split("\n"):
                            clean_line = line.strip()
                            if clean_line.startswith("-"):
                                finding = clean_line[1:].strip()
                                if finding and len(finding) > 5:  # Ignore very short findings
                                    key_findings.append(finding)
                            elif clean_line.startswith("*") or clean_line.startswith("•"):
                                finding = clean_line[1:].strip()
                                if finding and len(finding) > 5:
                                    key_findings.append(finding)
                except Exception as e:
                    logger.warning(f"Error extracting key findings in section {section_num}: {e}")

                # Only include if we have at least some valid content
                if score >= relevance_threshold and (summary or key_findings):
                    relevant_papers.append(
                        {
                            "title": paper.title,
                            "authors": paper.authors,
                            "url": paper.url,
                            "source": paper.source,
                            "published": paper.published,
                            "relevance_score": score,
                            "summary": summary,
                            "key_findings": key_findings,
                        }
                    )
                else:
                    logger.info(
                        f"Section {section_num}: Paper {paper_num} below threshold or lacks content"
                    )

            except Exception as e:
                logger.warning(f"Failed to parse section {section_num}: {e}")
                continue

        logger.info(f"Successfully parsed {len(relevant_papers)} relevant papers from LLM response")
        return relevant_papers

    def _get_cache_key(self, prompt: str) -> str:
        """Generate cache key from prompt."""
        return hashlib.md5(prompt.encode()).hexdigest()

    def _load_from_cache(self, cache_key: str) -> list[dict] | None:
        """Load cached LLM results."""
        cache_dir = get_data_dir() / "llm_cache"
        cache_dir.mkdir(exist_ok=True)
        cache_file = cache_dir / f"{cache_key}.json"

        if cache_file.exists():
            try:
                with open(cache_file) as f:
                    cached_data = json.load(f)
                # Convert ISO string back to datetime
                for item in cached_data:
                    if "published" in item and isinstance(item["published"], str):
                        item["published"] = datetime.fromisoformat(item["published"])
                return cached_data
            except (json.JSONDecodeError, KeyError, ValueError):
                return None
        return None

    def _save_to_cache(self, cache_key: str, results: list[dict]):
        """Save LLM results to cache."""
        cache_dir = get_data_dir() / "llm_cache"
        cache_dir.mkdir(exist_ok=True)
        cache_file = cache_dir / f"{cache_key}.json"

        # Convert datetime to ISO string for JSON serialization
        serializable_results = []
        for item in results:
            item_copy = item.copy()
            if "published" in item_copy and isinstance(item_copy["published"], datetime):
                item_copy["published"] = item_copy["published"].isoformat()
            serializable_results.append(item_copy)

        with open(cache_file, "w") as f:
            json.dump(serializable_results, f, indent=2)


class AnthropicProvider(BaseLLMProvider):
    """Anthropic Claude LLM provider."""

    def __init__(self, api_key: str, model: str, max_tokens: int):
        super().__init__(model, max_tokens)
        self.client = Anthropic(api_key=api_key)

    def analyze_papers(
        self,
        papers: list[Paper],
        publication_summary: str,
        keywords: list[str],
        *,
        batch_size: int = 10,
        relevance_threshold: int = 6,
    ) -> list[dict]:
        """Analyze papers using Claude with configurable batching."""
        # Use configurable batch size
        all_relevant_papers = []

        for i in range(0, len(papers), batch_size):
            batch = papers[i : i + batch_size]
            logger.info(
                f"Sending batch {i // batch_size + 1} ({len(batch)} papers) to Claude for analysis..."
            )

            prompt = self._build_prompt(batch, publication_summary, keywords, relevance_threshold)

            # Check cache first
            cache_key = self._get_cache_key(prompt)
            cached_result = self._load_from_cache(cache_key)
            if cached_result:
                logger.info("  Using cached result")
                relevant_papers = cached_result
            else:

                @retry(
                    stop=stop_after_attempt(3),
                    wait=wait_exponential(multiplier=1, min=4, max=10),
                    retry=retry_if_exception_type((Exception,)),
                    reraise=True,
                )
                def _call_claude():
                    return self.client.messages.create(
                        model=self.model,
                        max_tokens=self.max_tokens,
                        messages=[{"role": "user", "content": prompt}],
                    )

                try:
                    response = _call_claude()
                except Exception as e:
                    logger.error(f"Claude API error after retries: {e}")
                    relevant_papers = []
                else:
                    # Parse response - extract text content from response
                    try:
                        # Type ignore needed due to complex Anthropic content types
                        result_text = response.content[0].text  # type: ignore
                    except (IndexError, AttributeError):
                        result_text = ""

                    relevant_papers = (
                        self._parse_response(result_text, batch, relevance_threshold)
                        if result_text
                        else []
                    )

                    # Cache the result
                    self._save_to_cache(cache_key, relevant_papers)

            all_relevant_papers.extend(relevant_papers)

        logger.info(f"Claude identified {len(all_relevant_papers)} relevant papers total")
        return all_relevant_papers

    def generate_summary(self, prompt: str) -> str:
        """Generate a summary using Claude."""
        response = self.client.messages.create(
            model=self.model,
            max_tokens=1000,  # Summaries are short
            messages=[{"role": "user", "content": prompt}],
        )

        # Handle different content types
        try:
            # Type ignore needed due to complex Anthropic content types
            result_text = response.content[0].text  # type: ignore
            return result_text.strip() if result_text else ""
        except (IndexError, AttributeError):
            return ""


class OllamaProvider(BaseLLMProvider):
    """Ollama local LLM provider."""

    def __init__(self, model: str, host: str = "http://localhost:11434", max_tokens: int = 2000):
        super().__init__(model, max_tokens)
        self.client = ollama.Client(host=host)

    def analyze_papers(
        self,
        papers: list[Paper],
        publication_summary: str,
        keywords: list[str],
        *,
        batch_size: int = 10,
        relevance_threshold: int = 6,
    ) -> list[dict]:
        """Analyze papers using Ollama with configurable batching."""
        all_relevant_papers = []

        for i in range(0, len(papers), batch_size):
            batch = papers[i : i + batch_size]
            logger.info(
                f"Sending batch {i // batch_size + 1} ({len(batch)} papers) to Ollama for analysis..."
            )

            prompt = self._build_prompt(batch, publication_summary, keywords, relevance_threshold)

            # Check cache first
            cache_key = self._get_cache_key(prompt)
            cached_result = self._load_from_cache(cache_key)
            if cached_result:
                logger.info("  Using cached result")
                relevant_papers = cached_result
            else:

                @retry(
                    stop=stop_after_attempt(3),
                    wait=wait_exponential(multiplier=1, min=4, max=10),
                    retry=retry_if_exception_type((Exception,)),
                    reraise=True,
                )
                def _call_ollama():
                    return self.client.generate(
                        model=self.model,
                        prompt=prompt,
                    )

                try:
                    response = _call_ollama()
                    result_text = response.get("response", "")
                    relevant_papers = (
                        self._parse_response(result_text, batch, relevance_threshold)
                        if result_text
                        else []
                    )
                except Exception as e:
                    logger.error(f"Ollama API error after retries: {e}")
                    relevant_papers = []

                # Cache the result
                if relevant_papers:  # Only cache successful results
                    self._save_to_cache(cache_key, relevant_papers)

            all_relevant_papers.extend(relevant_papers)

        logger.info(f"Ollama identified {len(all_relevant_papers)} relevant papers total")
        return all_relevant_papers

    def generate_summary(self, prompt: str) -> str:
        """Generate a summary using Ollama."""
        response = self.client.generate(
            model=self.model,
            prompt=prompt,
        )
        content = response.get("response", "")
        return content.strip() if content else ""


def get_llm_provider(config: Config, env: EnvSettings) -> LLMProvider:
    """
    Factory function to get appropriate LLM provider.

    Args:
        config: Configuration object
        env: Environment settings

    Returns:
        LLM provider instance
    """
    if config.llm.provider == "anthropic":
        if not env.anthropic_api_key:
            raise ValueError("ANTHROPIC_API_KEY not set in .env")
        return AnthropicProvider(
            api_key=env.anthropic_api_key,
            model=config.llm.model,
            max_tokens=config.llm.max_tokens,
        )
    elif config.llm.provider == "openai":
        if not env.openai_api_key:
            raise ValueError("OPENAI_API_KEY not set in .env")
        return OpenAIProvider(
            api_key=env.openai_api_key,
            model=config.llm.model,
            max_tokens=config.llm.max_tokens,
        )
    elif config.llm.provider == "ollama":
        # Ollama doesn't need API keys, just validate server connectivity
        try:
            # Test connection to Ollama server
            ollama_client = ollama.Client(host=config.llm.host)
            models = ollama_client.list()
            available_models = [model["model"] for model in models.get("models", [])]

            if config.llm.model not in available_models:
                logger.warning(
                    f"Model '{config.llm.model}' not found. Available models: {available_models}"
                )
                logger.info(f"Pull model with: ollama pull {config.llm.model}")

            return OllamaProvider(
                model=config.llm.model,
                host=config.llm.host,
                max_tokens=config.llm.max_tokens,
            )
        except Exception as e:
            raise ValueError(f"Failed to connect to Ollama server at {config.llm.host}: {e}")
    else:
        raise ValueError(f"Unknown LLM provider: {config.llm.provider}")


class OpenAIProvider(BaseLLMProvider):
    """OpenAI GPT LLM provider."""

    def __init__(self, api_key: str, model: str, max_tokens: int):
        super().__init__(model, max_tokens)
        self.client = OpenAI(api_key=api_key)

    def analyze_papers(
        self,
        papers: list[Paper],
        publication_summary: str,
        keywords: list[str],
        *,
        batch_size: int = 10,
        relevance_threshold: int = 6,
    ) -> list[dict]:
        """Analyze papers using GPT with configurable batching."""
        all_relevant_papers = []

        for i in range(0, len(papers), batch_size):
            batch = papers[i : i + batch_size]
            logger.info(
                f"Sending batch {i // batch_size + 1} ({len(batch)} papers) to GPT for analysis..."
            )

            prompt = self._build_prompt(batch, publication_summary, keywords, relevance_threshold)

            # Check cache first
            cache_key = self._get_cache_key(prompt)
            cached_result = self._load_from_cache(cache_key)
            if cached_result:
                logger.info("  Using cached result")
                relevant_papers = cached_result
            else:

                @retry(
                    stop=stop_after_attempt(3),
                    wait=wait_exponential(multiplier=1, min=4, max=10),
                    retry=retry_if_exception_type((Exception,)),
                    reraise=True,
                )
                def _call_openai():
                    return self.client.chat.completions.create(
                        model=self.model,
                        max_tokens=self.max_tokens,
                        messages=[{"role": "user", "content": prompt}],
                    )

                try:
                    response = _call_openai()
                    result_text = response.choices[0].message.content
                    relevant_papers = (
                        self._parse_response(result_text, batch, relevance_threshold)
                        if result_text
                        else []
                    )
                except Exception as e:
                    logger.error(f"OpenAI API error after retries: {e}")
                    relevant_papers = []

                # Cache the result
                if relevant_papers:  # Only cache successful results
                    self._save_to_cache(cache_key, relevant_papers)

            all_relevant_papers.extend(relevant_papers)

        logger.info(f"GPT identified {len(all_relevant_papers)} relevant papers total")
        return all_relevant_papers

    def generate_summary(self, prompt: str) -> str:
        """Generate a summary using GPT."""
        try:
            response = self.client.chat.completions.create(
                model=self.model,
                max_tokens=1000,  # Summaries are short
                messages=[{"role": "user", "content": prompt}],
            )
            content = response.choices[0].message.content
            return content.strip() if content else ""
        except Exception as e:
            logger.error(f"GPT API error during summary generation: {e}")
            return ""
