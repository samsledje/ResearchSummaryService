"""Configuration loader for Research Summary Service."""

import logging
from pathlib import Path

import yaml
from dotenv import load_dotenv
from pydantic import BaseModel, Field
from pydantic_settings import BaseSettings

# Load environment variables
load_dotenv()


def setup_logging(level: str = "INFO"):
    """Setup logging configuration for Research Summary Service."""
    logging.basicConfig(
        level=getattr(logging, level.upper()),
        format="%(asctime)s - %(name)s - %(levelname)s - %(message)s",
        datefmt="%Y-%m-%d %H:%M:%S",
    )
    return logging.getLogger(__name__)


class FeedConfig(BaseModel):
    """RSS feed configuration."""

    name: str
    url: str


class PublicationsConfig(BaseModel):
    """Publications configuration."""

    google_scholar_url: str | None = None
    website_url: str | None = None
    manual_list: list[str] = Field(default_factory=list)


class UserConfig(BaseModel):
    """User information configuration."""

    name: str
    email: str


class LLMConfig(BaseModel):
    """LLM provider configuration."""

    provider: str = "anthropic"
    model: str = "claude-3-5-sonnet-20241022"
    max_tokens: int = 4000
    host: str = "http://localhost:11434"  # For Ollama
    batch_size: int = 10  # Papers to process in each batch


class EmailConfig(BaseModel):
    """Email settings configuration."""

    smtp_server: str = "smtp.gmail.com"
    smtp_port: int = 587
    from_address: str = ""
    subject: str = "Daily Literature Update - {date}"


class ProcessingConfig(BaseModel):
    """Processing settings."""

    days_to_check: int = 1
    relevance_threshold: int = 6  # Minimum score (1-10) to include papers


class Config(BaseModel):
    """Main configuration model."""

    user: UserConfig
    feeds: list[FeedConfig]
    keywords: list[str]
    publications: PublicationsConfig
    llm: LLMConfig
    email: EmailConfig
    processing: ProcessingConfig


class EnvSettings(BaseSettings):
    """Environment variables."""

    anthropic_api_key: str | None = None
    openai_api_key: str | None = None
    smtp_username: str = ""
    smtp_password: str = ""
    email_from: str = ""

    class Config:
        env_file = ".env"
        case_sensitive = False


def load_config(config_path: str = "config.yaml") -> tuple[Config, EnvSettings]:
    """
    Load configuration from YAML file and environment variables.

    Args:
        config_path: Path to config.yaml file

    Returns:
        Tuple of (Config, EnvSettings)
    """
    # Load YAML configuration
    with open(config_path) as f:
        yaml_data = yaml.safe_load(f)

    config = Config(**yaml_data)

    # Load environment settings
    env_settings = EnvSettings()

    # Override email config with environment variables if provided
    if env_settings.email_from:
        config.email.from_address = env_settings.email_from

    return config, env_settings


def get_data_dir() -> Path:
    """Get or create data directory."""
    data_dir = Path(__file__).parent.parent / "data"
    data_dir.mkdir(exist_ok=True)
    return data_dir
