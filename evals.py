import re


def run_evals(raw_feedback: str, discovery_text: str, prd_text: str, red_team_text: str, total_latency_sec: float) -> dict:
    """Deterministic post-run evaluation checks for grounding, coverage, and readiness."""

    # 1. Extract all ticket IDs (e.g., T-101, T-205) from the raw input
    input_ids = set(re.findall(r"\bT-\d+\b", raw_feedback))

    # 2. Extract ticket IDs cited across Discovery and PRD outputs
    cited_ids = set(re.findall(r"\bT-\d+\b", discovery_text + "\n" + prd_text))

    # 3. Grounding / Hallucination Check
    valid_citations = cited_ids.intersection(input_ids)
    hallucinated_ids = sorted(list(cited_ids - input_ids))

    if cited_ids:
        grounding_pct = round((len(valid_citations) / len(cited_ids)) * 100, 1)
    else:
        grounding_pct = 0.0

    # 4. Extract Red-Team Readiness Score (matches patterns like "7/10" or "7.5 / 10")
    score_match = re.search(r"(\d+(?:\.\d+)?)\s*/\s*10", red_team_text)
    readiness_score = f"{score_match.group(1)} / 10" if score_match else "N/A"

    return {
        "input_tickets": len(input_ids),
        "cited_tickets": len(valid_citations),
        "grounding_pct": grounding_pct,
        "hallucinated_ids": hallucinated_ids,
        "readiness_score": readiness_score,
        "latency_sec": round(total_latency_sec, 1),
    }
