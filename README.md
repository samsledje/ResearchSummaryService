# Research Summary Service (RSS) 📚

**AI-powered literature monitoring that delivers relevant papers to your inbox daily.**

Research Summary Service monitors scientific RSS feeds (yes, RSS for RSS feeds!), uses AI to identify papers related to your research, and emails you a personalized summary every morning.

---

## What It Does

- 🔍 **Monitors** RSS feeds from arXiv, bioRxiv, Nature, and other journals
- 🤖 **Analyzes** each paper with AI to determine relevance to your research
- 📧 **Emails** you a daily digest with summaries of relevant papers
- 🚀 **Runs automatically** via GitHub Actions (no server needed)

---

## Installation (Local)

### 1. Install uv Package Manager

```bash
curl -LsSf https://astral.sh/uv/install.sh | sh
```

### 2. Clone and Setup

```bash
git clone https://github.com/yourusername/research-summary-service.git
cd research-summary-service
make setup
```

### 3. Get API Keys

Choose your LLM provider:

- **OpenAI (GPT)**: [platform.openai.com](https://platform.openai.com/) → API Keys → Create new secret key
- **Anthropic (Claude)**: [console.anthropic.com](https://console.anthropic.com/) → API Keys → Create key
- **Ollama (Local)**: [Download Ollama](https://ollama.ai/) → Run `ollama pull llama3.2:3b` (free, no API key needed)

**Gmail App Password** (for sending emails):

1. Enable 2FA: [myaccount.google.com/security](https://myaccount.google.com/security)
2. Create app password: [myaccount.google.com/apppasswords](https://myaccount.google.com/apppasswords)
3. Select "Mail" → "Other (Custom name)" → Name it "Research Summary Service"
4. Copy the 16-character password

### 4. Configure Environment

Create `.env` file:

```bash
cp .env.example .env
```

Edit `.env` with your credentials:

```bash
# Choose ONE LLM provider
OPENAI_API_KEY=sk-xxxxx                 # If using GPT
# ANTHROPIC_API_KEY=sk-ant-xxxxx        # If using Claude
# (Ollama doesn't need API key)

# Email (Gmail)
SMTP_USERNAME=your-email@gmail.com
SMTP_PASSWORD=abcdefghijklmnop          # 16-char app password (no spaces!)
EMAIL_FROM=your-email@gmail.com
```

### 5. Customize Configuration

Edit `config.yaml`:

```yaml
user:
  name: "Your Name"
  email: "your-email@gmail.com"

keywords:
  - "your research topic"
  - "another keyword"
  - "specific method"

feeds:
  - name: "arXiv AI"
    url: "http://export.arxiv.org/rss/cs.AI"
  # Add more feeds below

llm:
  provider: "openai"              # or "anthropic" or "ollama"
  model: "gpt-4o-mini"            # Cost-effective option
```

### 6. Test Run

```bash
make run
```

Check your email for the digest!

---

## GitHub Actions Setup (Recommended)

### 1. Complete Local Installation First

Follow steps 1-6 above to set up locally and verify it works with `make run`.

### 2. Push to GitHub

```bash
git add .
git commit -m "Initial Research Summary Service setup"
git push origin main
```

**Note:** Your repository can be **private** - GitHub Actions works on private repos with 2,000 free minutes/month (way more than you'll use).

### 3. Add Repository Secrets

On GitHub, go to: **Settings** → **Secrets and variables** → **Actions** → **New repository secret**

Add these secrets (values from your `.env` file):

| Secret Name | Value |
|-------------|-------|
| `OPENAI_API_KEY` | Your OpenAI API key (if using GPT) |
| `ANTHROPIC_API_KEY` | Your Anthropic API key (if using Claude) |
| `SMTP_USERNAME` | Your Gmail address |
| `SMTP_PASSWORD` | Your Gmail app password (16 characters) |
| `EMAIL_FROM` | Your Gmail address (same as SMTP_USERNAME) |

### 4. Enable Actions

Go to the **Actions** tab in your repository → Enable workflows.

The workflow is already configured in `.github/workflows/daily-digest.yml` to run at **6 AM UTC** (1-2 AM EST) every day.

### 5. Test the Workflow

- Go to **Actions** tab → **Daily Literature Digest** workflow
- Click **Run workflow** → **Run workflow** (manual trigger)
- Watch the logs to verify it completes successfully
- Check your email!

### 6. Monitor Runs

- **View history:** Actions tab shows all runs
- **Email notifications:** Settings → Notifications → ✅ Send notifications for failed workflows
- **Logs:** Click any run to see detailed execution logs

**Cost:** ~$0.04-0.20/month for LLM API calls, $0 for GitHub Actions.

---

## Configuration Reference

### Important Parameters

**`config.yaml` settings:**

```yaml
# Processing settings
processing:
  days_to_check: 5              # How far back to look for papers (in days)
  relevance_threshold: 6        # Minimum score (1-10) to include in email
                                # Lower = more papers, Higher = fewer but more relevant

# LLM settings
llm:
  provider: "openai"            # "openai", "anthropic", or "ollama"
  model: "gpt-4o-mini"          # Cost-effective ($0.12/month typical usage)
                                # Alternatives: "gpt-4o", "claude-3-5-sonnet-20241022"
  batch_size: 10                # Papers analyzed per API call
                                # (Don't change - LLMs get lazy with larger batches)

# Publications (helps AI understand your research)
publications:
  google_scholar_url: "https://scholar.google.com/citations?user=YOUR_ID"
  # OR manually list key papers:
  manual_list:
    - "Your important paper title"
```

### Finding RSS Feeds

**Popular sources:**

- **arXiv:** `http://export.arxiv.org/rss/{category}`
  - Replace `{category}` with: cs.AI, cs.LG, cs.CL, q-bio, physics, math, etc.
  - Full list: [arxiv.org/help/rss](https://arxiv.org/help/rss)

- **bioRxiv/medRxiv:** Available on journal websites
  - Example: `http://connect.biorxiv.org/biorxiv_xml.php?subject=bioinformatics`

- **Nature:** `https://www.nature.com/{journal}.rss`
  - Replace `{journal}` with: nature, nmeth, nbt, etc.

- **PubMed:** Create saved searches and get RSS feeds

- **PLoS, PNAS, etc.:** Check individual journal websites for RSS links

---

## Useful Commands

```bash
make run              # Run Research Summary Service now
make latest           # View latest HTML report
make stats            # Show cache statistics
make clear-all        # Clear all caches (fresh start)
make clear-cache      # Clear paper-level cache
make clear-mypubs     # Clear publications cache
make help             # Show all commands
```

---

## Troubleshooting

### No Email Received

1. **Check spam folder**
2. **Verify `.env` settings:**
   - `SMTP_USERNAME` = your full Gmail address
   - `SMTP_PASSWORD` = 16-character app password (no spaces)
   - `EMAIL_FROM` = same as SMTP_USERNAME
3. **Verify 2FA enabled** on Google account
4. **Test locally:** Run `make run` and watch for error messages

### Authentication Failed Error

- Use **app password**, not your regular Gmail password
- Remove any spaces from the app password
- Verify 2FA is enabled on your Google account
- Double-check the password was copied correctly

### No Papers Found

- **Check feeds are accessible:** Open feed URLs in your browser
- **Keywords too specific:** Try broader terms
- **Already processed:** Use `make clear-all` to reset and reprocess everything
- **Days to check:** Increase `processing.days_to_check` in config.yaml

### Only Getting 4-5 Papers

This is normal! Research Summary Service **avoids reprocessing papers** you've already seen:

- Papers are tracked in `data/processed.json`
- Only **new** papers since your last run are analyzed
- This saves you API costs
- Use `make clear-all` to reset if you want to reprocess old papers

### Module Not Found / Command Not Found

```bash
make setup  # Reinstall dependencies
```

---

## License

MIT License - see LICENSE file for details.

---

## Support

- **Issues:** [github.com/yourusername/research-summary-service/issues](https://github.com/yourusername/research-summary-service/issues)
- **Development docs:** See `AGENTS.md` for architecture details
