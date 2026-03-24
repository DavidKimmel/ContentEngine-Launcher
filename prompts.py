"""Prompt template engine for ContentEngine Launcher.

Generates a complete PROMPT_SEQUENCE.md with all 8 build prompts
fully populated with business-specific details.
"""

from datetime import date
from collections import Counter
import re


def _extract_domain_words(keywords: list[str], content_gaps: list[str]) -> list[str]:
    """Extract the 10 most frequent meaningful nouns from keywords + content_gaps."""
    stop_words = {
        "the", "a", "an", "and", "or", "but", "in", "on", "at", "to", "for",
        "of", "with", "by", "from", "is", "are", "was", "were", "be", "been",
        "being", "have", "has", "had", "do", "does", "did", "will", "would",
        "could", "should", "may", "might", "can", "shall", "how", "what",
        "when", "where", "why", "who", "which", "that", "this", "these",
        "those", "it", "its", "my", "your", "our", "their", "not", "no",
        "all", "each", "every", "any", "some", "most", "more", "less",
        "best", "top", "new", "vs", "near", "me", "i", "about",
    }
    word_counts: Counter[str] = Counter()
    for phrase in keywords + content_gaps:
        words = re.findall(r"[a-zA-Z]{3,}", phrase.lower())
        for w in words:
            if w not in stop_words:
                word_counts[w] += 1
    return [word for word, _ in word_counts.most_common(10)]


def _expert_title(model_desc: str, tone: str) -> str:
    """Derive a professional title from the business model description."""
    lower = (model_desc + " " + tone).lower()
    if any(w in lower for w in ["pt", "rehab", "physical therapy", "sports", "clinic", "healthcare", "wellness", "medical"]):
        return "Doctor of Physical Therapy"
    if any(w in lower for w in ["legal", "law", "attorney"]):
        return "licensed attorney"
    if any(w in lower for w in ["financ", "accounting", "tax", "wealth", "invest"]):
        return "certified financial planner"
    if any(w in lower for w in ["dental", "dentist", "orthodont"]):
        return "licensed dentist"
    if any(w in lower for w in ["tech", "software", "engineer", "ai", "machine learning"]):
        return "senior software engineer"
    if any(w in lower for w in ["market", "brand", "advertis"]):
        return "marketing strategist"
    if any(w in lower for w in ["real estate", "realt", "property"]):
        return "licensed real estate professional"
    return "industry expert"


def _build_config_yaml_block(answers: dict) -> str:
    """Build the config.yaml content as a string."""
    diffs = "\n".join(f'    - "{d}"' for d in answers["differentiators"])
    kws = "\n".join(f'  - "{k}"' for k in answers["keywords"])
    gaps = "\n".join(f'  - "{g}"' for g in answers["content_gaps"])
    pages = "\n".join(f'  - "{p}"' for p in answers["priority_pages"])
    sitemaps = "\n".join(f'  - "{u}"' for u in answers["competitor_sitemaps"]) if answers["competitor_sitemaps"] else '  # No competitor sitemaps configured'
    queries = "\n".join(f'    - "{q}"' for q in answers["research_queries"]) if answers["research_queries"] else '    # No research queries configured'
    proof = f'  proof_point: "{answers["proof_point"]}"' if answers["proof_point"] else '  proof_point: ""'

    return f"""clinic:
  name: "{answers["business_name"]}"
  location: "{answers["location"]}"
  model: "{answers["model"]}"
  target_audience: "{answers["audience"]}"
  tone: "{answers["tone"]}"
  differentiators:
{diffs}
{proof}

pt_keywords:
{kws}

competitor_sitemaps:
{sitemaps}

content_gaps:
{gaps}

priority_pages:
{pages}

research:
  source: "{answers["research_source"]}"
  queries:
{queries}

settings:
  cms_type: "{answers["cms_type"]}"
  max_results_per_source: 20
  min_score_to_generate: 60
  posts_per_run: 3
  output_dir: "drafts"
"""


