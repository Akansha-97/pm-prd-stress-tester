import re


def run_evals(
    raw_feedback: str,
    discovery_text: str,
    prd_text: str,
    red_team_text: str,
    total_latency_sec: float,
    red_team_score: float = None,
) -> dict:
    """Deterministic post-run evaluation checks compatible with any CSV format."""

    # 1. Catch any alphanumeric ticket ID pattern (e.g., T-101, INC-402, JIRA-88, BUG-12)
    id_pattern = r"\b[A-Z]{1,10}-\d{1,8}\b"

    input_ids = set(re.findall(id_pattern, raw_feedback))
    cited_ids = set(re.findall(id_pattern, discovery_text + "\n" + prd_text))

    # 2. Grounding / Hallucination Check (handles CSVs with zero IDs cleanly)
    valid_citations = cited_ids.intersection(input_ids)
    hallucinated_ids = sorted(list(cited_ids - input_ids))

    if input_ids and cited_ids:
        grounding_display = f"{round((len(valid_citations) / len(cited_ids)) * 100, 1)}%"
    elif not input_ids:
        grounding_display = "N/A (No IDs)"
    else:
        grounding_display = "0.0%"

    # 3. Extract Red-Team Readiness Score (matches "4.2 / 10", "7/10", etc.)
    readiness_score = f"{red_team_score} / 10" if red_team_score is not None else "N/A"

    return {
        "input_tickets": len(input_ids),
        "cited_tickets": len(valid_citations),
        "grounding_pct": grounding_display,
        "hallucinated_ids": hallucinated_ids,
        "readiness_score": readiness_score,
        "latency_sec": round(total_latency_sec, 1),
    }
