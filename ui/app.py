"""
ESG Compliance Intelligence Agent - Streamlit UI
-------------------------------------------------
Run with:
    cd esg-agent
    streamlit run ui/app.py
"""

import sys
import os
import tempfile
import shutil
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent.parent))

import streamlit as st

# ── Page config ───────────────────────────────────────────────────────────────
st.set_page_config(
    page_title="ESG Compliance Agent",
    page_icon="🌿",
    layout="wide",
    initial_sidebar_state="expanded"
)

# ── Custom CSS ────────────────────────────────────────────────────────────────
st.markdown("""
<style>
    .main-header { font-size: 2.2rem; font-weight: 700; color: #1a5c38; margin-bottom: 0.2rem; }
    .sub-header  { font-size: 1rem; color: #555; margin-bottom: 2rem; }
    .risk-high   { color: #dc3545; font-weight: bold; font-size: 1.2rem; }
    .risk-medium { color: #fd7e14; font-weight: bold; font-size: 1.2rem; }
    .risk-low    { color: #28a745; font-weight: bold; font-size: 1.2rem; }
    .gap-item {
        background: #fff5f5; border-left: 4px solid #dc3545;
        padding: 0.5rem 1rem; margin: 0.3rem 0; border-radius: 0 6px 6px 0;
    }
    .rec-item {
        background: #f0f9ff; border-left: 4px solid #0d6efd;
        padding: 0.5rem 1rem; margin: 0.3rem 0; border-radius: 0 6px 6px 0;
    }
</style>
""", unsafe_allow_html=True)


def render_score_gauge(score: float) -> str:
    if score >= 70:
        color, label = "#28a745", "Good"
    elif score >= 40:
        color, label = "#fd7e14", "Needs Improvement"
    else:
        color, label = "#dc3545", "Critical Gaps"
    return f"""
    <div style="text-align:center; padding:1rem;">
        <div style="font-size:3.5rem; font-weight:800; color:{color};">{score}%</div>
        <div style="font-size:1.1rem; color:{color}; margin-top:-0.5rem;">{label}</div>
    </div>"""


def run_analysis(source_type, company_name, report_year, framework, raw_text=None, file_path=None):
    """Call the pipeline and return result."""
    from agents.orchestrator import run_pipeline
    return run_pipeline(
        source_type=source_type,
        company_name=company_name,
        report_year=report_year,
        framework=framework,
        raw_text=raw_text,
        file_path=file_path,
        max_requirements=30
    )


def render_results(result, company_name, framework, report_year):
    """Render the results dashboard."""
    if result.get("status") == "error":
        st.error(f"Analysis failed: {result.get('message', 'Unknown error')}")
        return

    summary = result.get("json_summary", {})
    score   = summary.get("overall_score", 0)
    risk    = summary.get("risk_level", "UNKNOWN")

    st.markdown("---")
    st.markdown("## Compliance Analysis Results")

    col1, col2, col3, col4, col5 = st.columns(5)
    with col1:
        st.markdown(render_score_gauge(score), unsafe_allow_html=True)
    with col2:
        st.metric("Met", summary.get("met", 0))
    with col3:
        st.metric("Partial", summary.get("partial", 0))
    with col4:
        st.metric("Gaps", summary.get("gaps", 0))
    with col5:
        risk_class = f"risk-{risk.lower()}"
        st.markdown(f"**Risk Level**<br><span class='{risk_class}'>{risk}</span>",
                    unsafe_allow_html=True)

    st.markdown("---")
    col_gaps, col_recs = st.columns(2)

    with col_gaps:
        st.markdown("### Priority Gaps")
        for gap in summary.get("top_gaps", [])[:8]:
            cat = gap["category"].split(" > ")[-1]
            req = gap["requirement"][:80] + ("..." if len(gap["requirement"]) > 80 else "")
            st.markdown(f'<div style="background:#fff0f0;border-left:4px solid #dc3545;padding:0.5rem 1rem;margin:0.3rem 0;border-radius:0 6px 6px 0;color:#1a1a1a;"><b>{cat}</b><br>{req}</div>',
                        unsafe_allow_html=True)

    with col_recs:
        st.markdown("### Recommendations")
        for rec in summary.get("recommendations", []):
            st.markdown(f'<div style="background:#f0f7ff;border-left:4px solid #0d6efd;padding:0.5rem 1rem;margin:0.3rem 0;border-radius:0 6px 6px 0;color:#1a1a1a;">{rec}</div>', unsafe_allow_html=True)

    st.markdown("---")
    with st.expander("View Full Gap Report (Markdown)"):
        st.markdown(result.get("markdown_report", ""))

    st.download_button(
        label="Download Report (.md)",
        data=result.get("markdown_report", "").encode("utf-8"),
        file_name=f"{company_name.replace(' ', '_')}_{framework}_{report_year}_gap_report.md",
        mime="text/markdown"
    )