def _research_scraper_prompt(answers: dict) -> str:
    """Generate the research scraper section based on source choice."""
    source = answers["research_source"]
    if source == "pubmed":
        return """Create `scrapers/pubmed.py`:
- Use Biopython's `Entrez.esearch()` and `Entrez.efetch()` to search PubMed
- Accept a list of search queries from config.yaml
- For each query, fetch the top `max_results_per_source` results
- Extract: title, abstract, authors, publication date, PMID, DOI
- Save results to `db/research_raw.json`
- Add proper rate limiting (0.34s between requests per NCBI guidelines)
- Use email parameter for Entrez (from .env NCBI_EMAIL)"""
    elif source == "arxiv":
        return """Create `scrapers/arxiv.py`:
- Use the arXiv API (export.arxiv.org/api/query) to search papers
- Accept a list of search queries from config.yaml
- For each query, fetch the top `max_results_per_source` results
- Parse the Atom XML response to extract: title, abstract, authors, published date, arxiv_id, PDF link
- Save results to `db/research_raw.json`
- Add proper rate limiting (3s between requests per arXiv guidelines)"""
    elif source == "semantic_scholar":
        return """Create `scrapers/semanticscholar.py`:
- Use the Semantic Scholar API (api.semanticscholar.org/graph/v1/paper/search) to search papers
- Accept a list of search queries from config.yaml
- For each query, fetch the top `max_results_per_source` results
- Extract: title, abstract, authors, year, paperId, citationCount, DOI
- Save results to `db/research_raw.json`
- Add proper rate limiting (1s between requests)
- No API key required for basic access"""
    else:
        return """Skip research scraper creation for now.
- Create a placeholder `scrapers/research.py` with a stub function
- The user will configure a research source later"""


