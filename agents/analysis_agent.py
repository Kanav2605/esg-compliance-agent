"""
Analysis Agent
--------------
Uses Groq API (free tier) with llama-3.3-70b-versatile model.
Maps ESG framework requirements to evidence found in the report.
"""

import os
import json
import time
from utils.helpers import build_framework_checklist

AGENT_NAME = "analysis_agent"
AGENT_DESCRIPTION = (
    "Scans ESG report text chunks against a chosen compliance framework "
    "and returns a requirement-level checklist with evidence and status."
)

_MODEL_NAME = "llama-3.3-70b-versatile"


def _get_client():
    api_key = os.environ.get("GROQ_API_KEY", "").strip()
    if not api_key:
        raise EnvironmentError(
            "GROQ_API_KEY environment variable not set. "
            "Get a free key at console.groq.com"
        )
    from groq import Groq
    return Groq(api_key=api_key)


def _build_prompt(requirement: str, category: str, chunks_text: str) -> str:
    return f"""You are an ESG compliance analyst. Check if the following requirement is addressed in the report text.

REQUIREMENT: {requirement}
CATEGORY: {category}

REPORT TEXT:
\"\"\"
{chunks_text[:3500]}
\"\"\"

Reply with ONLY a raw JSON object. No markdown. No explanation. No extra text.
Example: {{"status": "MET", "confidence": 0.9, "evidence": "short quote from text"}}

Rules:
- status must be exactly: MET, PARTIAL, or NOT_FOUND
- MET = clearly disclosed with data
- PARTIAL = mentioned but incomplete  
- NOT_FOUND = no mention at all
- evidence = short excerpt max 150 chars, or empty string if NOT_FOUND
- confidence = 0.0 to 1.0
"""


def _call_groq(client, prompt: str, max_retries: int = 3) -> dict:
    last_error = None
    for attempt in range(max_retries):
        try:
            response = client.chat.completions.create(
                model=_MODEL_NAME,
                messages=[{"role": "user", "content": prompt}],
                temperature=0.1,
                max_tokens=200
            )
            result_text = response.choices[0].message.content.strip()

            if not result_text:
                raise ValueError("Empty response from Groq")

            # Strip markdown fences if present
            cleaned = result_text
            if cleaned.startswith("```"):
                parts = cleaned.split("```")
                cleaned = parts[1] if len(parts) > 1 else cleaned
                if cleaned.startswith("json"):
                    cleaned = cleaned[4:]
            cleaned = cleaned.strip()

            parsed = json.loads(cleaned)

            status = str(parsed.get("status", "NOT_FOUND")).strip().upper()
            if status not in ("MET", "PARTIAL", "NOT_FOUND"):
                status = "NOT_FOUND"
            parsed["status"] = status
            return parsed

        except json.JSONDecodeError as e:
            last_error = f"JSON parse error: {e} | Raw: {result_text[:200] if 'result_text' in dir() else 'N/A'}"
            time.sleep(1)
        except Exception as e:
            last_error = str(e)
            time.sleep(2)

    raise RuntimeError(f"Failed after {max_retries} attempts. Last: {last_error}")


def run(input_data: dict) -> dict:
    chunks       = input_data.get("chunks", [])
    company_name = input_data.get("company_name", "Unknown")
    report_year  = input_data.get("report_year", "Unknown")
    framework    = input_data.get("framework", "BRSR")
    max_req      = input_data.get("max_requirements", 999)

    if not chunks:
        return _error("No text chunks provided.")

    print(f"[AnalysisAgent] Analyzing {company_name} ({report_year}) against {framework}")

    checklist     = build_framework_checklist(framework)[:max_req]
    combined_text = "\n\n---\n\n".join(chunks)
    if len(combined_text) > 20000:
        combined_text = combined_text[:20000]

    print(f"[AnalysisAgent] Checking {len(checklist)} requirements")

    # Init client
    try:
        client = _get_client()
    except EnvironmentError as e:
        return _error(str(e))

    # Quick connectivity test
    try:
        test = client.chat.completions.create(
            model=_MODEL_NAME,
            messages=[{"role": "user", "content": "Reply with only: OK"}],
            max_tokens=5
        )
        print(f"[AnalysisAgent] Groq connectivity OK: '{test.choices[0].message.content.strip()}'")
    except Exception as e:
        return _error(f"Groq API test failed: {e}")

    met_count = partial_count = failed_count = 0

    for i, item in enumerate(checklist):
        print(f"[AnalysisAgent] [{i+1}/{len(checklist)}] {item['requirement'][:55]}...")

        prompt = _build_prompt(
            requirement=item["requirement"],
            category=item["category"],
            chunks_text=combined_text
        )

        try:
            parsed = _call_groq(client, prompt)
            item["status"]     = parsed.get("status", "NOT_FOUND")
            item["confidence"] = float(parsed.get("confidence", 0.0))
            item["evidence"]   = str(parsed.get("evidence", ""))

            if item["status"] == "MET":
                met_count += 1
            elif item["status"] == "PARTIAL":
                partial_count += 1

            print(f"[AnalysisAgent]   -> {item['status']} (conf={item['confidence']:.1f})")

        except Exception as e:
            print(f"[AnalysisAgent]   -> FAILED: {e}")
            item["status"]     = "NOT_FOUND"
            item["confidence"] = 0.0
            item["evidence"]   = ""
            failed_count += 1

        # Small delay to respect rate limits
        time.sleep(0.3)

    print(f"[AnalysisAgent] Done. MET={met_count} PARTIAL={partial_count} "
          f"NOT_FOUND={len(checklist)-met_count-partial_count} FAILED={failed_count}")

    if failed_count == len(checklist):
        return _error(
            f"All {failed_count} Groq calls failed. "
            "Check your API key at console.groq.com"
        )

    return {
        "status": "success",
        "framework": framework,
        "company_name": company_name,
        "report_year": report_year,
        "checklist": checklist,
        "requirements_analyzed": len(checklist),
        "debug": {"met": met_count, "partial": partial_count, "failed": failed_count}
    }


def _error(message: str) -> dict:
    print(f"[AnalysisAgent] ERROR: {message}")
    return {"status": "error", "message": message}