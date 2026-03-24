"""Import mode: extract worksheet answers from existing research documents using Claude."""

import json
import os
import re
from pathlib import Path

import anthropic
from rich.console import Console

console = Console()

MAX_CONTENT_LENGTH = 80000

EXTRACTION_SCHEMA = """{
  "business_name": "",
  "location": "",
  "model": "",
  "audience": "",
  "tone": "warm_empowering|authoritative_technical|friendly_conversational|professional_trust",
  "differentiators": [],
  "proof_point": "",
  "keywords": [],
  "content_gaps": [],
  "priority_pages": [],
  "competitor_sitemaps": [],
  "competitor_names": [],
  "research_queries": [],
  "cms_type": "wordpress|webflow|generic",
  "confidence_notes": ""
}"""

SYSTEM_PROMPT = (
    "You are a business intelligence analyst. Extract structured information "
    "from the provided research documents to populate a content marketing "
    "configuration. Return valid JSON only — no preamble, no markdown fencing."
)

USER_PROMPT_TEMPLATE = """Analyze the following research documents and extract business intelligence into this exact JSON structure:

{schema}

Instructions:
- Extract competitor website URLs where mentioned and format as sitemap URLs by appending /sitemap.xml
- Derive 5 PubMed-style research queries from the niche and keywords found
- For content_gaps look for phrases like "missing", "no blog", "zero content", "gap", "opportunity", "doesn't publish", "invisible online"
- For differentiators look for unique services, credentials, frameworks, ratings, proprietary methods
- For keywords derive search terms a patient or customer would actually type, not internal business language
- confidence_notes: briefly note any fields where data was sparse or inferred rather than explicit
- If a field cannot be determined leave it as empty string or empty list — never fabricate
- For tone, pick the best match from: warm_empowering, authoritative_technical, friendly_conversational, professional_trust
- For cms_type, pick from: wordpress, webflow, generic. If unclear, use generic.

Documents:

{documents}"""


def _strip_html(html: str) -> str:
    """Remove HTML tags and decode entities to produce plain text."""
    text = re.sub(r"<script[^>]*>.*?</script>", "", html, flags=re.DOTALL | re.IGNORECASE)
    text = re.sub(r"<style[^>]*>.*?</style>", "", text, flags=re.DOTALL | re.IGNORECASE)
    text = re.sub(r"<[^>]+>", " ", text)
    text = re.sub(r"&nbsp;", " ", text)
    text = re.sub(r"&amp;", "&", text)
    text = re.sub(r"&lt;", "<", text)
    text = re.sub(r"&gt;", ">", text)
    text = re.sub(r"&quot;", '"', text)
    text = re.sub(r"&#\d+;", "", text)
    text = re.sub(r"\s+", " ", text).strip()
    return text


def load_source(input_str: str) -> str:
    """Load content from a file path or treat as pasted text.

    - If input_str is a valid file path that exists: read and return contents
    - If it ends in .html: parse with tag stripper to return plain text
    - Otherwise treat as pasted text and return as-is
    - Caps at 80000 characters with truncation notice
    """
    path = Path(input_str.strip())
    content = ""

    if path.is_file():
        raw = path.read_text(encoding="utf-8", errors="replace")
        if path.suffix.lower() == ".html":
            content = _strip_html(raw)
        else:
            content = raw
    else:
        content = input_str

    if len(content) > MAX_CONTENT_LENGTH:
        content = content[:MAX_CONTENT_LENGTH] + "\n\n[TRUNCATED — content exceeded 80,000 characters]"

    return content


def _parse_extraction(raw_text: str) -> dict:
    """Parse JSON from Claude's response, handling potential markdown fencing."""
    text = raw_text.strip()
    if text.startswith("```"):
        text = re.sub(r"^```\w*\n?", "", text)
        text = re.sub(r"\n?```$", "", text)
        text = text.strip()
    return json.loads(text)


def _map_tone(tone_key: str) -> str:
    """Map extracted tone keys to the display format used in interview.py."""
    mapping = {
        "warm_empowering": "Warm and empowering (healthcare, wellness)",
        "authoritative_technical": "Authoritative and technical (legal, finance)",
        "friendly_conversational": "Friendly and conversational (retail, lifestyle)",
        "professional_trust": "Professional and trust-based (B2B services)",
    }
    return mapping.get(tone_key, tone_key)


def extract_from_reports(sources: list[dict], api_key: str) -> dict:
    """Extract worksheet answers from research documents using Claude.

    Args:
        sources: list of {"type": "competitor|seo|marketing", "content": str}
        api_key: Anthropic API key

    Returns:
        Answers dict matching the interview.py schema.
    """
    documents_block = ""
    for i, source in enumerate(sources, 1):
        documents_block += f"\n--- Document {i} (type: {source['type']}) ---\n"
        documents_block += source["content"]
        documents_block += "\n"

    user_prompt = USER_PROMPT_TEMPLATE.format(
        schema=EXTRACTION_SCHEMA,
        documents=documents_block,
    )

    client = anthropic.Anthropic(api_key=api_key)

    response = client.messages.create(
        model="claude-sonnet-4-20250514",
        max_tokens=4096,
        system=SYSTEM_PROMPT,
        messages=[{"role": "user", "content": user_prompt}],
    )

    raw_text = response.content[0].text

    try:
        extracted = _parse_extraction(raw_text)
    except json.JSONDecodeError:
        retry_response = client.messages.create(
            model="claude-sonnet-4-20250514",
            max_tokens=4096,
            system=SYSTEM_PROMPT,
            messages=[
                {"role": "user", "content": user_prompt},
                {"role": "assistant", "content": raw_text},
                {
                    "role": "user",
                    "content": (
                        "Your response was not valid JSON. Please return ONLY "
                        "the JSON object with no other text, no markdown fencing, "
                        "no explanation. Just the raw JSON."
                    ),
                },
            ],
        )
        extracted = _parse_extraction(retry_response.content[0].text)

    extracted["tone"] = _map_tone(extracted.get("tone", ""))

    defaults = {
        "business_name": "",
        "location": "",
        "model": "",
        "audience": "",
        "tone": "",
        "differentiators": [],
        "proof_point": "",
        "keywords": [],
        "content_gaps": [],
        "priority_pages": [],
        "competitor_sitemaps": [],
        "competitor_names": [],
        "research_queries": [],
        "cms_type": "generic",
        "confidence_notes": "",
    }
    for key, default in defaults.items():
        if key not in extracted:
            extracted[key] = default

    return extracted
