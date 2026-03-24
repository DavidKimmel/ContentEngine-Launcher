"""Guided Q&A workflow for ContentEngine Launcher."""

import re
from typing import Optional

from rich.console import Console
from rich.panel import Panel
from rich.prompt import Prompt, Confirm
from rich.status import Status
from rich.table import Table
from rich.text import Text

from importer import extract_from_reports, load_source


console = Console()

TONE_OPTIONS = {
    "1": "Warm and empowering (healthcare, wellness)",
    "2": "Authoritative and technical (legal, finance)",
    "3": "Friendly and conversational (retail, lifestyle)",
    "4": "Professional and trust-based (B2B services)",
}

RESEARCH_OPTIONS = {
    "1": ("pubmed", "PubMed (healthcare, medicine, fitness)"),
    "2": ("arxiv", "arXiv (technology, engineering, AI)"),
    "3": ("semantic_scholar", "Semantic Scholar (broad academic)"),
    "4": ("none", "Skip research scraping for now"),
}

CMS_OPTIONS = {
    "1": ("wordpress", "WordPress"),
    "2": ("webflow", "Webflow"),
    "3": ("generic", "Other / I'll configure later"),
}

# Ordered list of editable fields for import mode
EDITABLE_FIELDS = [
    ("business_name", "Business Name"),
    ("location", "Location"),
    ("model", "Business Model"),
    ("audience", "Target Audience"),
    ("tone", "Tone"),
    ("differentiators", "Differentiators"),
    ("proof_point", "Proof Point"),
    ("keywords", "Keywords"),
    ("content_gaps", "Content Gaps"),
    ("priority_pages", "Priority Pages"),
    ("competitor_sitemaps", "Competitor Sitemaps"),
    ("research_queries", "Research Queries"),
]


def _slugify(name: str) -> str:
    slug = name.lower().strip()
    slug = re.sub(r"[^a-z0-9]+", "-", slug)
    return slug.strip("-")


def _section_header(title: str, number: int) -> None:
    console.print()
    console.print(Panel(
        f"[bold cyan]SECTION {number}[/bold cyan]  [white]{title}[/white]",
        border_style="cyan",
        padding=(0, 2),
    ))
    console.print()


def _ask(
    prompt_text: str,
    example: Optional[str] = None,
    required: bool = True,
    default: str = "",
) -> str:
    hint = f"  [dim](example: {example})[/dim]" if example else ""
    default_hint = f"  [dim][default: {default}][/dim]" if default else ""
    while True:
        value = Prompt.ask(f"{prompt_text}{hint}{default_hint}")
        if value.strip():
            return value.strip()
        if default:
            return default
        if not required:
            return ""
        console.print("[red]This field is required.[/red]")


def _ask_list(
    prompt_text: str,
    min_count: int = 0,
    instructions: str = "Enter one per line, blank line when done",
    defaults: Optional[list[str]] = None,
) -> list[str]:
    console.print(f"{prompt_text}")
    console.print(f"  [dim]{instructions}[/dim]")
    if defaults:
        console.print(f"  [dim]Current values: {', '.join(defaults)}[/dim]")
        console.print(f"  [dim]Press Enter on empty to keep current values[/dim]")
    items: list[str] = []
    while True:
        value = Prompt.ask(f"  [{len(items) + 1}]")
        if not value.strip():
            if items:
                break
            if defaults and len(defaults) >= min_count:
                return defaults
            if len(items) >= min_count:
                break
            console.print(f"[red]At least {min_count} entries required ({len(items)} so far).[/red]")
            continue
        items.append(value.strip())
    return items


def _ask_menu(prompt_text: str, options: dict[str, str], default: str = "") -> str:
    console.print(f"\n{prompt_text}")
    for key, label in options.items():
        console.print(f"  [cyan]{key}.[/cyan] {label}")
    if default:
        console.print(f"  [dim]Current: {default}[/dim]")
    while True:
        choice = Prompt.ask("Pick a number (or type a custom answer)")
        if choice.strip() in options:
            return options[choice.strip()]
        if choice.strip():
            return choice.strip()
        if default:
            return default
        console.print("[red]Please enter a valid choice.[/red]")


