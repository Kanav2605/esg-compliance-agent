"""
Ingestion Agent
---------------
Responsible for accepting a company's ESG report (PDF or raw text),
extracting and cleaning the content, and returning structured chunks
ready for downstream analysis agents.

ADK-compatible: exposes run() as the agent entrypoint.
"""

import os
import json
from pathlib import Path
from utils.helpers import extract_text_from_pdf, clean_text, chunk_text


# ── Agent metadata (used by ADK orchestrator) ────────────────────────────────
AGENT_NAME = "ingestion_agent"
AGENT_DESCRIPTION = (
    "Ingests ESG report files (PDF or plain text), extracts raw content, "
    "cleans it, and splits it into LLM-ready chunks with metadata."
)


def run(input_data: dict) -> dict:
    """
    Entrypoint for the Ingestion Agent.

    Args:
        input_data: {
            "source_type": "pdf" | "text",
            "file_path": str,          # if source_type == "pdf"
            "raw_text": str,           # if source_type == "text"
            "company_name": str,
            "report_year": int | str
        }

    Returns:
        {
            "status": "success" | "error",
            "company_name": str,
            "report_year": str,
            "total_chars": int,
            "chunks": list[str],        # text chunks for analysis
            "metadata": dict
        }
    """
    company_name = input_data.get("company_name", "Unknown Company")
    report_year = str(input_data.get("report_year", "Unknown Year"))
    source_type = input_data.get("source_type", "text")

    print(f"[IngestionAgent] Starting ingestion for: {company_name} ({report_year})")

    # ── Step 1: Extract raw text ──────────────────────────────────────────────
    try:
        if source_type == "pdf":
            file_path = input_data.get("file_path", "")
            if not file_path or not Path(file_path).exists():
                return _error(f"PDF file not found: {file_path}")
            print(f"[IngestionAgent] Extracting text from PDF: {file_path}")
            raw_text = extract_text_from_pdf(file_path)

        elif source_type == "text":
            raw_text = input_data.get("raw_text", "")
            if not raw_text.strip():
                return _error("No raw text provided.")

        else:
            return _error(f"Unknown source_type: {source_type}")

    except Exception as e:
        return _error(f"Extraction failed: {str(e)}")

    # ── Step 2: Clean and chunk ───────────────────────────────────────────────
    cleaned = clean_text(raw_text)
    chunks = chunk_text(cleaned, max_chars=6000)

    print(f"[IngestionAgent] Extracted {len(cleaned)} chars → {len(chunks)} chunks")

    return {
        "status": "success",
        "company_name": company_name,
        "report_year": report_year,
        "total_chars": len(cleaned),
        "chunks": chunks,
        "metadata": {
            "source_type": source_type,
            "num_chunks": len(chunks),
            "avg_chunk_chars": round(len(cleaned) / max(len(chunks), 1))
        }
    }


def _error(message: str) -> dict:
    print(f"[IngestionAgent] ERROR: {message}")
    return {"status": "error", "message": message}
