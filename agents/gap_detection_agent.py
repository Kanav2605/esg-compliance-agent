"""
Gap Detection Agent
--------------------
Uses Groq API (free tier) with llama-3.3-70b-versatile.
Scores compliance, prioritizes gaps, generates recommendations.
"""

import os
import json
from utils.helpers import calculate_compliance_score

AGENT_NAME = "gap_detection_agent"
AGENT_DESCRIPTION = (
    "Analyzes the requirement checklist to compute compliance scores, "
    "prioritize disclosure gaps by risk level, and generate targeted recommendations."
)

_MODEL_NAME = "llama-3.3-70b-versatile"

RISK_WEIGHTS = {
    "GHG": 10, "emissions": 10, "Scope 1": 10, "Scope 2": 10, "Scope 3": 8,
    "water": 7, "waste": 7, "fatalities": 10, "health": 8, "safety": 9,
    "corruption": 9, "bribery": 9, "child labor": 10, "forced labor": 10,
    "human rights": 9, "pay gap": 7, "gender": 6, "board": 6,
    "governance": 7, "policy": 5, "target": 6, "energy": 7,
    "biodiversity": 6, "supply chain": 7, "whistleblower": 8,
}


def _score_gap_risk(requirement: str) -> int:
    req_lower = requirement.lower()
    score = 1
    for keyword, weight in RISK_WEIGHTS.items():
        if keyword.lower() in req_lower:
            score = max(score, weight)
    return score


def _get_client():
    api_key = os.environ.get("GROQ_API_KEY", "").strip()
    if not api_key:
        raise EnvironmentError("GROQ_API_KEY not set. Get a free key at console.groq.com")
    from groq import Groq
    return Groq(api_key=api_key)


def _generate_recommendations(
    company_name: str,
    framework: str,
    top_gaps: list,
    scores: dict
) -> list:
    gaps_text = "\n".join([
        f"- [{item['category']}] {item['requirement']} (Risk Score: {item.get('risk_score', '?')})"
        for item in top_gaps[:10]
    ])

    prompt = f"""You are a senior ESG compliance consultant. Company "{company_name}" scored {scores['overall_score']}% on {framework}.

Top gaps:
{gaps_text}

Generate exactly 5 specific, actionable recommendations. Each should:
- Be concrete and implementation-focused
- Mention the specific {framework} section it addresses
- Be achievable within 6-12 months

Respond ONLY with a JSON array of 5 strings, no markdown, no numbering:
["recommendation 1", "recommendation 2", "recommendation 3", "recommendation 4", "recommendation 5"]
"""

    try:
        client = _get_client()
        response = client.chat.completions.create(
            model=_MODEL_NAME,
            messages=[{"role": "user", "content": prompt}],
            temperature=0.3,
            max_tokens=600
        )
        text = response.choices[0].message.content.strip()
        # Strip markdown fences
        if text.startswith("```"):
            parts = text.split("```")
            text = parts[1] if len(parts) > 1 else text
            if text.startswith("json"):
                text = text[4:]
        text = text.strip()
        recs = json.loads(text)
        if isinstance(recs, list):
            return [str(r) for r in recs]
    except Exception as e:
        print(f"[GapDetectionAgent] Recommendation generation failed: {e}")

    # Fallback static recommendations
    return [
        f"Conduct a full {framework} gap assessment with an external ESG advisor.",
        "Establish a centralized ESG data collection system for all metrics.",
        "Develop a GHG emissions inventory covering Scope 1, 2, and 3 emissions.",
        "Implement a human rights due diligence process across your value chain.",
        "Set measurable ESG targets with an annual reporting cadence."
    ]


def run(input_data: dict) -> dict:
    checklist    = input_data.get("checklist", [])
    framework    = input_data.get("framework", "BRSR")
    company_name = input_data.get("company_name", "Unknown")
    report_year  = input_data.get("report_year", "Unknown")

    if not checklist:
        return _error("No checklist provided.")

    print(f"[GapDetectionAgent] Processing {len(checklist)} requirements for {company_name}")

    scores = calculate_compliance_score(checklist)
    print(f"[GapDetectionAgent] Overall score: {scores['overall_score']}%")

    gaps = [item for item in checklist if item["status"] in ("NOT_FOUND", "PARTIAL")]
    for gap in gaps:
        gap["risk_score"] = _score_gap_risk(gap["requirement"])
    prioritized_gaps = sorted(gaps, key=lambda x: x["risk_score"], reverse=True)

    score = scores["overall_score"]
    risk_level = "HIGH" if score < 40 else ("MEDIUM" if score < 70 else "LOW")

    top_gaps = prioritized_gaps[:10]
    print(f"[GapDetectionAgent] Generating recommendations...")
    recommendations = _generate_recommendations(company_name, framework, top_gaps, scores)

    return {
        "status": "success",
        "framework": framework,
        "company_name": company_name,
        "report_year": report_year,
        "scores": scores,
        "prioritized_gaps": prioritized_gaps,
        "recommendations": recommendations,
        "risk_level": risk_level,
        "summary": {
            "total_requirements": scores["total_requirements"],
            "met": scores["met"],
            "partial": scores["partial"],
            "gaps": scores["gaps"],
            "overall_score": scores["overall_score"],
            "risk_level": risk_level
        }
    }


def _error(message: str) -> dict:
    print(f"[GapDetectionAgent] ERROR: {message}")
    return {"status": "error", "message": message}