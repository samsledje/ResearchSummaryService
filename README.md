# LitReport

AI-powered scientific literature monitoring tool. Automatically scrapes RSS feeds, identifies relevant papers using LLM comparison against your research, and sends daily email summaries.

## Setup

### Quick Start with Makefile

1. **Install uv (if not already installed):**

   ```bash
   curl -LsSf https://astral.sh/uv/install.sh | sh
   ```

2. **Install dependencies:**

   ```bash
   make setup
   ```

3. **Configure environment variables:**

   ```bash
   cp .env.example .env
   # Edit .env with your API keys and credentials
   ```

4. **Configure settings:**
   - Edit `config.yaml` with your RSS feeds, keywords, and publications
   - Update email settings and LLM preferences

5. **Run manually:**

   ```bash
   make run
   ```

6. **Set up daily cron job (weekdays only):**

   ```bash
   # Edit crontab
   crontab -e

   # Add this line (run at 8 AM, Monday-Friday only)
   0 8 * * 1-5 cd /Users/ssledzieski/GitHub/LitReport && make run >> /tmp/litreport.log 2>&1
   ```

   **Important for macOS users:**
   - Cron jobs won't run if your laptop is asleep/closed
   - For more reliable scheduling, consider using `launchd` (see "Scheduling Options" below)
   - If using cron, ensure your laptop is awake at the scheduled time

### Manual Setup (without Makefile)

Alternatively, you can use uv commands directly:

1. **Install uv (if not already installed):**

   ```bash
   curl -LsSf https://astral.sh/uv/install.sh | sh
   ```

2. **Install dependencies:**

   ```bash
   uv sync
   ```

3. **Configure environment variables:**

   ```bash
   cp .env.example .env
   # Edit .env with your API keys and credentials
   ```

4. **Configure settings:**
   - Edit `config.yaml` with your RSS feeds, keywords, and publications
   - Update email settings and LLM preferences

5. **Run manually:**

   ```bash
   uv run python src/main.py
   ```

6. **Set up daily cron job (weekdays only):**

   ```bash
   # Edit crontab
   crontab -e

   # Add this line (run at 8 AM, Monday-Friday only)
   0 8 * * 1-5 cd /Users/ssledzieski/GitHub/LitReport && uv run python src/main.py >> /tmp/litreport.log 2>&1
   ```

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
            <key>Minute</key>
            <integer>0</integer>
            <key>Weekday</key>
            <integer>3</integer>
        </dict>
        <dict>
            <key>Hour</key>
            <integer>10</integer>
            <key>Minute</key>
            <integer>0</integer>
            <key>Weekday</key>
            <integer>4</integer>
        </dict>
        <dict>
            <key>Hour</key>
            <integer>10</integer>
            <key>Minute</key>
            <integer>0</integer>
            <key>Weekday</key>
            <integer>5</integer>
        </dict>
    </array>

    <key>RunAtLoad</key>
    <false/>

    <key>EnvironmentVariables</key>
    <dict>
        <key>PATH</key>
        <string>/opt/homebrew/bin:/usr/local/bin:/usr/bin:/bin:/usr/sbin:/sbin</string>
    </dict>
</dict>
</plist>
```

   **Important**: Update the path `/opt/homebrew/bin/make` if your `make` is elsewhere:

   ```bash
   which make  # Use this path in ProgramArguments above
   ```

1. Load the job:

```bash
launchctl load ~/Library/LaunchAgents/com.litreport.daily.plist
```

1. **Test immediately** (don't wait for scheduled time):

```bash
# Trigger the job manually to test
launchctl start com.litreport.daily

# Wait a few seconds, then check logs
cat /tmp/litreport.log
cat /tmp/litreport_error.log
```

1. **If still not working**, check these common issues:

```bash
# 1. Check if job is actually loaded
launchctl list | grep litreport
# Should show: PID  Status  Label (if PID is -, job isn't running)

# 2. Check plist syntax
plutil -lint ~/Library/LaunchAgents/com.litreport.daily.plist
# Should show: OK

# 3. Verify make and uv are in PATH
/opt/homebrew/bin/make -v
which uv

# 4. Test the command manually
cd /Users/ssledzieski/GitHub/LitReport && make run
```

1. To unload and reload after changes:

```bash
# Unload old version
launchctl unload ~/Library/LaunchAgents/com.litreport.daily.plist

# Reload with changes
launchctl load ~/Library/LaunchAgents/com.litreport.daily.plist

# Test it
launchctl start com.litreport.daily
```

**Benefits:**

- Runs even after wake from sleep (catches up on missed runs)
- More reliable than cron on macOS
- System-native scheduling
- Separate error logging for easier debugging

## Development

### Using Makefile (Recommended)

```bash
# Code quality
make lint           # Run linter
make format         # Format code
make check          # Lint + format check

# Cache management
make clear-cache        # Clear per-paper LLM cache
make clear-llm-cache    # Clear batch-level LLM cache
make clear-all          # Clear all caches

# Reports
make latest         # Show latest report as plain text
make stats          # Show cache statistics

# Help
make help           # Show all available commands
```

### Manual Commands

**Lint and format code:**

```bash
# Check for issues
uv run ruff check src/

# Auto-fix issues
uv run ruff check --fix src/

# Format code
uv run ruff format src/
```

## Configuration

### Email Setup (Gmail)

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

4. **Update your `config.yaml` file:**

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
