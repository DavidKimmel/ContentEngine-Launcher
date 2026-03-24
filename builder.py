"""Project folder + file generation for ContentEngine Launcher."""

import os
from pathlib import Path
from datetime import date

import yaml
from rich.console import Console
from rich.progress import Progress, SpinnerColumn, TextColumn

from prompts import generate_prompt_sequence


console = Console()


def _build_config(answers: dict) -> dict:
    """Build the config.yaml data structure from answers."""
    return {
        "clinic": {
            "name": answers["business_name"],
            "location": answers["location"],
            "model": answers["model"],
            "target_audience": answers["audience"],
            "tone": answers["tone"],
            "differentiators": answers["differentiators"],
            "proof_point": answers["proof_point"] or "",
        },
        "pt_keywords": answers["keywords"],
        "competitor_sitemaps": answers["competitor_sitemaps"],
        "content_gaps": answers["content_gaps"],
        "priority_pages": answers["priority_pages"],
        "research": {
            "source": answers["research_source"],
            "queries": answers["research_queries"],
        },
        "settings": {
            "cms_type": answers["cms_type"],
            "max_results_per_source": 20,
            "min_score_to_generate": 60,
            "posts_per_run": 3,
            "output_dir": "drafts",
        },
    }


def _build_env_example(answers: dict) -> str:
    """Generate .env.example content based on CMS type."""
    lines = [
        "# ContentEngine Environment Variables",
        f"# Generated for: {answers['business_name']}",
        "",
        "# Anthropic API Key (required)",
        "ANTHROPIC_API_KEY=sk-ant-xxxxx",
        "",
        f"CMS_TYPE={answers['cms_type']}",
        "",
    ]

    cms = answers["cms_type"]
    if cms == "wordpress":
        lines.extend([
            "# WordPress credentials",
            "WORDPRESS_URL=https://your-site.com",
            "WORDPRESS_USER=",
            "WORDPRESS_APP_PASSWORD=",
        ])
    elif cms == "webflow":
        lines.extend([
            "# Webflow credentials",
            "WEBFLOW_API_TOKEN=",
            "WEBFLOW_COLLECTION_ID=",
        ])
    else:
        lines.extend([
            "# CMS credentials (configure for your platform)",
            "CMS_API_URL=",
            "CMS_API_KEY=",
        ])

    if answers["research_source"] == "pubmed":
        lines.extend([
            "",
            "# NCBI/PubMed (required for PubMed scraper)",
            "NCBI_EMAIL=your-email@example.com",
        ])

    return "\n".join(lines) + "\n"


def _build_claude_md(answers: dict) -> str:
    """Generate a customized CLAUDE.md."""
    diffs = "\n".join(f"- {d}" for d in answers["differentiators"])
    proof_line = f"\nProof point: {answers['proof_point']}" if answers["proof_point"] else ""
    tone_short = answers["tone"].lower().split("(")[0].strip()

    return f"""# {answers["business_name"]} ContentEngine

## Business Context
- **Business:** {answers["business_name"]}
- **Location:** {answers["location"]}
- **Model:** {answers["model"]}
- **Audience:** {answers["audience"]}
- **Tone:** {answers["tone"]}

## Differentiators
{diffs}{proof_line}

## Content Rules
- NEVER auto-publish content. All output goes to /drafts/ for human review.
- ALWAYS cite sources with links in every piece of content.
- ALWAYS end blog posts with a CTA that mentions {answers["business_name"]} by name.
- Use a {tone_short} tone in all content.
- Content must highlight what makes {answers["business_name"]} unique vs. competitors.
- Target audience: {answers["audience"]}.

## Technical Rules
- All config lives in config.yaml
- All secrets live in .env (never commit .env)
- Use /logs/ for operational logs
- Use /db/ for JSON data stores
- Use /drafts/ for generated content awaiting review
"""


