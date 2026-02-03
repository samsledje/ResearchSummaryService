"""Email generation and sending."""

import logging
import smtplib
from datetime import datetime
from email.mime.multipart import MIMEMultipart
from email.mime.text import MIMEText

from jinja2 import Template

from config import Config, EnvSettings, get_data_dir

logger = logging.getLogger(__name__)


def send_daily_report(relevant_papers: list[dict], config: Config, env: EnvSettings):
    """
    Send daily email report with relevant papers.

    Args:
        relevant_papers: List of relevant papers from LLM analysis
        config: Configuration object
        env: Environment settings
    """
    if not relevant_papers:
        logger.info("No relevant papers found, skipping email")
        return

    # Generate email content
    subject = config.email.subject.format(date=datetime.now().strftime("%Y-%m-%d"))
    html_body = _generate_html_email(relevant_papers, config)
    text_body = _generate_text_email(relevant_papers, config)

    # Create email message
    msg = MIMEMultipart("alternative")
    msg["Subject"] = subject
    msg["From"] = config.email.from_address
    msg["To"] = config.user.email

    # Attach both plain text and HTML versions
    msg.attach(MIMEText(text_body, "plain"))
    msg.attach(MIMEText(html_body, "html"))

    # Always save HTML report to file
    report_path = _save_html_report(html_body, subject, relevant_papers)
    _cleanup_old_reports()

    # Send email
    logger.info(f"Sending email to {config.user.email}...")

    try:
        with smtplib.SMTP(config.email.smtp_server, config.email.smtp_port) as server:
            server.starttls()
            server.login(env.smtp_username, env.smtp_password)
            server.send_message(msg)

        logger.info(f"Email sent successfully with {len(relevant_papers)} papers")
    except Exception as e:
        logger.error(f"Failed to send email: {e}")
        logger.info(f"Report is saved at: {report_path}")
        raise


def _generate_html_email(papers: list[dict], config: Config) -> str:
    """Generate HTML email body."""
    template = Template("""
<!DOCTYPE html>
<html>
<head>
    <style>
        body {
            font-family: Arial, sans-serif;
            line-height: 1.6;
            color: #333;
            max-width: 800px;
            margin: 0 auto;
            padding: 20px;
        }
        h1 {
            color: #2c3e50;
            border-bottom: 3px solid #3498db;
            padding-bottom: 10px;
        }
        h2 {
            color: #2980b9;
            margin-top: 30px;
        }
        .paper {
            background: #f8f9fa;
            border-left: 4px solid #3498db;
            padding: 15px;
            margin: 20px 0;
            border-radius: 4px;
        }
        .paper-title {
            font-size: 22px;
            font-weight: 900;
            color: #1a252f;
            margin-bottom: 12px;
            line-height: 1.3;
        }
        .paper-meta {
            color: #7f8c8d;
            font-size: 14px;
            margin-bottom: 10px;
        }
        .relevance-score {
            display: inline-block;
            background: #3498db;
            color: white;
            padding: 2px 8px;
            border-radius: 3px;
            font-size: 12px;
            font-weight: bold;
        }
        .summary {
            margin: 15px 0;
            padding: 10px;
            background: white;
            border-radius: 4px;
        }
        .key-findings {
            margin: 10px 0;
        }
        .key-findings ul {
            margin: 5px 0;
            padding-left: 20px;
        }
        .key-findings li {
            margin: 5px 0;
        }
        a {
            color: #3498db;
            text-decoration: none;
        }
        a:hover {
            text-decoration: underline;
        }
        .footer {
            margin-top: 40px;
            padding-top: 20px;
            border-top: 1px solid #ddd;
            font-size: 12px;
            color: #7f8c8d;
            text-align: center;
        }
    </style>
</head>
<body>
    <h1>📚 Daily Literature Update</h1>
    <p>Hi {{ user_name }},</p>
    <p>Found <strong>{{ paper_count }}</strong> relevant paper(s) from your monitored feeds today.</p>

    {% for paper in papers %}
    <div class="paper">
        <div class="paper-title">{{ paper.title }}</div>
        <div class="paper-meta">
            <strong>Authors:</strong> {{ paper.authors }}<br>
            <strong>Source:</strong> {{ paper.source }}<br>
            <strong>Relevance:</strong> <span class="relevance-score">{{ paper.relevance_score }}/10</span><br>
            <strong>Link:</strong> <a href="{{ paper.url }}">{{ paper.url }}</a>
        </div>

        {% if paper.summary %}
        <div class="summary">
            <strong>Summary:</strong> {{ paper.summary }}
        </div>
        {% endif %}

        {% if paper.key_findings %}
        <div class="key-findings">
            <strong>Key Findings:</strong>
            <ul>
                {% for finding in paper.key_findings %}
                <li>{{ finding }}</li>
                {% endfor %}
            </ul>
        </div>
        {% endif %}
    </div>
    {% endfor %}

    <div class="footer">
        <p>Generated by Research Summary Service on {{ date }}</p>
    </div>
</body>
</html>
    """)

    return template.render(
        user_name=config.user.name,
        paper_count=len(papers),
        papers=papers,
        date=datetime.now().strftime("%B %d, %Y"),
    )


