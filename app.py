import time
import pandas as pd
import requests
import streamlit as st
from bs4 import BeautifulSoup

from graph import build_graph
from evals import run_evals


# ---------------------------------------------------------
# Page Config
# ---------------------------------------------------------
st.set_page_config(
    page_title="PRD Stress-Tester | Multi-Agent AI PM Tool",
    page_icon="🛡️",
    layout="wide",
)

st.title("🛡️ Enterprise PRD Stress-Tester")
st.caption(
    "A self-correcting 3-agent LangGraph pipeline (**Discovery → PRD Drafter → Red-Team Critic**) "
    "with structured Pydantic outputs, product-context grounding, and deterministic evals."
)


# ---------------------------------------------------------
# Helper: Fetch Public URL Text
# ---------------------------------------------------------
def fetch_url_text(url: str, max_chars: int = 15000) -> tuple[str, str]:
    """Fetches visible text from a public webpage. Returns (text, error_message)."""
    try:
        headers = {"User-Agent": "Mozilla/5.0 (compatible; PRDStressTester/1.0)"}
        resp = requests.get(url.strip(), headers=headers, timeout=10)
        resp.raise_for_status()

        soup = BeautifulSoup(resp.text, "html.parser")
        for tag in soup(["script", "style", "nav", "footer", "noscript", "svg"]):
            tag.decompose()

        text = " ".join(soup.get_text(separator=" ").split())
        if len(text) < 100:
            return (
                "",
                "Page returned very little readable text (it may require JavaScript or login). "
                "Try pasting the docs below.",
            )
        return text[:max_chars], ""
    except requests.exceptions.RequestException as e:
        return (
            "",
            f"Could not fetch URL ({e}). Try pasting the documentation or uploading a .md/.txt file instead.",
        )


# ---------------------------------------------------------
# Helper: Load CSV Defensively
# ---------------------------------------------------------
def load_csv_safely(uploaded_file) -> pd.DataFrame:
    """Loads CSV with encoding fallbacks and drops completely blank columns."""
    try:
        df = pd.read_csv(uploaded_file)
    except UnicodeDecodeError:
        uploaded_file.seek(0)
        df = pd.read_csv(uploaded_file, encoding="latin-1")

    # Drop completely empty columns
    df = df.dropna(axis=1, how="all")
    return df


# ---------------------------------------------------------
# 1. Input: User Feedback / Ticket Logs
# ---------------------------------------------------------
st.subheader("1. Upload User Feedback / Support Tickets")
uploaded_csv = st.file_uploader("Upload CSV file", type=["csv"], key="csv_uploader")

raw_input = ""
if uploaded_csv is not None:
    df = load_csv_safely(uploaded_csv)
    st.success(f"Loaded **{len(df)} rows** and **{len(df.columns)} columns**.")

    selected_cols = st.multiselect(
        "Select columns to pass to the Discovery Agent:",
        options=list(df.columns),
        default=list(df.columns),
    )

    if selected_cols:
        filtered_df = df[selected_cols]
        with st.expander("Preview selected data", expanded=False):
            st.dataframe(filtered_df.head(10), use_container_width=True)
        raw_input = filtered_df.to_csv(index=False)
    else:
        st.warning("Please select at least one column.")
else:
    raw_input = st.text_area(
        "Or paste raw feedback / ticket logs here:",
        height=180,
        placeholder="e.g. T-101, Checkout, High, Card payment failed twice...",
    )


# ---------------------------------------------------------
# 2. Optional: Existing Product Context / Documentation
# ---------------------------------------------------------
MAX_DOC_CHARS = 15000
product_context = ""