def generate_prompt_sequence(answers: dict) -> str:
    """Generate the complete PROMPT_SEQUENCE.md content."""
    today = date.today().strftime("%Y-%m-%d")
    bname = answers["business_name"]
    location = answers["location"]
    model_desc = answers["model"]
    audience = answers["audience"]
    tone = answers["tone"]
    diffs = answers["differentiators"]
    proof = answers["proof_point"]
    keywords = answers["keywords"]
    gaps = answers["content_gaps"]
    pages = answers["priority_pages"]
    competitors = answers["competitor_sitemaps"]
    research_source = answers["research_source"]
    queries = answers["research_queries"]
    cms = answers["cms_type"]

    domain_words = _extract_domain_words(keywords, gaps)
    domain_words_str = ", ".join(f'"{w}"' for w in domain_words)
    expert = _expert_title(model_desc, tone)
    config_yaml = _build_config_yaml_block(answers)

    diffs_bullets = "\n".join(f"  - {d}" for d in diffs)
    proof_line = f"\n  Proof point: {proof}" if proof else ""
    keywords_str = ", ".join(keywords)
    gaps_str = ", ".join(gaps)
    pages_str = ", ".join(pages)
    queries_bullets = "\n".join(f"  - {q}" for q in queries)
    competitors_bullets = "\n".join(f"  - {u}" for u in competitors) if competitors else "  (none configured)"

    research_scraper = _research_scraper_prompt(answers)

    cms_env_block = ""
    if cms == "wordpress":
        cms_env_block = """WORDPRESS_URL=https://your-site.com
WORDPRESS_USER=
WORDPRESS_APP_PASSWORD="""
    elif cms == "webflow":
        cms_env_block = """WEBFLOW_API_TOKEN=
WEBFLOW_COLLECTION_ID="""
    else:
        cms_env_block = """# CMS credentials (configure for your platform)
CMS_API_URL=
CMS_API_KEY="""

    competitor_sitemap_code = ""
    if competitors:
        sitemap_urls = "\n".join(f'    "{u}",' for u in competitors)
        competitor_sitemap_code = f"""Competitor sitemaps to scrape:
{competitors_bullets}

In `scrapers/competitors.py`, use these URLs as the default sitemap list."""
    else:
        competitor_sitemap_code = """No competitor sitemaps configured yet.
In `scrapers/competitors.py`, load sitemap URLs from config.yaml (currently empty).
The user will add competitor URLs to config.yaml later."""

    return f"""# ContentEngine Build Prompts
# {bname} -- Generated {today}
#
# Instructions: Open this file alongside Claude Code.
# Paste each prompt in order. Wait for Claude Code to
# finish before pasting the next one.
# After each prompt, run the test command shown.

---

## Prompt 1 -- Project Scaffold

**What this builds:** Base folder structure, CLAUDE.md, .env, and initial config

**Paste this into Claude Code:**

```
Set up a ContentEngine project in this directory.

Create these folders: scrapers/, pipeline/, review/, drafts/, db/, logs/

Create empty __init__.py files in: scrapers/, pipeline/, review/, db/

Create a CLAUDE.md with these rules:

# {bname} ContentEngine

## Business Context
- Business: {bname}
- Location: {location}
- Model: {model_desc}
- Audience: {audience}
- Tone: {tone}

## Differentiators
{diffs_bullets}{proof_line}

## Content Rules
- NEVER auto-publish content. All output goes to /drafts/ for human review.
- ALWAYS cite sources with links in every piece of content.
- ALWAYS end blog posts with a CTA that mentions {bname} by name.
- Use a {tone.lower().split('(')[0].strip()} tone in all content.
- Content must highlight what makes {bname} unique vs. competitors.
- Target audience: {audience}.

## Technical Rules
- All config lives in config.yaml
- All secrets live in .env (never commit .env)
- Use /logs/ for operational logs
- Use /db/ for JSON data stores

Create a .env.example file:
ANTHROPIC_API_KEY=sk-ant-xxxxx
CMS_TYPE={cms}
{cms_env_block}

Create a requirements.txt:
anthropic
pytrends
newspaper3k
feedparser
requests
pyyaml
python-dotenv
rich
click
lxml
```

**Then test with:**
```
ls -la && cat CLAUDE.md && cat .env.example
```

---

## Prompt 2 -- Build the Scrapers

**What this builds:** Data collection scripts for trends, research, and competitors

**Paste this into Claude Code:**

```
Build the scraper modules for {bname}'s ContentEngine.

All scrapers read their configuration from config.yaml.

1. Create `scrapers/trends.py`:
   - Use pytrends (Google Trends API) to fetch trending data
   - Accept keywords from config.yaml: {keywords_str}
   - Fetch interest over time, related queries, and related topics
   - Save results to `db/trends_raw.json`
   - Handle rate limiting and retries gracefully

2. {research_scraper}

3. Create `scrapers/competitors.py`:
   - Use newspaper3k and feedparser to scrape competitor content
   - {competitor_sitemap_code}
   - For each competitor URL, extract recent articles/blog posts
   - Extract: title, URL, publish date, summary, word count
   - Save results to `db/competitor_raw.json`
   - Handle errors gracefully (skip unreachable sites)

4. Create `scrapers/run_all.py`:
   - Import and run all three scrapers in sequence
   - Print status updates using rich console
   - Save a combined manifest to `db/scrape_manifest.json` with timestamps

All scrapers should:
- Use config.yaml for all parameters
- Load API keys from .env
- Write to the db/ folder
- Log operations to logs/scraper.log
- Handle network errors without crashing
```

**Then test with:**
```
python -c "from scrapers import trends; print('trends OK')"
python -c "from scrapers import competitors; print('competitors OK')"
```

---

## Prompt 3 -- Config + Scorer

**What this builds:** Complete config.yaml and content scoring pipeline

**Paste this into Claude Code:**

```
Create the complete config.yaml for {bname}'s ContentEngine:

{config_yaml}

Then create `pipeline/scorer.py`:

Build a content relevance scorer that:
1. Loads all raw data from db/ (trends, research, competitors)
2. Scores each potential topic on a 0-100 scale based on:
   - Keyword relevance (does it match our keywords?)
   - Trend momentum (is it trending up?)
   - Content gap fit (does it fill a gap we identified?)
   - Competitor coverage (are competitors covering this? If yes, we need a better take)
   - Research backing (is there research supporting this topic?)
3. Weights:
   - keyword_match: 25
   - trend_score: 20
   - gap_fit: 25
   - competitor_angle: 15
   - research_backing: 15
4. Outputs ranked topics to `db/scored_topics.json`
5. Only passes topics scoring >= min_score_to_generate (from config) to the generation phase
6. Logs scoring details to logs/scorer.log

The scorer should use the config.yaml values for all thresholds and weights.
```

**Then test with:**
```
python -c "from pipeline.scorer import score_topics; print('scorer OK')"
cat config.yaml
```

---

## Prompt 4a -- Fix Research Queries + Scorer Polish

**What this builds:** Refined research queries and domain-aware scoring filters

**Paste this into Claude Code:**

```
Update the ContentEngine for {bname}:

1. In config.yaml, verify these research queries are set:
{queries_bullets}

2. In pipeline/scorer.py, add a domain relevance filter.
   Before scoring, check if the content contains domain-relevant terms.
   Use this domain word list: [{domain_words_str}]

   A topic must contain at least 2 domain words (case-insensitive) to
   be considered relevant. Filter out topics that don't meet this threshold
   before running the full scoring algorithm.

3. Add a "freshness" bonus to the scorer:
   - Content from the last 7 days gets +10 bonus points
   - Content from the last 30 days gets +5 bonus points
   - Older content gets no bonus

4. Add deduplication:
   - If two topics have >80% title similarity (using difflib.SequenceMatcher),
     keep only the higher-scoring one
   - Log deduplicated topics to logs/scorer.log
```

**Then test with:**
```
python -c "from pipeline.scorer import score_topics; print('scorer with filters OK')"
```

---

## Prompt 5 -- Generation Pipeline

**What this builds:** Three-agent content generation pipeline (outline, draft, SEO)

**Paste this into Claude Code:**

```
Build the three-agent content generation pipeline for {bname}.

Create `pipeline/generator.py` with three Claude API agents:

AGENT 1 -- Outline Agent
System prompt:
"You are a content strategist for {bname}, located in {location}.
{bname} is a {model_desc} serving {audience}.

Key differentiators:
{diffs_bullets}
{f"Proven outcome: {proof}" if proof else ""}

Content gaps to fill: {gaps_str}

Your job: Given a scored topic, create a detailed blog post outline with:
- A compelling headline (include location if relevant)
- 4-6 main sections with subpoints
- Key statistics or research to cite
- A unique angle that highlights {bname}'s differentiators
- Target word count: 1200-1800 words
Output as structured JSON."

AGENT 2 -- Draft Agent
System prompt:
"You are a {expert} and content writer for {bname}.
Write in a {tone.lower().split('(')[0].strip()} tone.
Your audience is {audience}.

Writing rules:
- Write as a knowledgeable {expert}, not a marketer
- Use research citations with links
- Include practical, actionable advice
- Avoid generic filler content
- Every post must end with a CTA mentioning {bname} by name
- Format in Markdown with proper headings (H2, H3)
- Target {audience} specifically -- use language they relate to"

AGENT 3 -- SEO Agent
System prompt:
"You are an SEO specialist optimizing content for {bname} in {location}.
CMS platform: {cms}

Optimize each draft for:
- Meta title (50-60 chars, include primary keyword)
- Meta description (150-160 chars, include CTA)
- URL slug (lowercase, hyphenated, include keyword)
- Internal linking suggestions to these priority pages: {pages_str}
- Schema markup recommendations (Article, LocalBusiness)
- Readability: short paragraphs, bullet points, headers every 300 words
- Keyword density: primary keyword 1-2%, secondary keywords naturally placed
Output the optimized draft plus a metadata JSON block."

Pipeline flow:
1. Load top-scoring topics from db/scored_topics.json
2. For each topic (up to posts_per_run from config):
   a. Outline Agent generates outline
   b. Draft Agent writes full post from outline
   c. SEO Agent optimizes and adds metadata
3. Save each completed post to drafts/YYYY-MM-DD-slug.md
4. Save generation metadata to db/generation_log.json
5. Log all operations to logs/generator.log

Use the Anthropic Python SDK. Load ANTHROPIC_API_KEY from .env.
Handle API errors with retries (max 3, exponential backoff).
```

**Then test with:**
```
python -c "from pipeline.generator import generate_posts; print('generator OK')"
```

---

## Prompt 6 -- Fix Scrapers + Review Workflow

**What this builds:** Scraper fixes, human review queue, and approval workflow

**Paste this into Claude Code:**

```
Fix and enhance the {bname} ContentEngine:

1. SCRAPER FIXES:
   - Ensure all scrapers handle empty results gracefully
   - Add retry logic (3 attempts with exponential backoff)
   - Validate all URLs before fetching
   - Add timeout handling (30s per request)

2. REVIEW WORKFLOW:
   Create `review/reviewer.py`:
   - Scan drafts/ for new .md files without a corresponding .review file
   - For each unreviewed draft, create a review checklist:
     * Factual accuracy flag (manual check required)
     * Source citations present and linked
     * Tone matches "{tone.lower().split('(')[0].strip()}" guidelines
     * CTA mentions {bname} by name
     * Word count in range (1200-1800)
     * SEO metadata present
     * No competitor names mentioned positively
   - Save checklist to review/YYYY-MM-DD-slug.review.json
   - Print review summary using rich tables

3. Create `review/approve.py`:
   - CLI tool to approve/reject drafts
   - Approved drafts get moved to a "ready" status in the review JSON
   - Rejected drafts get a "revision_needed" status with notes
   - Only "ready" drafts can be published
```

**Then test with:**
```
python -c "from review.reviewer import review_drafts; print('reviewer OK')"
python -c "from review.approve import approve_draft; print('approver OK')"
```

---

## Prompt 7 -- CMS Publisher + Scheduler + README

**What this builds:** CMS integration, cron scheduling, and project README

**Paste this into Claude Code:**

```
Build the publishing and scheduling layer for {bname}'s ContentEngine.

1. Create `pipeline/publisher.py`:
   CMS type: {cms}
{"   - Integrate with WordPress REST API (wp-json/wp/v2/posts)" if cms == "wordpress" else "   - Integrate with Webflow CMS API (collections/items)" if cms == "webflow" else "   - Create a generic publisher that saves formatted output to drafts/ready/"}
   - Only publish drafts with "ready" status in their review JSON
   - Set posts as DRAFT in the CMS (never auto-publish)
   - Upload with: title, content, meta description, slug, categories
   - Log all publish actions to logs/publisher.log
   - Handle API errors gracefully

2. Create `run.py` -- main CLI using Click:
   Commands:
   - `python run.py scrape` -- run all scrapers
   - `python run.py score` -- run the scorer
   - `python run.py generate` -- run the generation pipeline
   - `python run.py review` -- run the review workflow
   - `python run.py publish` -- publish approved drafts
   - `python run.py full` -- run the complete pipeline (scrape -> score -> generate -> review)
   Each command should print status using rich and log to logs/

3. Create `scheduler.py`:
   - Use Python's schedule library (add to requirements.txt)
   - Default schedule: run full pipeline weekly on Monday at 9am
   - Configurable via config.yaml
   - Log scheduled runs to logs/scheduler.log

4. Create a comprehensive README.md for the {bname} ContentEngine:
   - Project overview and purpose
   - Setup instructions (venv, pip install, .env)
   - Usage guide for each CLI command
   - Pipeline architecture explanation
   - Configuration reference (config.yaml fields)
   - Folder structure reference
   - Troubleshooting section
```

**Then test with:**
```
python run.py --help
python run.py scrape --help
```

---

## Prompt 8 -- Generate WORKFLOW.md

**What this builds:** Operational workflow documentation for running the pipeline weekly

**Paste this into Claude Code:**

```
Create a WORKFLOW.md that documents the complete weekly content
workflow for this ContentEngine project.

Include:
1. Pre-flight checklist (API keys set, config reviewed)
2. Weekly execution steps with exact commands
3. Review process (how to review and approve drafts)
4. Publishing process
5. Monitoring and logs
6. Troubleshooting common issues
7. Monthly maintenance tasks (update keywords, refresh competitors, review performance)

Make it practical and step-by-step so a non-technical team member
can follow it.
```

**Then test with:**
```
cat WORKFLOW.md
```

---

# Build Complete!
#
# After running all 8 prompts, your {bname} ContentEngine is ready.
# Run: python run.py full
# Then review drafts in the drafts/ folder.
"""