def _display_summary(answers: dict) -> None:
    table = Table(title="Project Configuration Summary", show_lines=True)
    table.add_column("Field", style="cyan", min_width=20)
    table.add_column("Value", style="white")

    table.add_row("Business Name", answers["business_name"])
    table.add_row("Location", answers["location"])
    table.add_row("Business Model", answers["model"])
    table.add_row("Target Audience", answers["audience"])
    table.add_row("Tone", answers["tone"])
    table.add_row("Differentiators", "\n".join(f"- {d}" for d in answers["differentiators"]))
    table.add_row("Proof Point", answers["proof_point"] or "(none)")
    table.add_row("Keywords", ", ".join(answers["keywords"]))
    table.add_row("Content Gaps", ", ".join(answers["content_gaps"]))
    table.add_row("Priority Pages", ", ".join(answers["priority_pages"]))
    table.add_row(
        "Competitor Sitemaps",
        "\n".join(answers["competitor_sitemaps"]) if answers["competitor_sitemaps"] else "(none)",
    )
    table.add_row("Research Source", answers["research_source"])
    table.add_row("Research Queries", "\n".join(f"- {q}" for q in answers["research_queries"]))
    table.add_row("CMS Type", answers["cms_type"])
    table.add_row("Output Path", answers["output_path"])

    console.print()
    console.print(table)
    console.print()


def _display_extracted(extracted: dict) -> None:
    """Display extracted answers in a numbered table for review."""
    table = Table(title="Extracted Configuration", show_lines=True)
    table.add_column("#", style="dim", width=3)
    table.add_column("Field", style="cyan", min_width=20)
    table.add_column("Extracted Value", style="white")

    for i, (key, label) in enumerate(EDITABLE_FIELDS, 1):
        value = extracted.get(key, "")
        if isinstance(value, list):
            display = ", ".join(value) if value else "(empty)"
        else:
            display = value or "(empty)"
        table.add_row(str(i), label, display)

    console.print()
    console.print(table)

    confidence = extracted.get("confidence_notes", "")
    if confidence:
        console.print()
        console.print(Panel(
            confidence,
            title="[yellow]Confidence Notes[/yellow]",
            border_style="yellow",
            padding=(0, 2),
        ))

    console.print()


def _is_file_path(text: str) -> bool:
    """Check if input looks like a file path rather than pasted content."""
    text = text.strip()
    if "/" in text or "\\" in text:
        return True
    if re.search(r"\.(html|md|txt|pdf|csv|doc|docx)$", text, re.IGNORECASE):
        return True
    return False


def _collect_document(doc_type: str) -> str:
    """Collect a single document from file path or pasted content."""
    console.print(
        f"\n[bold]Enter file path or paste {doc_type} content directly[/bold]"
    )
    console.print("[dim]Type DONE on a new line when finished pasting[/dim]")

    first_line = Prompt.ask(">")

    if _is_file_path(first_line):
        content = load_source(first_line)
        console.print(f"  [green]Loaded {len(content):,} characters from file[/green]")
        return content

    lines = [first_line]
    while True:
        line = Prompt.ask(">")
        if line.strip().upper() == "DONE":
            break
        lines.append(line)

    return load_source("\n".join(lines))


def _edit_field(extracted: dict, field_num: int) -> None:
    """Edit a single field in the extracted answers."""
    if field_num < 1 or field_num > len(EDITABLE_FIELDS):
        console.print("[red]Invalid field number.[/red]")
        return

    key, label = EDITABLE_FIELDS[field_num - 1]
    current = extracted.get(key, "")

    if isinstance(current, list):
        console.print(f"\nEditing [cyan]{label}[/cyan]")
        console.print(f"  Current: {', '.join(current) if current else '(empty)'}")
        new_items = _ask_list(
            f"Enter new values for {label}:",
            min_count=0,
            defaults=current,
        )
        extracted[key] = new_items
    else:
        new_value = _ask(
            f"New value for {label}",
            required=False,
            default=current,
        )
        extracted[key] = new_value


