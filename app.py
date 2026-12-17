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

        final_doc = ""

        with st.status("Running Multi-Agent Workflow...", expanded=True) as status:
            for event in app_graph.stream({"raw_feedback": raw_input}):
                if "discovery" in event:
                    st.write("✅ Discovery Agent finished")
                    t2_box.markdown(event["discovery"]["discovery_output"])
                elif "drafter" in event:
                    st.write("✅ PRD Drafter finished")
                    t3_box.markdown(event["drafter"]["prd_draft"])
                elif "red_team" in event:
                    st.write("✅ Red-Team Critic finished")
                    t4_box.markdown(event["red_team"]["red_team_audit"])
                    final_doc = event["red_team"]["final_document"]
                    t1_box.markdown(final_doc)
                    download_box.download_button(
                        label="⬇️ Download Full PRD (.md)",
                        data=final_doc,
                        file_name="enterprise_prd_with_redteam_audit.md",
                        mime="text/markdown",
                        type="primary",
                    )
            status.update(label="Workflow Complete! Ready to download.", state="complete", expanded=False)