def _generate_text_email(papers: list[dict], config: Config) -> str:
    """Generate plain text email body."""
    lines = [
        f"Daily Literature Update - {datetime.now().strftime('%B %d, %Y')}",
        "=" * 70,
        f"\nHi {config.user.name},",
        f"\nFound {len(papers)} relevant paper(s) from your monitored feeds today.\n",
    ]

    for i, paper in enumerate(papers, 1):
        lines.append(f"\n{'-' * 70}")
        lines.append(f"Paper {i}: {paper['title']}")
        lines.append(f"{'-' * 70}")
        lines.append(f"Authors: {paper['authors']}")
        lines.append(f"Source: {paper['source']}")
        lines.append(f"Relevance Score: {paper['relevance_score']}/10")
        lines.append(f"URL: {paper['url']}")

        if paper.get("summary"):
            lines.append(f"\nSummary:\n{paper['summary']}")

        if paper.get("key_findings"):
            lines.append("\nKey Findings:")
            for finding in paper["key_findings"]:
                lines.append(f"  - {finding}")

        lines.append("")

    lines.append("\n" + "=" * 70)
    lines.append(
        f"Generated by Research Summary Service on {datetime.now().strftime('%B %d, %Y at %I:%M %p')}"
    )

    return "\n".join(lines)


def _save_html_report(html_body: str, subject: str, papers: list[dict]):
    """Save HTML report to file."""
    # Create reports directory
    reports_dir = get_data_dir().parent / "reports"
    reports_dir.mkdir(exist_ok=True)

    # Generate filename with timestamp
    timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    filename = f"rss_{timestamp}.html"
    filepath = reports_dir / filename

    # Write HTML to file
    with open(filepath, "w", encoding="utf-8") as f:
        f.write(html_body)

    logger.info(f"Report saved to: {filepath}")
    logger.info(f"Contains {len(papers)} relevant papers")

    return filepath


def _cleanup_old_reports():
    """Delete HTML reports older than 7 days."""
    reports_dir = get_data_dir().parent / "reports"
    if not reports_dir.exists():
        return

    from datetime import timedelta

    cutoff_time = datetime.now() - timedelta(days=7)

    deleted_count = 0
    for report_file in reports_dir.glob("rss_*.html"):
        # Get file modification time
        file_mtime = datetime.fromtimestamp(report_file.stat().st_mtime)
        if file_mtime < cutoff_time:
            report_file.unlink()
            deleted_count += 1

    if deleted_count > 0:
        logger.info(f"Cleaned up {deleted_count} old report(s)")
