# LitReport 📚

**Never miss a relevant paper again.** LitReport monitors scientific RSS feeds, uses AI to identify papers related to your research, and emails you a daily summary of what matters.

## What It Does

- 📰 Monitors RSS feeds from arXiv, Nature, Science, and other journals
- 🤖 Uses AI (Claude, GPT, or local Ollama) to compare papers to your research
- 📧 Sends daily email summaries with the most relevant papers
- 💾 Saves local HTML reports you can browse anytime
- 🚀 Runs automatically in the background - set it and forget it

## Quick Start

### 1. Install Dependencies

First, install `uv` (a fast Python package manager):

```bash
curl -LsSf https://astral.sh/uv/install.sh | sh
```

Then install LitReport's dependencies:

```bash
make setup
```

### 2. Get Your API Keys

You'll need API keys from at least one LLM provider:

- **Anthropic (Claude)**: Get key at [console.anthropic.com](https://console.anthropic.com/) (recommended - best quality)
- **OpenAI (GPT)**: Get key at [platform.openai.com](https://platform.openai.com/)
- **Ollama (Local)**: Free! [Download Ollama](https://ollama.ai/) and run `ollama pull llama3.2:3b`

### 3. Set Up Email (Gmail)

Gmail requires a special app password:

1. Enable 2-Factor Authentication: [myaccount.google.com/security](https://myaccount.google.com/security)
2. Create app password: [myaccount.google.com/apppasswords](https://myaccount.google.com/apppasswords)
   - Select "Mail" → "Other" → Name it "LitReport"
   - Copy the 16-character password shown

### 4. Configure LitReport

Create your configuration file:

```bash
cp .env.example .env
```

Edit `.env` and add your credentials:

```bash
# LLM Provider (choose one)
ANTHROPIC_API_KEY=sk-ant-xxxxx          # If using Claude
OPENAI_API_KEY=sk-xxxxx                 # If using GPT
# (Ollama doesn't need a key)

# Email Settings
SMTP_USERNAME=your-email@gmail.com
SMTP_PASSWORD=abcdefghijklmnop          # The 16-char app password (no spaces)
EMAIL_FROM=your-email@gmail.com         # Same as SMTP_USERNAME
```

Edit `config.yaml` to customize:

```yaml
# Your information
user:
  name: "Your Name"
  email: "your-email@gmail.com"

# Keywords that define your research interests
keywords:
  - "machine learning"
  - "protein structure"
  - "your research topics here"

# RSS feeds to monitor (examples included, add your own!)
feeds:
  - name: "arXiv CS.AI"
    url: "http://export.arxiv.org/rss/cs.AI"
  - name: "Nature"
    url: "https://www.nature.com/nature.rss"

# Which LLM to use
llm:
  provider: "anthropic"  # or "openai" or "ollama"
  model: "claude-3-5-sonnet-20241022"
```

### 5. Test It

Run LitReport manually to make sure everything works:

```bash
make run
```

You should see it:

1. Customization

### Finding RSS Feeds

Popular sources:

- **arXiv**: `http://export.arxiv.org/rss/[category]`
  - CS.AI, CS.LG, CS.CL, physics, math, bio, etc.
  - Full list: [arxiv.org/help/rss](https://arxiv.org/help/rss)
- **Nature journals**: `https://www.nature.com/[journal].rss`
- **Science**: Check individual journal websites
- **PubMed**: Set up searches and get RSS feeds
- **bioRxiv/medRxiv**: Available on their websites

### Adjusting Relevance

Edit `config.yaml`:

```yaml
# More keywords = more papers found
keywords:
  - "specific terms"
  - "related to"
  - "your research"

# Add your publications so AI knows your work
publications:
  google_scholar_url: "https://scholar.google.com/citations?user=YOUR_ID"
  # Or list them manually:
  manual_list:
    - "Your important paper title"
```

The AI uses your keywords and publications to judge relevance on a 1-10 scale. Papers scoring 6+ are included in your email.

## Useful Commands

```bash
make run            # Run LitReport now
make latest         # View the latest report in your browser
make stats          # See cache statistics
make clear-all      # Clear all caches (fresh start)
make help           # Show all available commands
```

## Troubleshooting

### No email received

1. Check spam folder
2. Verify email settings in `.env`:
   - `SMTP_USERNAME` = your full email address
   - `SMTP_PASSWORD` = the 16-character app password (no spaces)
   - `EMAIL_FROM` = same as SMTP_USERNAME
3. Test manually with `make run` and watch for errors

### "Authentication failed" error

- Make sure you created an **app password**, not using your regular Gmail password
- 2-Factor Authentication must be enabled on your Google account
- Remove any spaces from the app password

### No papers found

- Check that RSS feed URLs are correct (try opening them in a browser)
- Ensure your keywords match the type of papers in those feeds
- Try running with `make run` to see what's happening

### "Module not found" or "Command not found"

Run `make setup` again to install dependencies

## Advanced Setup (macOS)

<details>
<summary>Click to expand detailed launchd setup</summary>

For more reliable scheduling that runs even after sleep, cchctl load ~/Library/LaunchAgents/com.litreport.daily.plist

```

**Linux/Unix (using cron):**

```bash
crontab -e
# Add this line to run weekdays at 8 AM:
0 8 * * 1-5 cd /path/to/LitReport && make run >> /tmp/litreport.log 2>&1
```

**Note:** Cron won't run if your computer is asleep!

## Scheduling Options

### Option 1: Cron (Simple, but requires laptop to be awake)

**Weekdays only at 8 AM:**

```bash
crontab -e
# Add: 0 8 * * 1-5 cd /Users/ssledzieski/GitHub/LitReport && make run >> /tmp/litreport.log 2>&1
```

**Limitations:**

- Won't run if laptop is asleep/closed
- Jobs are skipped if laptop is off at scheduled time

### Option 2: launchd (Recommended for macOS)

For more reliable scheduling that handles sleep/wake, create a launchd plist:

1. Create `~/Library/LaunchAgents/com.litreport.daily.plist`:

```xml
<?xml version="1.0" encoding="UTF-8"?>
<!DOCTYPE plist PUBLIC "-//Apple//DTD PLIST 1.0//EN" "http://www.apple.com/DTDs/PropertyList-1.0.dtd">
<plist version="1.0">
<dict>
    <key>Label</key>
    <string>com.litreport.daily</string>

    <key>ProgramArguments</key>
    <array>
        <string>/bin/bash</string>
        <string>-l</string>
        <string>-c</string>
        <string>cd /Users/ssledzieski/GitHub/LitReport && /usr/bin/make run</string>
    </array>

    <key>WorkingDirectory</key>
    <string>/Users/ssledzieski/GitHub/LitReport</string>

    <key>StandardOutPath</key>
    <string>/tmp/litreport.log</string>

    <key>StandardErrorPath</key>
    <string>/tmp/litreport_error.log</string>

    <key>StartCalendarInterval</key>
    <array>
        <dict>
            <key>Hour</key>
            <integer>10</integer>
            <key>Minute</key>
            <integer>0</integer>
            <key>Weekday</key>
            <integer>1</integer>
        </dict>
        <dict>
            <key>Hour</key>
            <integer>10</integer>
            <key>Minute</key>
            <integer>0</integer>
            <key>Weekday</key>
            <integer>2</integer>
        </dict>
        <dict>
            <key>Hour</key>
            <integer>10</integer>
This approach runs even after your computer wakes from sleep.

</details>

## How LitReport Works

1. **Learns your research** - Fetches your publications from Google Scholar
2. **Monitors feeds** - Checks RSS feeds for new papers daily
3. **AI analysis** - Compares each paper against your work and keywords
4. **Smart caching** - Remembers papers it's already analyzed (saves API costs!)
5. **Email summary** - Sends you the relevant papers with AI-generated summaries
6. **Local archive** - Saves HTML reports you can browse anytime

## About

LitReport helps researchers stay current without drowning in papers. It's designed to:

- Be simple to set up and use
- Run reliably in the background
- Cost very little to operate (caching minimizes API calls)
- Give you back time for actual research

**Cost estimate:** ~$1-5/month for API calls, depending on number of feeds

## Contributing

Found a bug? Have a feature idea? Pull requests welcome!

For major changes, see `AGENTS.md` for architecture details.

Gmail requires an **app-specific password** (not your regular Gmail password) for sending emails via SMTP.

**Step-by-step setup:**

1. **Enable 2-Factor Authentication on your Google account:**
   - Go to <https://myaccount.google.com/security>
   - Under "How you sign in to Google", enable "2-Step Verification"

2. **Generate an app-specific password:**
   - Go to <https://myaccount.google.com/apppasswords>
   - Select "Mail" and "Other (Custom name)"
   - Name it "LitReport" and click Generate
   - Google will show you a 16-character password (e.g., `abcd efgh ijkl mnop`)

3. **Update your `.env` file:**

   ```bash
   SMTP_USERNAME=your-email@gmail.com
   SMTP_PASSWORD=abcdefghijklmnop  # The 16-char password (no spaces)
   ```

1. **Update your `config.yaml` file:**

   ```yaml
   email:
     smtp_server: "smtp.gmail.com"
     smtp_port: 587
     from_address: "your-email@gmail.com"  # Same as SMTP_USERNAME
   ```

**Alternative email providers:**

- **Outlook/Hotmail**: Use `smtp.office365.com:587`
- **Yahoo**: Use `smtp.mail.yahoo.com:587` (also requires app password)
- **Custom SMTP**: Contact your email provider for SMTP settings

**Troubleshooting:**

- If you get authentication errors, verify your app password was copied correctly (no spaces)
- Make sure `from_address` in `config.yaml` matches `SMTP_USERNAME` in `.env`
- Check that 2FA is enabled on your Google account

### LLM Providers

- **Anthropic**: Get API key from <https://console.anthropic.com/>
- **OpenAI**: Get API key from <https://platform.openai.com/>

### RSS Feeds

Common scientific RSS feeds:

- arXiv: `http://export.arxiv.org/rss/{category}`
- Nature: `https://www.nature.com/{journal}.rss`
- Science: Various feeds available on journal websites

## Project Structure

```
LitReport/
├── config.yaml          # Main configuration
├── .env                 # API keys and secrets
├── Makefile             # Common development tasks
├── pyproject.toml       # Python dependencies
├── src/
│   ├── main.py         # Entry point
│   ├── config.py       # Configuration loader
│   ├── publications.py # Publication fetching
│   ├── feeds.py        # RSS feed parsing
│   ├── llm.py          # LLM provider abstraction
│   ├── paper_cache.py  # Per-paper LLM response cache
│   └── email_sender.py # Email generation and sending
├── data/               # Cached data and tracking
│   ├── paper_cache.json    # Per-paper LLM analyses
│   ├── publications.json   # Cached publications
│   ├── processed.json      # Processed paper URLs
│   └── llm_cache/          # Batch-level LLM cache
└── reports/            # Generated HTML reports
```

## How It Works

1. Fetches your publications from Google Scholar (or manual list)
2. Parses configured RSS feeds for new papers
3. **Checks per-paper cache** for previously analyzed papers
4. Sends uncached papers to LLM for relevance analysis against your work
5. **Caches LLM responses** to avoid duplicate API costs
6. Generates HTML email with relevant papers and key findings
7. **Saves local HTML reports** (7-day retention) for reference
8. Tracks processed papers to avoid duplicates

## License

MIT
