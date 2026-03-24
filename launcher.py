"""ContentEngine Launcher -- Main entry point.

Usage: python launcher.py
"""

import os
import sys

from dotenv import load_dotenv
from rich.console import Console
from rich.panel import Panel
from rich.text import Text

from interview import run_interview
from builder import build_project


console = Console()


def print_banner() -> None:
    banner = Text()
    banner.append("ContentEngine Launcher  v1.0\n", style="bold cyan")
    banner.append("AI Content Pipeline -- New Project", style="white")
    console.print(Panel(
        banner,
        border_style="bright_cyan",
        padding=(1, 6),
    ))
    console.print()


def print_success(output_path: str) -> None:
    lines = [
        "[green bold]Project created at:[/green bold] " + output_path,
        "",
        "[bold]YOUR NEXT STEPS:[/bold]",
        "",
        f"  1. cd {output_path}",
        "  2. python -m venv .venv",
        "  3. source .venv/Scripts/activate  (Windows)",
        "     source .venv/bin/activate      (Mac/Linux)",
        "  4. pip install -r requirements.txt",
        "  5. cp .env.example .env",
        "  6. Add your ANTHROPIC_API_KEY to .env",
        "  7. Open PROMPT_SEQUENCE.md",
        "  8. Open Claude Code in this folder",
        "  9. Paste Prompt 1 -- you're ready to build",
        "",
        "[dim]Estimated build time: ~45 minutes[/dim]",
        "[dim]Estimated weekly API cost: ~$0.15-0.50[/dim]",
    ]
    console.print()
    console.print(Panel(
        "\n".join(lines),
        title="[bold green]Build Complete[/bold green]",
        border_style="green",
        padding=(1, 2),
    ))


def _load_api_key() -> str:
    """Load ANTHROPIC_API_KEY from .env file. Returns empty string if not found."""
    load_dotenv()
    return os.environ.get("ANTHROPIC_API_KEY", "").strip()


def main() -> None:
    print_banner()

    api_key = _load_api_key()

    if not api_key or api_key == "your_key_here":
        console.print(
            "[dim]Note: ANTHROPIC_API_KEY not found in .env. "
            "Import mode (auto-extract from reports) is disabled.[/dim]"
        )
        console.print(
            "[dim]To enable it, copy .env.example to .env and add your key.[/dim]\n"
        )
        api_key = ""

    try:
        # Step 1: Interview (with optional import mode if API key available)
        answers = run_interview(api_key=api_key)

        # Step 2: Build project
        console.print()
        output_path = build_project(answers)

        # Step 3: Success summary
        print_success(output_path)

    except KeyboardInterrupt:
        console.print("\n[yellow]Cancelled.[/yellow]")
        sys.exit(1)


if __name__ == "__main__":
    main()
