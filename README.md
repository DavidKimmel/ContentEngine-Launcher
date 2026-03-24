# ContentEngine Launcher

A standalone interactive CLI that interviews you about a new business, then generates a complete ready-to-run ContentEngine project -- config files, folder structure, CLAUDE.md, and a fully populated 8-prompt build guide you paste into Claude Code to construct the entire pipeline.

## Setup

```bash
pip install -r requirements.txt
```

## Usage

```bash
python launcher.py
```

The launcher walks you through a guided interview in four sections:

1. **Business Profile** -- name, location, audience, tone
2. **Differentiators** -- what makes the business unique
3. **Keywords & Content** -- search terms, content gaps, priority pages
4. **Sources & Publishing** -- competitors, research source, CMS type

After confirming your answers, it generates a complete project scaffold.

## Import Mode

If you have a competitor analysis or SEO audit, the launcher can extract all configuration automatically. When prompted, choose option 1-3 and either:
- Enter the file path to your report (supports .html, .md, .txt)
- Paste the content directly and type DONE when finished

Claude will extract business details, competitor URLs, keywords, content gaps, and differentiators automatically. You review and confirm before anything is written.

Supported report types:
- Competitor analysis (like the Resurgent report)
- SEO audits with keyword gap analysis
- Marketing strategy documents
- Any document describing the business, competitors, or content opportunities

To enable import mode, copy `.env.example` to `.env` and add your `ANTHROPIC_API_KEY`. Without an API key, the launcher skips the import option and goes straight to the manual questionnaire.

## What Gets Created

```
your-project/
  config.yaml            # Full pipeline configuration
  .env.example           # Environment variable template
  CLAUDE.md              # AI assistant rules for this business
  PROMPT_SEQUENCE.md     # 8 prompts to paste into Claude Code
  run.py                 # CLI stub (gets built out by the prompts)
  requirements.txt       # Python dependencies for the pipeline
  scrapers/              # Data collection scripts (built by prompts)
  pipeline/              # Scoring + generation (built by prompts)
  review/                # Human review workflow (built by prompts)
  drafts/                # Generated content lands here
  db/                    # JSON data stores
  logs/                  # Operational logs
```

## Using PROMPT_SEQUENCE.md

After the launcher creates your project:

1. `cd` into the generated project folder
2. Set up a virtual environment and install dependencies
3. Copy `.env.example` to `.env` and add your API key
4. Open the folder in Claude Code
5. Open `PROMPT_SEQUENCE.md` and paste each prompt in order (1 through 8)
6. Wait for Claude Code to finish each prompt before pasting the next

Each prompt builds a specific part of the pipeline. The full build takes roughly 45 minutes.

## Supported Research Sources

| Source | Best For |
|--------|----------|
| PubMed | Healthcare, medicine, fitness, wellness |
| arXiv | Technology, engineering, AI, math |
| Semantic Scholar | Broad academic research across disciplines |
| None | Skip research scraping for now |

## Supported CMS Types

| CMS | Integration |
|-----|------------|
| WordPress | REST API (wp-json/wp/v2/posts) |
| Webflow | CMS API (collections/items) |
| Generic | File-based output for manual upload |

## Running for a New Business

Just run `python launcher.py` again. Each run creates an independent project in its own folder. You can generate as many ContentEngine projects as you need.