def _import_flow(api_key: str) -> Optional[dict]:
    """Run the import mode flow. Returns answers dict or None to fall through."""
    console.print(Panel(
        "[bold]Do you have existing research documents?[/bold]\n\n"
        "  [cyan]1.[/cyan] Yes -- competitor analysis report\n"
        "  [cyan]2.[/cyan] Yes -- SEO or marketing audit\n"
        "  [cyan]3.[/cyan] Yes -- both competitor + SEO reports\n"
        "  [cyan]4.[/cyan] No -- I'll answer the questionnaire",
        border_style="cyan",
        padding=(1, 2),
    ))

    while True:
        choice = Prompt.ask("Pick 1-4")
        if choice.strip() in ("1", "2", "3", "4"):
            break
        console.print("[red]Please pick 1-4.[/red]")

    if choice.strip() == "4":
        return None

    sources: list[dict] = []
    choice_num = int(choice.strip())

    if choice_num in (1, 3):
        content = _collect_document("competitor analysis")
        sources.append({"type": "competitor", "content": content})

    if choice_num in (2, 3):
        content = _collect_document("SEO / marketing audit")
        sources.append({"type": "seo", "content": content})

    with Status("[bold cyan]Extracting business intelligence with Claude...", console=console):
        try:
            extracted = extract_from_reports(sources, api_key)
        except Exception as e:
            console.print(f"\n[red]Extraction failed: {e}[/red]")
            console.print("[yellow]Falling back to manual questionnaire.[/yellow]\n")
            return None

    _display_extracted(extracted)

    while True:
        response = Prompt.ask("Does this look correct? ([green]yes[/green] / [red]no[/red] / [yellow]edit[/yellow])")
        response = response.strip().lower()

        if response in ("yes", "y"):
            return _finalize_import(extracted)

        if response in ("no", "n"):
            return _prefilled_questionnaire(extracted)

        if response in ("edit", "e"):
            extracted = _edit_loop(extracted)
            continue

        console.print("[red]Please answer yes, no, or edit.[/red]")


def _edit_loop(extracted: dict) -> dict:
    """Let user edit individual fields until satisfied."""
    while True:
        _display_extracted(extracted)
        field_input = Prompt.ask("Which field to edit? (number, or [green]done[/green] to finish)")

        if field_input.strip().lower() in ("done", "d"):
            break

        try:
            field_num = int(field_input.strip())
            _edit_field(extracted, field_num)
        except ValueError:
            console.print("[red]Enter a field number or 'done'.[/red]")

    _display_extracted(extracted)

    response = Prompt.ask("Does this look correct now? ([green]yes[/green] / [red]no[/red])")
    if response.strip().lower() in ("yes", "y"):
        return extracted

    return extracted


def _finalize_import(extracted: dict) -> dict:
    """Collect only CMS type and output path, then return complete answers."""
    console.print("\n[bold]Just two more questions:[/bold]\n")

    # Q18: CMS type
    cms_default = extracted.get("cms_type", "generic")
    console.print("Q18. Which CMS does the website use?")
    for key, (code, label) in CMS_OPTIONS.items():
        marker = " [green](extracted)[/green]" if code == cms_default else ""
        console.print(f"  [cyan]{key}.[/cyan] {label}{marker}")
    while True:
        cms_choice = Prompt.ask("Pick 1-3", default=_cms_to_key(cms_default))
        if cms_choice.strip() in CMS_OPTIONS:
            cms_type = CMS_OPTIONS[cms_choice.strip()][0]
            break
        console.print("[red]Please pick 1-3.[/red]")

    # Q19: Output path
    bname = extracted.get("business_name", "project")
    default_path = f"./projects/{_slugify(bname)}"
    output_path = Prompt.ask(
        "\nQ19. Where should the project be created?",
        default=default_path,
    )

    # Determine research source from queries
    research_source = _infer_research_source(extracted)

    return {
        "business_name": extracted.get("business_name", ""),
        "location": extracted.get("location", ""),
        "model": extracted.get("model", ""),
        "audience": extracted.get("audience", ""),
        "tone": extracted.get("tone", ""),
        "differentiators": extracted.get("differentiators", []),
        "proof_point": extracted.get("proof_point", ""),
        "keywords": extracted.get("keywords", []),
        "content_gaps": extracted.get("content_gaps", []),
        "priority_pages": extracted.get("priority_pages", []),
        "competitor_sitemaps": extracted.get("competitor_sitemaps", []),
        "research_source": research_source,
        "research_queries": extracted.get("research_queries", []),
        "cms_type": cms_type,
        "output_path": output_path,
    }


