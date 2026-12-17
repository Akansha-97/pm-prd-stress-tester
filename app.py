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
        
        # Create the tabs first so we can fill each one live
        tab1, tab2, tab3 = st.tabs(["1. Discovery Synthesis", "2. Drafted PRD", "3. Red-Team Audit"])
        with tab1:
            t1_box = st.empty()
        with tab2:
            t2_box = st.empty()
        with tab3:
            t3_box = st.empty()

        with st.status("Running Multi-Agent Workflow...", expanded=True) as status:
            for event in app_graph.stream({"raw_feedback": raw_input}):
                # Each event is a dict like {"discovery": {"discovery_output": "..."}}
                if "discovery" in event:
                    st.write("✅ Discovery Agent finished")
                    t1_box.markdown(event["discovery"]["discovery_output"])
                elif "drafter" in event:
                    st.write("✅ PRD Drafter finished")
                    t2_box.markdown(event["drafter"]["prd_draft"])
                elif "red_team" in event:
                    st.write("✅ Red-Team Critic finished")
                    t3_box.markdown(event["red_team"]["red_team_audit"])
            status.update(label="Workflow Complete!", state="complete", expanded=False)