def main():
    st.markdown('<div class="main-header">🌿 ESG Compliance Intelligence Agent</div>',
                unsafe_allow_html=True)
    st.markdown('<div class="sub-header">AI-powered gap analysis against BRSR · CSRD · SEC Climate frameworks</div>',
                unsafe_allow_html=True)

    # ── Sidebar ───────────────────────────────────────────────────────────────
    with st.sidebar:
        st.header("Analysis Configuration")
        company_name = st.text_input("Company Name", placeholder="e.g. Infosys Ltd")
        report_year  = st.selectbox("Report Year", ["2024", "2023", "2022", "2021"])
        framework    = st.selectbox(
            "Compliance Framework",
            ["BRSR", "CSRD", "SEC_Climate"],
            format_func=lambda x: {
                "BRSR": "BRSR (India - SEBI)",
                "CSRD": "CSRD (EU - ESRS)",
                "SEC_Climate": "SEC Climate (USA)"
            }.get(x, x)
        )
        st.markdown("---")
        st.caption("4-stage pipeline: Ingest → Analyze → Detect Gaps → Report")
        st.markdown("---")
        groq_key = st.text_input("Groq API Key", type="password",
                                    help="Or set GROQ_API_KEY env variable")
        if groq_key:
            os.environ["GROQ_API_KEY"] = groq_key

    # ── Tabs ──────────────────────────────────────────────────────────────────
    tab1, tab2, tab3 = st.tabs(["Paste Report Text", "Load Sample File", "Upload PDF"])

    result = None

    # ── Tab 1: Paste text ─────────────────────────────────────────────────────
    with tab1:
        report_text = st.text_area(
            "Paste your ESG report text below",
            height=300,
            placeholder="Paste your annual report, sustainability report, or BRSR/CSRD filing..."
        )
        if st.button("Run Analysis", type="primary", use_container_width=True, key="btn_text"):
            if not company_name:
                st.warning("Please enter a company name in the sidebar.")
            elif not report_text.strip():
                st.warning("Please paste some report text first.")
            else:
                with st.spinner("Running 4-agent pipeline... (Ingest → Analyze → Gap Detect → Report)"):
                    try:
                        result = run_analysis("text", company_name, report_year, framework,
                                              raw_text=report_text)
                    except Exception as e:
                        st.error(f"Pipeline error: {e}")

    # ── Tab 2: Load sample file ───────────────────────────────────────────────
    with tab2:
        sample_dir   = Path(__file__).parent.parent / "sample_reports"
        sample_files = sorted(sample_dir.glob("*.txt")) if sample_dir.exists() else []

        if not sample_files:
            st.warning("No .txt files found in the `sample_reports/` folder.")
        else:
            file_options  = {f.name: f for f in sample_files}
            selected_name = st.selectbox(
                "Choose a sample report",
                options=list(file_options.keys()),
                format_func=lambda x: x.replace("_", " ").replace(".txt", "").title()
            )
            selected_file = file_options[selected_name]

            # Preview
            with st.expander("Preview file contents"):
                preview = selected_file.read_text(encoding="utf-8")
                st.text(preview[:2000] + ("\n\n[...truncated...]" if len(preview) > 2000 else ""))

            auto_company = selected_name.replace(".txt", "").replace("_", " ").title()
            st.info(f"Tip: set **Company Name** in the sidebar to `{auto_company.split()[0]}` before running.")

            if st.button("Run Analysis on Sample File", type="primary",
                         use_container_width=True, key="btn_sample"):
                if not company_name:
                    st.warning("Please enter a company name in the sidebar.")
                else:
                    file_text = selected_file.read_text(encoding="utf-8")
                    with st.spinner(f"Running analysis on {selected_name}..."):
                        try:
                            result = run_analysis("text", company_name, report_year, framework,
                                                  raw_text=file_text)
                        except Exception as e:
                            st.error(f"Pipeline error: {e}")

    # ── Tab 3: Upload PDF ─────────────────────────────────────────────────────
    with tab3:
        uploaded_file = st.file_uploader("Upload a PDF ESG Report", type=["pdf"])
        if st.button("Run Analysis on PDF", type="primary",
                     use_container_width=True, key="btn_pdf"):
            if not company_name:
                st.warning("Please enter a company name in the sidebar.")
            elif not uploaded_file:
                st.warning("Please upload a PDF file first.")
            else:
                with tempfile.NamedTemporaryFile(delete=False, suffix=".pdf") as tmp:
                    shutil.copyfileobj(uploaded_file, tmp)
                    tmp_path = tmp.name
                with st.spinner("Running 4-agent pipeline on PDF..."):
                    try:
                        result = run_analysis("pdf", company_name, report_year, framework,
                                              file_path=tmp_path)
                    except Exception as e:
                        st.error(f"Pipeline error: {e}")
                    finally:
                        os.unlink(tmp_path)

    # ── Results ───────────────────────────────────────────────────────────────
    if result:
        render_results(result, company_name, framework, report_year)


if __name__ == "__main__":
    main()