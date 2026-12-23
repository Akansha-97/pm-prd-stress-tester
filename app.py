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
            st.warning