def _build_run_py() -> str:
    """Generate a minimal run.py CLI stub."""
    return '''"""ContentEngine CLI — run pipeline commands."""

import click
from rich.console import Console

console = Console()


@click.group()
def cli():
    """ContentEngine pipeline commands."""
    pass


@cli.command()
def scrape():
    """Run all scrapers to collect raw data."""
    console.print("[yellow]Run Prompt 2 from PROMPT_SEQUENCE.md to build this command.[/yellow]")


@cli.command()
def score():
    """Score and rank collected topics."""
    console.print("[yellow]Run Prompt 3 from PROMPT_SEQUENCE.md to build this command.[/yellow]")


@cli.command()
def generate():
    """Generate content drafts from top-scoring topics."""
    console.print("[yellow]Run Prompt 5 from PROMPT_SEQUENCE.md to build this command.[/yellow]")


@cli.command()
def review():
    """Run the review workflow on generated drafts."""
    console.print("[yellow]Run Prompt 6 from PROMPT_SEQUENCE.md to build this command.[/yellow]")


@cli.command()
def publish():
    """Publish approved drafts to CMS."""
    console.print("[yellow]Run Prompt 7 from PROMPT_SEQUENCE.md to build this command.[/yellow]")


if __name__ == "__main__":
    cli()
'''


def _build_requirements() -> str:
    """Generate requirements.txt for the ContentEngine project."""
    return "\n".join([
        "anthropic",
        "pytrends",
        "newspaper3k",
        "feedparser",
        "requests",
        "pyyaml",
        "python-dotenv",
        "rich",
        "click",
        "lxml",
    ]) + "\n"


def build_project(answers: dict) -> str:
    """Create a complete ContentEngine project at answers['output_path'].

    Returns the output path as a string.
    """
    output = Path(answers["output_path"])

    with Progress(
        SpinnerColumn(),
        TextColumn("[progress.description]{task.description}"),
        console=console,
    ) as progress:
        # Step 1 — Create folder structure
        task = progress.add_task("Creating folder structure...", total=None)
        dirs = ["scrapers", "pipeline", "review", "drafts", "db", "logs"]
        for d in dirs:
            (output / d).mkdir(parents=True, exist_ok=True)
        progress.update(task, description="[green]Folder structure created[/green]")

        # Step 2 — Write config.yaml
        task2 = progress.add_task("Writing config.yaml...", total=None)
        config_data = _build_config(answers)
        config_path = output / "config.yaml"
        with open(config_path, "w", encoding="utf-8") as f:
            yaml.dump(config_data, f, default_flow_style=False, sort_keys=False, allow_unicode=True)
        progress.update(task2, description="[green]config.yaml written[/green]")

        # Step 3 — Write .env.example
        task3 = progress.add_task("Writing .env.example...", total=None)
        env_path = output / ".env.example"
        env_path.write_text(_build_env_example(answers), encoding="utf-8")
        progress.update(task3, description="[green].env.example written[/green]")

        # Step 4 — Write CLAUDE.md
        task4 = progress.add_task("Writing CLAUDE.md...", total=None)
        claude_path = output / "CLAUDE.md"
        claude_path.write_text(_build_claude_md(answers), encoding="utf-8")
        progress.update(task4, description="[green]CLAUDE.md written[/green]")

        # Step 5 — Write placeholder __init__.py files
        task5 = progress.add_task("Writing __init__.py placeholders...", total=None)
        for pkg in ["scrapers", "pipeline", "review", "db"]:
            init_path = output / pkg / "__init__.py"
            init_path.write_text("", encoding="utf-8")
        progress.update(task5, description="[green]__init__.py files written[/green]")

        # Step 6 — Write requirements.txt
        task6 = progress.add_task("Writing requirements.txt...", total=None)
        req_path = output / "requirements.txt"
        req_path.write_text(_build_requirements(), encoding="utf-8")
        progress.update(task6, description="[green]requirements.txt written[/green]")

        # Step 7 — Write PROMPT_SEQUENCE.md
        task7 = progress.add_task("Generating PROMPT_SEQUENCE.md...", total=None)
        prompt_content = generate_prompt_sequence(answers)
        prompt_path = output / "PROMPT_SEQUENCE.md"
        prompt_path.write_text(prompt_content, encoding="utf-8")
        progress.update(task7, description="[green]PROMPT_SEQUENCE.md written[/green]")

        # Step 8 — Write run.py stub
        task8 = progress.add_task("Writing run.py stub...", total=None)
        run_path = output / "run.py"
        run_path.write_text(_build_run_py(), encoding="utf-8")
        progress.update(task8, description="[green]run.py written[/green]")

    return str(output)
