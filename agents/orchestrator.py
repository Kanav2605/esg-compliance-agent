"""
ESG Agent Orchestrator
-----------------------
Coordinates the four agents in sequence:
  1. IngestionAgent  → extract and chunk report text
  2. AnalysisAgent   → map requirements to evidence
  3. GapDetectionAgent → score, prioritize, recommend
  4. ReportAgent     → generate final markdown + JSON report

This is the single entrypoint for the FastAPI backend and CLI.
"""

import sys
import os
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from agents import ingestion_agent, analysis_agent, gap_detection_agent, report_agent


def run_pipeline(
    source_type: str,
    company_name: str,
    report_year: str,
    framework: str,
    file_path: str = None,
    raw_text: str = None,
    max_requirements: int = 999
) -> dict:
    """
    Run the full ESG compliance analysis pipeline.

    Args:
        source_type:      "pdf" or "text"
        company_name:     Company being analyzed
        report_year:      Reporting year (e.g., "2023")
        framework:        "BRSR", "CSRD", or "SEC_Climate"
        file_path:        Path to PDF file (if source_type == "pdf")
        raw_text:         Raw ESG report text (if source_type == "text")
        max_requirements: Cap requirements analyzed (useful for demos)

    Returns:
        Final report dict from ReportAgent, or error dict.
    """

    print("\n" + "="*60)
    print("  ESG Compliance Intelligence Agent — Starting Pipeline")
    print("="*60)
    print(f"  Company  : {company_name}")
    print(f"  Year     : {report_year}")
    print(f"  Framework: {framework}")
    print(f"  Source   : {source_type}")
    print("="*60 + "\n")

    # ── Stage 1: Ingestion ────────────────────────────────────────────────────
    print("[Orchestrator] Stage 1/4 — Ingestion")
    ingestion_result = ingestion_agent.run({
        "source_type": source_type,
        "file_path": file_path,
        "raw_text": raw_text,
        "company_name": company_name,
        "report_year": report_year
    })

    if ingestion_result.get("status") == "error":
        return {"status": "error", "stage": "ingestion", "message": ingestion_result.get("message")}

    num_chunks = ingestion_result.get("metadata", {}).get("num_chunks", len(ingestion_result.get("chunks", [])))
    print(f"[Orchestrator] Ingestion complete: {num_chunks} chunks\n")

    # ── Stage 2: Analysis ─────────────────────────────────────────────────────
    print("[Orchestrator] Stage 2/4 — Analysis")
    analysis_result = analysis_agent.run({
        "chunks": ingestion_result["chunks"],
        "company_name": company_name,
        "report_year": report_year,
        "framework": framework,
        "max_requirements": max_requirements
    })

    if analysis_result.get("status") == "error":
        return {"status": "error", "stage": "analysis", "message": analysis_result.get("message")}

    print(f"[Orchestrator] Analysis complete: {analysis_result['requirements_analyzed']} requirements checked\n")

    # ── Stage 3: Gap Detection ────────────────────────────────────────────────
    print("[Orchestrator] Stage 3/4 — Gap Detection")
    gap_result = gap_detection_agent.run({
        "checklist": analysis_result["checklist"],
        "framework": framework,
        "company_name": company_name,
        "report_year": report_year
    })

    if gap_result.get("status") == "error":
        return {"status": "error", "stage": "gap_detection", "message": gap_result.get("message")}

    print(f"[Orchestrator] Gap detection complete: {gap_result['risk_level']} risk, "
          f"score={gap_result['scores']['overall_score']}%\n")

    # ── Stage 4: Report Generation ────────────────────────────────────────────
    print("[Orchestrator] Stage 4/4 — Report Generation")
    report_result = report_agent.run({
        "scores": gap_result["scores"],
        "prioritized_gaps": gap_result["prioritized_gaps"],
        "recommendations": gap_result["recommendations"],
        "risk_level": gap_result["risk_level"],
        "framework": framework,
        "company_name": company_name,
        "report_year": report_year,
        "checklist": analysis_result["checklist"]
    })

    if report_result.get("status") == "error":
        return {"status": "error", "stage": "report", "message": report_result.get("message")}

    print(f"[Orchestrator] Report saved to: {report_result['output_path']}")
    print("\n" + "="*60)
    print(f"  Pipeline Complete!")
    print(f"  Overall Score : {gap_result['scores']['overall_score']}%")
    print(f"  Risk Level    : {gap_result['risk_level']}")
    print(f"  Gaps Found    : {gap_result['scores']['gaps']}")
    print("="*60 + "\n")

    return report_result


# ── CLI entrypoint ────────────────────────────────────────────────────────────
if __name__ == "__main__":
    import argparse

    parser = argparse.ArgumentParser(description="ESG Compliance Intelligence Agent")
    parser.add_argument("--company", required=True, help="Company name")
    parser.add_argument("--year", required=True, help="Report year (e.g. 2023)")
    parser.add_argument("--framework", default="BRSR", choices=["BRSR", "CSRD", "SEC_Climate"])
    parser.add_argument("--pdf", help="Path to PDF report")
    parser.add_argument("--text", help="Raw text report (inline)")
    parser.add_argument("--max-req", type=int, default=999, help="Max requirements to check (demo mode)")

    args = parser.parse_args()

    if not args.pdf and not args.text:
        print("Error: provide --pdf or --text")
        sys.exit(1)

    result = run_pipeline(
        source_type="pdf" if args.pdf else "text",
        company_name=args.company,
        report_year=args.year,
        framework=args.framework,
        file_path=args.pdf,
        raw_text=args.text,
        max_requirements=args.max_req
    )

    if result.get("status") == "error":
        print(f"Pipeline failed at stage '{result.get('stage')}': {result.get('message')}")
        sys.exit(1)

    print(result["markdown_report"])