def _cms_to_key(cms_code: str) -> str:
    """Map cms type code back to menu key."""
    for key, (code, _) in CMS_OPTIONS.items():
        if code == cms_code:
            return key
    return "3"


def _infer_research_source(extracted: dict) -> str:
    """Infer research source — default to pubmed if queries exist."""
    queries = extracted.get("research_queries", [])
    if not queries:
        return "none"
    return "pubmed"


def _prefilled_questionnaire(extracted: dict) -> dict:
    """Run full questionnaire with extracted values as defaults."""
    console.print("\n[yellow]Running full questionnaire with extracted defaults.[/yellow]")
    console.print("[dim]Press Enter to accept the default value shown.[/dim]\n")

    _section_header("Business Profile", 1)

    business_name = _ask(
        "Q1. Business name",
        example="Resurgent Sports Rehab",
        default=extracted.get("business_name", ""),
    )
    location = _ask(
        "Q2. City and state / region",
        example="Northern Virginia -- Fairfax & Chantilly",
        default=extracted.get("location", ""),
    )
    model = _ask(
        "Q3. Business model (one sentence)",
        example="Out-of-network boutique sports PT clinic",
        default=extracted.get("model", ""),
    )
    audience = _ask(
        "Q4. Target audience -- who are your customers/patients?",
        example="Athletes and active adults in NoVA",
        default=extracted.get("audience", ""),
    )
    tone = _ask_menu(
        "Q5. Content tone -- how should posts sound?",
        TONE_OPTIONS,
        default=extracted.get("tone", ""),
    )

    _section_header("What Makes This Business Unique", 2)

    diff_defaults = extracted.get("differentiators", [])
    diff1 = _ask(
        "Q6. Differentiator 1",
        example="Proprietary MVI baseball movement framework",
        default=diff_defaults[0] if len(diff_defaults) > 0 else "",
    )
    diff2 = _ask(
        "Q7. Differentiator 2",
        default=diff_defaults[1] if len(diff_defaults) > 1 else "",
    )
    diff3 = _ask(
        "Q8. Differentiator 3 (optional, Enter to skip)",
        required=False,
        default=diff_defaults[2] if len(diff_defaults) > 2 else "",
    )
    diff4 = _ask(
        "Q9. Differentiator 4 (optional, Enter to skip)",
        required=False,
        default=diff_defaults[3] if len(diff_defaults) > 3 else "",
    )
    diff5 = _ask(
        "Q10. Differentiator 5 (optional, Enter to skip)",
        required=False,
        default=diff_defaults[4] if len(diff_defaults) > 4 else "",
    )
    differentiators = [d for d in [diff1, diff2, diff3, diff4, diff5] if d]

    proof_point = _ask(
        "Q11. Strongest proof point or outcome stat (Enter to skip)",
        example="52-85% ACL injury reduction outcomes",
        required=False,
        default=extracted.get("proof_point", ""),
    )

    _section_header("Keywords & Content", 3)

    keywords = _ask_list(
        "Q12. List 5-8 search terms your audience uses:",
        min_count=3,
        defaults=extracted.get("keywords", []),
    )
    content_gaps = _ask_list(
        "Q13. List 5-8 content topics your site is missing:",
        min_count=3,
        defaults=extracted.get("content_gaps", []),
    )
    priority_pages = _ask_list(
        "Q14. List 3-5 priority pages the site should have:",
        min_count=1,
        defaults=extracted.get("priority_pages", []),
    )

    _section_header("Sources & Publishing", 4)

    competitor_sitemaps: list[str] = extracted.get("competitor_sitemaps", [])
    if competitor_sitemaps:
        console.print(f"Q15. Extracted competitor sitemaps: {', '.join(competitor_sitemaps)}")
        if not Confirm.ask("Keep these?"):
            if Confirm.ask("Do you have competitor websites to track?"):
                competitor_sitemaps = _ask_list(
                    "Enter competitor URLs:",
                    min_count=1,
                    instructions="One URL per line, blank line when done",
                )
            else:
                competitor_sitemaps = []
    else:
        if Confirm.ask("Q15. Do you have competitor websites to track?"):
            competitor_sitemaps = _ask_list(
                "Enter competitor URLs:",
                min_count=1,
                instructions="One URL per line, blank line when done",
            )

    console.print("\nQ16. What research source fits this niche?")
    for key, (_, label) in RESEARCH_OPTIONS.items():
        console.print(f"  [cyan]{key}.[/cyan] {label}")
    while True:
        rs_choice = Prompt.ask("Pick 1-4")
        if rs_choice.strip() in RESEARCH_OPTIONS:
            research_source = RESEARCH_OPTIONS[rs_choice.strip()][0]
            research_label = RESEARCH_OPTIONS[rs_choice.strip()][1]
            break
        console.print("[red]Please pick 1-4.[/red]")

    research_queries: list[str] = []
    if research_source != "none":
        example_map = {
            "pubmed": "ACL reconstruction rehabilitation return to sport outcomes",
            "arxiv": "transformer architecture inference optimization benchmark",
            "semantic_scholar": "machine learning clinical decision support systematic review",
        }
        example = example_map.get(research_source, "")
        console.print(f"\nQ17. Suggest 5 research search queries for {research_label}.")
        if example:
            console.print(f"  [dim]Example: {example}[/dim]")
        research_queries = _ask_list(
            "Enter academic-style search phrases:",
            min_count=3,
            instructions="One per line, blank line when done",
            defaults=extracted.get("research_queries", []),
        )
    else:
        console.print("\n[dim]Q17. Skipped (no research source selected).[/dim]")

    console.print("\nQ18. Which CMS does the website use?")
    for key, (_, label) in CMS_OPTIONS.items():
        console.print(f"  [cyan]{key}.[/cyan] {label}")
    while True:
        cms_choice = Prompt.ask("Pick 1-3")
        if cms_choice.strip() in CMS_OPTIONS:
            cms_type = CMS_OPTIONS[cms_choice.strip()][0]
            break
        console.print("[red]Please pick 1-3.[/red]")

    default_path = f"./projects/{_slugify(business_name)}"
    output_path = Prompt.ask(
        f"\nQ19. Where should the project be created?",
        default=default_path,
    )

    return {
        "business_name": business_name,
        "location": location,
        "model": model,
        "audience": audience,
        "tone": tone,
        "differentiators": differentiators,
        "proof_point": proof_point,
        "keywords": keywords,
        "content_gaps": content_gaps,
        "priority_pages": priority_pages,
        "competitor_sitemaps": competitor_sitemaps,
        "research_source": research_source,
        "research_queries": research_queries,
        "cms_type": cms_type,
        "output_path": output_path,
    }


