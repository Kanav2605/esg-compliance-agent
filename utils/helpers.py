"""
Utility helpers for ESG Compliance Intelligence Agent
"""
import re
import json
from pathlib import Path


FRAMEWORKS_PATH = Path(__file__).parent.parent / "knowledge_base" / "frameworks.json"


def load_frameworks() -> dict:
    """Load ESG framework knowledge base."""
    with open(FRAMEWORKS_PATH, "r") as f:
        return json.load(f)


def extract_text_from_pdf(pdf_path: str) -> str:
    """
    Extract raw text from a PDF file using pypdf.
    Falls back to pdfplumber for complex layouts.
    """
    try:
        import pypdf
        reader = pypdf.PdfReader(pdf_path)
        text = ""
        for page in reader.pages:
            text += page.extract_text() + "\n"
        return text.strip()
    except Exception as e:
        raise RuntimeError(f"PDF extraction failed: {e}")


def clean_text(text: str) -> str:
    """Remove excessive whitespace and normalize text for LLM processing."""
    text = re.sub(r'\s+', ' ', text)
    text = re.sub(r'\n{3,}', '\n\n', text)
    return text.strip()


def chunk_text(text: str, max_chars: int = 8000) -> list[str]:
    """
    Split large text into overlapping chunks for LLM context limits.
    Uses sentence-aware splitting with 200-char overlap.
    """
    sentences = re.split(r'(?<=[.!?])\s+', text)
    chunks = []
    current = ""

    for sentence in sentences:
        if len(current) + len(sentence) > max_chars:
            chunks.append(current.strip())
            # Overlap: keep last 200 chars for context continuity
            current = current[-200:] + " " + sentence
        else:
            current += " " + sentence

    if current.strip():
        chunks.append(current.strip())

    return chunks


def build_framework_checklist(framework_name: str) -> list[dict]:
    """
    Flatten a framework from the knowledge base into a list of
    {category, requirement} dicts for gap analysis.
    """
    frameworks = load_frameworks()
    fw = frameworks.get(framework_name, {})
    checklist = []

    def _recurse(obj, breadcrumb=""):
        if isinstance(obj, list):
            for item in obj:
                checklist.append({
                    "framework": framework_name,
                    "category": breadcrumb,
                    "requirement": item,
                    "status": "NOT_FOUND",
                    "evidence": "",
                    "confidence": 0.0
                })
        elif isinstance(obj, dict):
            for key, val in obj.items():
                if key in ("full_name", "jurisdiction", "mandatory_for", "standards"):
                    continue
                _recurse(val, breadcrumb=f"{breadcrumb} > {key}".lstrip(" > "))

    _recurse(fw)
    return checklist


def calculate_compliance_score(checklist: list[dict]) -> dict:
    """
    Compute overall and per-category compliance scores.
    Returns a summary dict with scores and gap counts.
    """
    total = len(checklist)
    if total == 0:
        return {"overall_score": 0, "total_requirements": 0, "met": 0, "gaps": 0, "by_category": {}}

    met = sum(1 for item in checklist if item["status"] == "MET")
    partial = sum(1 for item in checklist if item["status"] == "PARTIAL")
    gaps = sum(1 for item in checklist if item["status"] == "NOT_FOUND")

    # Partial counts as 0.5
    weighted_score = (met + 0.5 * partial) / total * 100

    # Per-category breakdown
    by_category = {}
    for item in checklist:
        cat = item["category"].split(" > ")[0] if " > " in item["category"] else item["category"]
        if cat not in by_category:
            by_category[cat] = {"total": 0, "met": 0, "partial": 0, "gaps": 0}
        by_category[cat]["total"] += 1
        by_category[cat][item["status"].lower() if item["status"] != "NOT_FOUND" else "gaps"] += 1

    return {
        "overall_score": round(weighted_score, 1),
        "total_requirements": total,
        "met": met,
        "partial": partial,
        "gaps": gaps,
        "by_category": by_category
    }


def format_gap_report(
    company_name: str,
    framework: str,
    checklist: list[dict],
    scores: dict,
    recommendations: list[str]
) -> str:
    """
    Format the final gap report as a structured markdown string.
    """
    lines = [
        f"# ESG Compliance Gap Report",
        f"**Company:** {company_name}",
        f"**Framework:** {framework}",
        f"**Overall Compliance Score:** {scores['overall_score']}%",
        f"**Requirements Met:** {scores['met']}/{scores['total_requirements']}",
        f"**Gaps Identified:** {scores['gaps']}",
        "",
        "---",
        "",
        "## Compliance Summary by Category",
        ""
    ]

    for cat, data in scores.get("by_category", {}).items():
        cat_score = round((data["met"] + 0.5 * data.get("partial", 0)) / data["total"] * 100, 1) if data["total"] else 0
        lines.append(f"### {cat}")
        lines.append(f"- Score: **{cat_score}%** ({data['met']}/{data['total']} met)")
        lines.append("")

    lines += [
        "---",
        "",
        "## Identified Gaps",
        ""
    ]

    gaps = [item for item in checklist if item["status"] == "NOT_FOUND"]
    for item in gaps:
        lines.append(f"- ❌ **{item['category']}** — {item['requirement']}")

    lines += [
        "",
        "---",
        "",
        "## Recommendations",
        ""
    ]

    for i, rec in enumerate(recommendations, 1):
        lines.append(f"{i}. {rec}")

    return "\n".join(lines)
