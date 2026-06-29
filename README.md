# 🌿 ESG Compliance Intelligence Agent

> **Kaggle AI Agents Hackathon — Agents for Business Track**
> An AI-powered multi-agent system that automates ESG compliance gap analysis against BRSR, CSRD, and SEC Climate frameworks.

---

## 🧩 Problem Statement

ESG compliance is one of the fastest-growing regulatory burdens for enterprises globally. A single BRSR filing has 80+ disclosure requirements. CSRD adds 1,000+ data points. Companies spend weeks manually reviewing sustainability reports against framework checklists — a process that is slow, expensive, and error-prone.

**Cost on the line:** Non-compliance with BRSR can result in SEBI penalties. CSRD violations carry fines up to 10 million EUR. SEC climate rule violations trigger enforcement actions.

---

## 💡 Solution

The **ESG Compliance Intelligence Agent** is a 4-stage multi-agent pipeline that:
1. **Ingests** any ESG report (PDF or text)
2. **Analyzes** it against a chosen framework (BRSR / CSRD / SEC)
3. **Detects gaps** with risk-prioritized scoring
4. **Generates** a structured compliance gap report with actionable recommendations

What takes a human analyst days takes this agent minutes.

---

## 🏗️ Architecture

```
┌─────────────────────────────────────────────────────────────────┐
│                   ESG Compliance Intelligence Agent              │
│                                                                  │
│  ┌──────────────┐   ┌──────────────┐   ┌──────────────┐        │
│  │  Ingestion   │──▶│  Analysis    │──▶│    Gap       │        │
│  │   Agent      │   │   Agent      │   │  Detection   │        │
│  │              │   │              │   │   Agent      │        │
│  │ PDF / Text   │   │ Gemini LLM   │   │ Risk Scoring │        │
│  │ → Chunks     │   │ → Checklist  │   │ + Recs       │        │
│  └──────────────┘   └──────────────┘   └──────┬───────┘        │
│                                                │                 │
│                        ┌───────────────────────▼──────────┐     │
│                        │       Report Agent               │     │
│                        │  Markdown Report + JSON Summary  │     │
│                        └──────────────────────────────────┘     │
│                                                                  │
│  ┌──────────────────────────────────────────────┐               │
│  │  MCP Server (document tools)                 │               │
│  │  list_reports | read_report | get_framework  │               │
│  └──────────────────────────────────────────────┘               │
│                                                                  │
│  ┌────────────────┐   ┌─────────────────────┐                  │
│  │  FastAPI REST  │   │   Streamlit UI      │                  │
│  │  /analyze/text │   │   Interactive Demo  │                  │
│  │  /analyze/pdf  │   │                     │                  │
│  └────────────────┘   └─────────────────────┘                  │
└─────────────────────────────────────────────────────────────────┘
```

### Key Concepts Demonstrated (Course Requirements ✅)

| Concept | Implementation |
|---|---|
| ✅ Multi-agent system | 4 specialized agents in `agents/` folder, orchestrated by `orchestrator.py` |
| ✅ MCP Server | `mcp_server/esg_mcp_server.py` exposes document tools |
| ✅ Deployability | FastAPI backend + Streamlit UI, Docker-ready |
| ✅ Agent skills | Each agent has a defined `AGENT_NAME`, `AGENT_DESCRIPTION`, and `run()` interface |

---

## 📁 Project Structure

```
esg-agent/
├── agents/
│   ├── ingestion_agent.py      # Stage 1: PDF/text extraction & chunking
│   ├── analysis_agent.py       # Stage 2: LLM-based requirement mapping
│   ├── gap_detection_agent.py  # Stage 3: Scoring, risk prioritization, recommendations
│   ├── report_agent.py         # Stage 4: Markdown + JSON report generation
│   └── orchestrator.py         # Pipeline coordinator + CLI entrypoint
├── mcp_server/
│   └── esg_mcp_server.py       # MCP server exposing document tools
├── api/
│   └── main.py                 # FastAPI REST API
├── ui/
│   └── app.py                  # Streamlit interactive UI
├── knowledge_base/
│   └── frameworks.json         # BRSR, CSRD, SEC framework requirement definitions
├── utils/
│   └── helpers.py              # Shared utilities (chunking, scoring, formatting)
├── sample_reports/             # Sample ESG report files for testing
├── outputs/                    # Generated reports (created at runtime)
├── requirements.txt
└── README.md
```

---

## 🚀 Setup Instructions

### 1. Clone the repo

```bash
git clone https://github.com/YOUR_USERNAME/esg-compliance-agent
cd esg-compliance-agent
```

### 2. Install dependencies

```bash
pip install -r requirements.txt
```

### 3. Set your Gemini API key

```bash
export GEMINI_API_KEY="your-key-here"
```

Get a free key at: https://aistudio.google.com/app/apikey

### 4. Run the Streamlit UI

```bash
streamlit run ui/app.py
```

### 5. Or run the FastAPI backend

```bash
uvicorn api.main:app --reload --port 8000
# Docs at http://localhost:8000/docs
```

### 6. Or run via CLI

```bash
cd esg-agent
python agents/orchestrator.py \
  --company "Infosys Ltd" \
  --year 2023 \
  --framework BRSR \
  --text "Your ESG report text here..." \
  --max-req 20
```

### 7. Run the MCP Server (for ADK integration)

```bash
python mcp_server/esg_mcp_server.py
```

---

## 🔌 API Reference

### POST /analyze/text
```json
{
  "company_name": "Acme Industries",
  "report_year": "2023",
  "framework": "BRSR",
  "raw_text": "...ESG report content...",
  "max_requirements": 30
}
```

### POST /analyze/pdf
Form data with fields: `company_name`, `report_year`, `framework`, and file upload.

### GET /frameworks
Returns metadata for BRSR, CSRD, and SEC_Climate frameworks.

---

## 📊 Output Format

The agent produces:
- **Markdown gap report** with compliance score, category breakdown, prioritized gap table, and recommendations
- **JSON summary** for API consumers and dashboards

Example output snippet:
```
Overall Compliance Score: 62.5%
Risk Level: MEDIUM
Requirements Met: 25/40
Gaps Identified: 15

Priority Gaps:
❌ [BRSR P6] Scope 3 GHG emissions — Risk: HIGH
❌ [BRSR P6] Biodiversity impact assessment — Risk: HIGH
❌ [BRSR P3] Health & safety management certification — Risk: HIGH
```

---

## 🧠 Tech Stack

| Layer | Technology |
|---|---|
| LLM | Google Gemini 1.5 Flash |
| Agent Framework | Custom ADK-compatible agents |
| MCP | Python `mcp` SDK |
| API | FastAPI + Uvicorn |
| UI | Streamlit |
| PDF parsing | pypdf |
| Language | Python 3.11+ |

---

## 📜 Frameworks Supported

| Framework | Jurisdiction | Requirements Covered |
|---|---|---|
| BRSR | India (SEBI) | 80+ across 9 principles |
| CSRD | European Union | 100+ across ESRS E1-E5, S1-S2, G1 |
| SEC Climate | United States | 30+ across 4 disclosure areas |

---

## 👤 Author

**Kanav** — ML & Data Science student, SustainAI Intern
- GitHub: github.com/Kanav2605
- Kaggle: kaggle.com/kanavkaul