with st.expander("Optional: Add Product Documentation (File, Text, or Public URL)", expanded=False):
    st.caption(
        "Works best with public docs, help centers, or landing pages. "
        "For logged-in apps or mobile-only flows, upload a `.md`/`.txt` file or paste the journey."
    )
    doc_url = st.text_input(
        "Public website or documentation URL:",
        placeholder="https://docs.example.com/overview",
        key="product_doc_url",
    )
    doc_file = st.file_uploader(
        "Or upload Product Docs (.md or .txt)",
        type=["md", "txt"],
        key="product_doc_uploader",
    )
    doc_text_input = st.text_area(
        "Or paste existing features, architecture, or constraints:",
        height=140,
        key="product_doc_text",
    )

    if doc_url.strip():
        with st.spinner("Extracting text from URL..."):
            fetched_text, err = fetch_url_text(doc_url, MAX_DOC_CHARS)
        if err:
            st.warning(err)
        else:
            product_context = fetched_text
            st.success(f"Extracted {len(product_context):,} chars from URL.")
    elif doc_file is not None:
        raw_doc = doc_file.read().decode("utf-8", errors="ignore")
        if len(raw_doc) > MAX_DOC_CHARS:
            st.warning(
                f"Documentation trimmed from {len(raw_doc):,} to {MAX_DOC_CHARS:,} characters."
            )
            product_context = raw_doc[:MAX_DOC_CHARS]
        else:
            product_context = raw_doc
        st.success(f"Loaded **{doc_file.name}** ({len(product_context):,} chars).")
    elif doc_text_input.strip():
        product_context = doc_text_input.strip()[:MAX_DOC_CHARS]


# ---------------------------------------------------------
# 3. Output Tabs & Run Button
# ---------------------------------------------------------
run_clicked = st.button("🚀 Run Multi-Agent Workflow", type="primary", use_container_width=True)

if run_clicked:
    if not raw_input.strip():
        st.error("Please upload a CSV (with at least one column selected) or paste feedback first.")
        st.stop()

    st.divider()
    eval_container = st.container()
    download_box = st.empty()

    tab1, tab2, tab3, tab4 = st.tabs([
        "📄 Final PRD",
        "🔍 Discovery Synthesis",
        "✍️ PRD Draft",
        "🛡️ Red-Team Audit",
    ])
    t1_box = tab1.empty()
    t2_box = tab2.empty()
    t3_box = tab3.empty()
    t4_box = tab4.empty()

    app_graph = build_graph()

    discovery_text = ""
    prd_text = ""
    red_team_text = ""
    final_doc = ""
    red_team_score = None
    revision_count = 0

    start_time = time.time()

    with st.status("Running multi-agent pipeline...", expanded=True) as status:
        try:
            for event in app_graph.stream({
                "raw_feedback": raw_input,
                "product_context": product_context,
            }):
                if "discovery" in event:
                    st.write("✅ Discovery Agent finished")
                    discovery_text = event["discovery"]["discovery_output"]
                    t2_box.markdown(discovery_text)

                elif "drafter" in event:
                    rev = event["drafter"]["revision_count"]
                    st.write(f"✅ PRD Drafter finished (Pass #{rev})")
                    prd_text = event["drafter"]["prd_draft"]
                    revision_count = rev
                    t3_box.markdown(prd_text)

                elif "red_team" in event:
                    red_team_score = event["red_team"]["red_team_score"]
                    red_team_text = event["red_team"]["red_team_audit"]
                    st.write(f"🔍 Red-Team Audit finished — Score: **{red_team_score} / 10**")
                    t4_box.markdown(red_team_text)

                elif "compiler" in event:
                    st.write("📄 Final PRD compiled")
                    final_doc = event["compiler"]["final_document"]
                    t1_box.markdown(final_doc)
                    download_box.download_button(
                        label="⬇️ Download Full PRD (.md)",
                        data=final_doc,
                        file_name="enterprise_prd_with_redteam_audit.md",
                        mime="text/markdown",
                        type="primary",
                    )

            total_latency = round(time.time() - start_time, 1)
            status.update(
                label=f"Pipeline complete in {total_latency}s ({revision_count} revision pass(es))",
                state="complete",
                expanded=False,
            )

            # Run deterministic evals
            eval_results = run_evals(
                raw_input,
                discovery_text,
                prd_text,
                red_team_text,
                total_latency,
                red_team_score,
            )

            with eval_container:
                st.subheader("📊 Deterministic Evaluation Scorecard")
                cols = st.columns(len(eval_results))
                for col, (metric, value) in zip(cols, eval_results.items()):
                    col.metric(label=metric, value=str(value))

        except Exception as e:
            status.update(label="Pipeline encountered an error", state="error", expanded=True)
            st.error(f"Workflow failed: {e}")
            st.info(
                "Tip: If this is a 429 rate-limit or 503 overload from consecutive Gemini calls, "
                "wait 10 seconds and re-run."
            )
