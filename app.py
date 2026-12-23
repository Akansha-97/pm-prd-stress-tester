import streamlit as st
import pandas as pd
import time
from evals import run_evals
from graph import build_graph

st.set_page_config(page_title="PM Discovery & PRD Stress-Tester", layout="wide")

st.title("PM Discovery & PRD Stress-Tester")
st.caption("Multi-agent LangGraph workflow: Clusters raw user feedback → Drafts PRD → Runs Red-Team Governance Audit.")

# Input Section
uploaded_file = st.file_uploader("Upload Feedback / Support Tickets (CSV)", type=["csv"])
raw_input = ""

if uploaded_file is not None:
    try:
        # Handle UTF-8 (standard) and fallback to latin-1 (common in Excel exports)
        df = pd.read_csv(uploaded_file)
    except UnicodeDecodeError:
        uploaded_file.seek(0)
        df = pd.read_csv(uploaded_file, encoding="latin-1")

    # Drop completely empty rows/columns
    df = df.dropna(how="all").dropna(axis=1, how="all")

    st.success(f"Loaded **{len(df)} rows** and **{len(df.columns)} columns**.")

    # Let users pick relevant columns (auto-selects up to the first 6 to avoid noisy wide CSVs)
    default_cols = list(df.columns[:6])
    selected_cols = st.multiselect(
        "Select columns to send to the AI agents (prevents slowdowns on wide CSVs):",
        options=list(df.columns),
        default=default_cols,
    )

    if selected_cols:
        filtered_df = df[selected_cols]

        # Safety cap: keep up to 100 rows so prompts stay fast and within token limits
        if len(filtered_df) > 100:
            st.warning(f"Large file detected ({len(filtered_df)} rows). Sending the first 100 rows for speed.")
            filtered_df = filtered_df.head(100)

        with st.expander("Preview selected data", expanded=False):
            st.dataframe(filtered_df.head(10), use_container_width=True)

        raw_input = filtered_df.to_csv(index=False)
    else:
        st.warning("Please select at least one column.")
else:
    raw_input = st.text_area("Or paste raw feedback / ticket logs here:", height=180)
# Optional: Existing Product Context / Documentation
MAX_DOC_CHARS = 15000
product_context = ""

with st.expander("Optional: Upload Existing Product Documentation", expanded=False):
    st.caption(
        "Helps the agents avoid proposing features you already offer and catch regression or tier conflicts."
    )
    doc_file = st.file_uploader(
        "Upload Product Docs (.md or .txt)",
        type=["md", "txt"],
        key="product_doc_uploader",
    )
    doc_text_input = st.text_area(
        "Or paste existing features, architecture, or constraints:",
        height=140,
        key="product_doc_text",
    )

    if doc_file is not None:
        raw_doc = doc_file.read().decode("utf-8", errors="ignore")
        if len(raw_doc) > MAX_DOC_CHARS:
            st.warning(
                f"Documentation trimmed from {len(raw_doc):,} to {MAX_DOC_CHARS:,} characters to stay within token limits."
            )
            product_context = raw_doc[:MAX_DOC_CHARS]
        else:
            product_context = raw_doc
        st.success(f"Loaded **{doc_file.name}** ({len(product_context):,} chars).")
    elif doc_text_input.strip():
        product_context = doc_text_input.strip()[:MAX_DOC_CHARS]
        
if st.button("Run Multi-Agent Workflow", type="primary"):
    if not raw_input.strip():
        st.warning("Please upload a CSV or paste feedback first.")
    else:
        app_graph = build_graph()

        # Placeholder for the Eval Scorecard at the top
        eval_box = st.empty()

        tab1, tab2, tab3, tab4 = st.tabs([
            "1. Final PRD Document",
            "2. Discovery Synthesis",
            "3. Core PRD Draft",
            "4. Red-Team Audit",
        ])
        with tab1:
            t1_box = st.empty()
            download_box = st.empty()
        with tab2:
            t2_box = st.empty()
        with tab3:
            t3_box = st.empty()
        with tab4:
            t4_box = st.empty()

        discovery_text = ""
        prd_text = ""
        red_team_text = ""
        final_doc = ""
        start_time = time.perf_counter()

        with st.status("Running Multi-Agent Workflow...", expanded=True) as status:
            red_team_score = None
            revision_count = 0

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

            total_latency = time.perf_counter() - start_time
            eval_results = run_evals(
                                        raw_input,
                                        discovery_text,
                                        prd_text,
                                        red_team_text,
                                        total_latency,
                                        red_team_score,
                                    )

            # Render compact Eval & Telemetry bar above the tabs
            with eval_box.container():
                st.markdown("#### Automated Eval & Telemetry")
                col1, col2, col3, col4 = st.columns(4)
                col1.metric("Grounding Accuracy", f"{eval_results['grounding_pct']}%")
                col2.metric("Tickets Cited / Parsed", f"{eval_results['cited_tickets']} / {eval_results['input_tickets']}")
                col3.metric("Red-Team Score", eval_results["readiness_score"])
                col4.metric("Total Latency", f"{eval_results['latency_sec']}s")

                if eval_results["hallucinated_ids"]:
                    st.warning(f"⚠️ Unverified Ticket IDs cited: {', '.join(eval_results['hallucinated_ids'])}")
                st.divider()

            status.update(label="Workflow & Evals Complete!", state="complete", expanded=False)
