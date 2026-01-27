"""LLM provider abstraction for paper relevance analysis."""

import hashlib
import json
import re
from abc import ABC, abstractmethod
from datetime import datetime

from anthropic import Anthropic
from openai import OpenAI

from config import Config, EnvSettings, get_data_dir
from feeds import Paper


class LLMProvider(ABC):
    """Abstract base class for LLM providers."""

    @abstractmethod
    def analyze_papers(
        self, papers: list[Paper], publication_summary: str, keywords: list[str]
    ) -> list[dict]:
        """
        Analyze papers for relevance.

        Args:
            papers: List of papers to analyze
            publication_summary: LLM-generated summary of user's research background
            keywords: Research keywords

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


class AnthropicProvider(LLMProvider):
    """Anthropic Claude LLM provider."""

    def __init__(self, api_key: str, model: str, max_tokens: int):
        self.client = Anthropic(api_key=api_key)
        self.model = model
        self.max_tokens = max_tokens

    def analyze_papers(
        self, papers: list[Paper], publication_summary: str, keywords: list[str]
    ) -> list[dict]:
        """Analyze papers using Claude with batching if needed."""
        # Batch papers into groups of 10 to avoid token limits
        batch_size = 10
        all_relevant_papers = []

        for i in range(0, len(papers), batch_size):
            batch = papers[i : i + batch_size]
            print(
                f"Sending batch {i // batch_size + 1} ({len(batch)} papers) to Claude for analysis..."
            )

            prompt = self._build_prompt(batch, publication_summary, keywords)

            # Check cache first
            cache_key = self._get_cache_key(prompt)
            cached_result = self._load_from_cache(cache_key)
            if cached_result:
                print("  Using cached result")
                relevant_papers = cached_result
            else:
                response = self.client.messages.create(
                    model=self.model,
                    max_tokens=self.max_tokens,
                    messages=[{"role": "user", "content": prompt}],
                )

                # Parse response
                result_text = response.content[0].text
                relevant_papers = self._parse_response(result_text, batch)

                # Cache the result
                self._save_to_cache(cache_key, relevant_papers)

            all_relevant_papers.extend(relevant_papers)

        print(f"Claude identified {len(all_relevant_papers)} relevant papers total")
        return all_relevant_papers

    def generate_summary(self, prompt: str) -> str:
        """Generate a summary using Claude."""
        response = self.client.messages.create(
            model=self.model,
            max_tokens=1000,  # Summaries are short
            messages=[{"role": "user", "content": prompt}],
        )
        return response.content[0].text.strip()

    def _build_prompt(
        self, papers: list[Paper], publication_summary: str, keywords: list[str]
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

Only include papers with relevance score >= 6. If no papers are relevant, respond with "NO RELEVANT PAPERS".

PAPERS TO REVIEW:
{papers_text}
"""
        return prompt

    def _parse_response(self, response_text: str, papers: list[Paper]) -> list[dict]:
        """Parse LLM response into structured format."""
        if "NO RELEVANT PAPERS" in response_text:
            return []

        relevant_papers = []
        sections = response_text.split("RELEVANT PAPER:")

        for section in sections[1:]:  # Skip first split (before first paper)
            try:
                # Extract paper number
                paper_num_line = section.split("\n")[0]
                paper_num = int("".join(filter(str.isdigit, paper_num_line)))

                if paper_num < 1 or paper_num > len(papers):
                    continue

                paper = papers[paper_num - 1]

                # Extract score
                score = 0
                if "SCORE:" in section:
                    score_line = [line for line in section.split("\n") if "SCORE:" in line][0]
                    # Use regex to extract first number only (not all digits)
                    match = re.search(r"SCORE:\s*(\d+)", score_line)
                    if match:
                        score = int(match.group(1))
                        # Validate score is in 1-10 range
                        if score < 1:
                            score = 1
                        elif score > 10:
                            score = 10

                # Extract summary
                summary = ""
                if "SUMMARY:" in section:
                    summary_start = section.find("SUMMARY:") + len("SUMMARY:")
                    summary_end = section.find("KEY FINDINGS:")
                    if summary_end == -1:
                        summary_end = len(section)
                    summary = section[summary_start:summary_end].strip()

                # Extract key findings
                key_findings = []
                if "KEY FINDINGS:" in section:
                    findings_start = section.find("KEY FINDINGS:")
                    findings_text = section[findings_start:]
                    for line in findings_text.split("\n"):
                        if line.strip().startswith("-"):
                            key_findings.append(line.strip()[1:].strip())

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
            except Exception as e:
                print(f"Warning: Failed to parse section: {e}")
                continue

        return relevant_papers

    def _get_cache_key(self, prompt: str) -> str:
        """Generate cache key from prompt."""
        return hashlib.md5(prompt.encode()).hexdigest()

    def _load_from_cache(self, cache_key: str) -> list[dict]:
        """Load cached LLM results."""
        cache_dir = get_data_dir() / "llm_cache"
        cache_dir.mkdir(exist_ok=True)
        cache_file = cache_dir / f"{cache_key}.json"

        if cache_file.exists():
            with open(cache_file) as f:
                cached_data = json.load(f)
            # Convert ISO string back to datetime
            for item in cached_data:
                if "published" in item and isinstance(item["published"], str):
                    item["published"] = datetime.fromisoformat(item["published"])
            return cached_data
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


class OpenAIProvider(LLMProvider):
    """OpenAI GPT LLM provider."""

    def __init__(self, api_key: str, model: str, max_tokens: int):
        self.client = OpenAI(api_key=api_key)
        self.model = model
        self.max_tokens = max_tokens

    def analyze_papers(
        self, papers: list[Paper], publication_summary: str, keywords: list[str]
    ) -> list[dict]:
        """Analyze papers using GPT with batching if needed."""
        # Batch papers into groups of 10 to avoid token limits
        batch_size = 10
        all_relevant_papers = []

        # Use same prompt building as Anthropic
        provider_helper = AnthropicProvider("", self.model, self.max_tokens)

        for i in range(0, len(papers), batch_size):
            batch = papers[i : i + batch_size]
            print(
                f"Sending batch {i // batch_size + 1} ({len(batch)} papers) to GPT for analysis..."
            )

            prompt = provider_helper._build_prompt(batch, publication_summary, keywords)

            # Check cache first
            cache_key = provider_helper._get_cache_key(prompt)
            cached_result = provider_helper._load_from_cache(cache_key)
            if cached_result:
                print("  Using cached result")
                relevant_papers = cached_result
            else:
                response = self.client.chat.completions.create(
                    model=self.model,
                    max_tokens=self.max_tokens,
                    messages=[{"role": "user", "content": prompt}],
                )

                result_text = response.choices[0].message.content
                relevant_papers = provider_helper._parse_response(result_text, batch)

                # Cache the result
                provider_helper._save_to_cache(cache_key, relevant_papers)

            all_relevant_papers.extend(relevant_papers)

        print(f"GPT identified {len(all_relevant_papers)} relevant papers total")
        return all_relevant_papers

    def generate_summary(self, prompt: str) -> str:
        """Generate a summary using GPT."""
        response = self.client.chat.completions.create(
            model=self.model,
            max_tokens=1000,  # Summaries are short
            messages=[{"role": "user", "content": prompt}],
        )
        return response.choices[0].message.content.strip()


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
    else:
        raise ValueError(f"Unknown LLM provider: {config.llm.provider}")
