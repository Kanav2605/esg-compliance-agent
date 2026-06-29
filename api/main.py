"""
ESG Compliance Intelligence Agent — FastAPI Backend
----------------------------------------------------
Exposes the multi-agent pipeline via REST endpoints.

Endpoints:
  POST /analyze/text    — analyze raw ESG text
  POST /analyze/pdf     — upload and analyze a PDF
  GET  /frameworks      — list supported frameworks
  GET  /health          — health check

Run with:
    uvicorn api.main:app --reload --port 8000
"""

import os
import sys
import json
import shutil
import tempfile
from pathlib import Path
from typing import Optional

from fastapi import FastAPI, HTTPException, UploadFile, File, Form
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from pydantic import BaseModel, Field

# Add parent directory to path
sys.path.insert(0, str(Path(__file__).parent.parent))

from agents.orchestrator import run_pipeline
from utils.helpers import load_frameworks

# ── App setup ─────────────────────────────────────────────────────────────────
app = FastAPI(
    title="ESG Compliance Intelligence Agent",
    description=(
        "A multi-agent AI system that analyzes company ESG reports and produces "
        "a structured compliance gap report against BRSR, CSRD, or SEC frameworks."
    ),
    version="1.0.0"
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


# ── Request / Response models ─────────────────────────────────────────────────
class TextAnalysisRequest(BaseModel):
    company_name: str = Field(..., example="Infosys Ltd")
    report_year: str = Field(..., example="2023")
    framework: str = Field(default="BRSR", example="BRSR")
    raw_text: str = Field(..., description="Full ESG report text content")
    max_requirements: Optional[int] = Field(default=999, description="Cap for demo mode")


class AnalysisResponse(BaseModel):
    status: str
    company_name: str
    framework: str
    overall_score: float
    risk_level: str
    met: int
    partial: int
    gaps: int
    total_requirements: int
    top_gaps: list
    recommendations: list
    markdown_report: str


# ── Endpoints ─────────────────────────────────────────────────────────────────
@app.get("/health")
def health_check():
    """Health check endpoint."""
    return {"status": "healthy", "service": "ESG Compliance Intelligence Agent"}


@app.get("/frameworks")
def list_frameworks():
    """Return available ESG frameworks and their metadata."""
    frameworks = load_frameworks()
    return {
        fw_key: {
            "full_name": fw_data.get("full_name"),
            "jurisdiction": fw_data.get("jurisdiction"),
            "mandatory_for": fw_data.get("mandatory_for"),
        }
        for fw_key, fw_data in frameworks.items()
    }


@app.post("/analyze/text", response_model=AnalysisResponse)
def analyze_text(request: TextAnalysisRequest):
    """
    Analyze a company's ESG report provided as raw text.

    Returns a compliance gap report with scores, gaps, and recommendations.
    """
    if not request.raw_text.strip():
        raise HTTPException(status_code=400, detail="raw_text cannot be empty")

    if request.framework not in ("BRSR", "CSRD", "SEC_Climate"):
        raise HTTPException(status_code=400, detail=f"Unsupported framework: {request.framework}")

    result = run_pipeline(
        source_type="text",
        company_name=request.company_name,
        report_year=request.report_year,
        framework=request.framework,
        raw_text=request.raw_text,
        max_requirements=request.max_requirements or 999
    )

    if result.get("status") == "error":
        raise HTTPException(status_code=500, detail=result.get("message", "Pipeline failed"))

    summary = result.get("json_summary", {})
    return AnalysisResponse(
        status="success",
        company_name=summary.get("company_name", ""),
        framework=summary.get("framework", ""),
        overall_score=summary.get("overall_score", 0),
        risk_level=summary.get("risk_level", "UNKNOWN"),
        met=summary.get("met", 0),
        partial=summary.get("partial", 0),
        gaps=summary.get("gaps", 0),
        total_requirements=summary.get("total_requirements", 0),
        top_gaps=summary.get("top_gaps", []),
        recommendations=summary.get("recommendations", []),
        markdown_report=result.get("markdown_report", "")
    )


@app.post("/analyze/pdf", response_model=AnalysisResponse)
async def analyze_pdf(
    company_name: str = Form(...),
    report_year: str = Form(...),
    framework: str = Form(default="BRSR"),
    max_requirements: int = Form(default=999),
    file: UploadFile = File(...)
):
    """
    Upload a PDF ESG report for compliance analysis.

    The PDF is saved temporarily, processed, then cleaned up.
    """
    if not file.filename.endswith(".pdf"):
        raise HTTPException(status_code=400, detail="Only PDF files are supported.")

    if framework not in ("BRSR", "CSRD", "SEC_Climate"):
        raise HTTPException(status_code=400, detail=f"Unsupported framework: {framework}")

    # Save PDF to temp file
    with tempfile.NamedTemporaryFile(delete=False, suffix=".pdf") as tmp:
        shutil.copyfileobj(file.file, tmp)
        tmp_path = tmp.name

    try:
        result = run_pipeline(
            source_type="pdf",
            company_name=company_name,
            report_year=report_year,
            framework=framework,
            file_path=tmp_path,
            max_requirements=max_requirements
        )
    finally:
        os.unlink(tmp_path)  # Always clean up

    if result.get("status") == "error":
        raise HTTPException(status_code=500, detail=result.get("message", "Pipeline failed"))

    summary = result.get("json_summary", {})
    return AnalysisResponse(
        status="success",
        company_name=summary.get("company_name", ""),
        framework=summary.get("framework", ""),
        overall_score=summary.get("overall_score", 0),
        risk_level=summary.get("risk_level", "UNKNOWN"),
        met=summary.get("met", 0),
        partial=summary.get("partial", 0),
        gaps=summary.get("gaps", 0),
        total_requirements=summary.get("total_requirements", 0),
        top_gaps=summary.get("top_gaps", []),
        recommendations=summary.get("recommendations", []),
        markdown_report=result.get("markdown_report", "")
    )
