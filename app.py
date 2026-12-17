import streamlit as st
import pandas as pd
import time
from evals import run_evals
from graph import build_graph

st.set_page_config(page_title="PM Discovery & PRD Stress-Tester", layout="wide")

st.title("PM Discovery & PRD Stress-Tester")
st.caption("Multi-agent LangGraph workflow: Clusters raw user feedback → Drafts PRD → Runs Red-Team Governance Audit.")

# Input Section
uploaded_file = st.file_uploader("Upload User Feedback / Ticket CSV", type=["csv"])
default_text = ""
if uploaded_file:
    df = pd.read_csv(uploaded_file)
    st.dataframe(df.head(), use_container_width=True)
    default_text = df.to_csv(index=False)

raw_input = st.text_area("Or paste raw user feedback / support logs:", value=default_text, height=180)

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
            for event in app_graph.stream({"raw_feedback": raw_input}):
                if "discovery" in event:
                    st.write("✅ Discovery Agent finished")
                    discovery_text = event["discovery"]["discovery_output"]
                    t2_box.markdown(discovery_text)
                elif "drafter" in event:
                    st.write("✅ PRD Drafter finished")
                    prd_text = event["drafter"]["prd_draft"]
                    t3_box.markdown(prd_text)
                elif "red_team" in event:
                    st.write("✅ Red-Team Critic finished")
                    red_team_text = event["red_team"]["red_team_audit"]
                    final_doc = event["red_team"]["final_document"]
                    t4_box.markdown(red_team_text)
                    t1_box.markdown(final_doc)
                    download_box.download_button(
                        label="⬇️ Download Full PRD (.md)",
                        data=final_doc,
                        file_name="enterprise_prd_with_redteam_audit.md",
                        mime="text/markdown",
                        type="primary",
                    )

            total_latency = time.perf_counter() - start_time
            eval_results = run_evals(raw_input, discovery_text, prd_text, red_team_text, total_latency)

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
