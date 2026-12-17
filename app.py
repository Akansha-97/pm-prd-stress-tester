import streamlit as st
import pandas as pd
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
        with st.spinner("Running Discovery → PRD Drafter → Red-Team Critic..."):
            result = app_graph.invoke({"raw_feedback": raw_input})

        tab1, tab2, tab3 = st.tabs(["1. Discovery Synthesis", "2. Drafted PRD", "3. Red-Team Audit"])
        with tab1:
            st.markdown(result["discovery_output"])
        with tab2:
            st.markdown(result["prd_draft"])
        with tab3:
            st.markdown(result["red_team_audit"])