def run_interview(api_key: str = "") -> dict:
    """Run the full guided interview and return the answers dict.

    If api_key is provided, offers import mode before the questionnaire.
    """
    if api_key:
        result = _import_flow(api_key)
        if result is not None:
            _display_summary(result)
            if Confirm.ask("[bold green]Ready to build?[/bold green]"):
                return result
            console.print("[yellow]Restarting with full questionnaire...[/yellow]\n")

    while True:
        answers = _collect_answers()
        _display_summary(answers)

        if Confirm.ask("[bold green]Ready to build?[/bold green]"):
            return answers

        console.print("[yellow]Restarting interview...[/yellow]\n")


def _collect_answers() -> dict:
    # ── SECTION 1 — Business Profile ──
    _section_header("Business Profile", 1)

    business_name = _ask(
        "Q1. Business name",
        example="Resurgent Sports Rehab",
    )
    location = _ask(
        "Q2. City and state / region",
        example="Northern Virginia -- Fairfax & Chantilly",
    )
    model = _ask(
        "Q3. Business model (one sentence)",
        example="Out-of-network boutique sports PT clinic",
    )
    audience = _ask(
        "Q4. Target audience -- who are your customers/patients?",
        example="Athletes and active adults in NoVA",
    )
    tone = _ask_menu("Q5. Content tone -- how should posts sound?", TONE_OPTIONS)

    # ── SECTION 2 — What Makes This Business Unique ──
    _section_header("What Makes This Business Unique", 2)

    diff1 = _ask("Q6. Differentiator 1", example="Proprietary MVI baseball movement framework")
    diff2 = _ask("Q7. Differentiator 2")
    diff3 = _ask("Q8. Differentiator 3 (optional, Enter to skip)", required=False)
    diff4 = _ask("Q9. Differentiator 4 (optional, Enter to skip)", required=False)
    diff5 = _ask("Q10. Differentiator 5 (optional, Enter to skip)", required=False)

    differentiators = [d for d in [diff1, diff2, diff3, diff4, diff5] if d]

    proof_point = _ask(
        "Q11. Strongest proof point or outcome stat (Enter to skip)",
        example="52-85% ACL injury reduction outcomes",
        required=False,
    )

    # ── SECTION 3 — Keywords & Content ──
    _section_header("Keywords & Content", 3)

    keywords = _ask_list(
        "Q12. List 5-8 search terms your audience uses:",
        min_count=3,
    )
    content_gaps = _ask_list(
        "Q13. List 5-8 content topics your site is missing:",
        min_count=3,
    )
    priority_pages = _ask_list(
        "Q14. List 3-5 priority pages the site should have:",
        min_count=1,
    )

    # ── SECTION 4 — Sources & Publishing ──
    _section_header("Sources & Publishing", 4)

    competitor_sitemaps: list[str] = []
    if Confirm.ask("Q15. Do you have competitor websites to track?"):
        competitor_sitemaps = _ask_list(
            "Enter competitor URLs:",
            min_count=1,
            instructions="One URL per line, blank line when done",
        )

    console.print("\nQ16. What research source fits this niche?")
    for key, (_, label) in RESEARCH_OPTIONS.items():
        console.print(f"  [cyan]{key}.[/cyan] {label}")
    while True:
        rs_choice = Prompt.ask("Pick 1-4")
        if rs_choice.strip() in RESEARCH_OPTIONS:
            research_source = RESEARCH_OPTIONS[rs_choice.strip()][0]
            research_label = RESEARCH_OPTIONS[rs_choice.strip()][1]
            break
        console.print("[red]Please pick 1-4.[/red]")

    research_queries: list[str] = []
    if research_source != "none":
        example_map = {
            "pubmed": "ACL reconstruction rehabilitation return to sport outcomes",
            "arxiv": "transformer architecture inference optimization benchmark",
            "semantic_scholar": "machine learning clinical decision support systematic review",
        }
        example = example_map.get(research_source, "")
        console.print(f"\nQ17. Suggest 5 research search queries for {research_label}.")
        if example:
            console.print(f"  [dim]Example: {example}[/dim]")
        research_queries = _ask_list(
            "Enter academic-style search phrases:",
            min_count=3,
            instructions="One per line, blank line when done",
        )
    else:
        console.print("\n[dim]Q17. Skipped (no research source selected).[/dim]")

    console.print("\nQ18. Which CMS does the website use?")
    for key, (_, label) in CMS_OPTIONS.items():
        console.print(f"  [cyan]{key}.[/cyan] {label}")
    while True:
        cms_choice = Prompt.ask("Pick 1-3")
        if cms_choice.strip() in CMS_OPTIONS:
            cms_type = CMS_OPTIONS[cms_choice.strip()][0]
            break
        console.print("[red]Please pick 1-3.[/red]")

    default_path = f"./projects/{_slugify(business_name)}"
    output_path = Prompt.ask(
        f"\nQ19. Where should the project be created?",
        default=default_path,
    )

    return {
        "business_name": business_name,
        "location": location,
        "model": model,
        "audience": audience,
        "tone": tone,
        "differentiators": differentiators,
        "proof_point": proof_point,
        "keywords": keywords,
        "content_gaps": content_gaps,
        "priority_pages": priority_pages,
        "competitor_sitemaps": competitor_sitemaps,
        "research_source": research_source,
        "research_queries": research_queries,
        "cms_type": cms_type,
        "output_path": output_path,
    }
