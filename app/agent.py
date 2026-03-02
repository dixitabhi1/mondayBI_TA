from datetime import date, timedelta
from typing import Dict, List, Optional
import re

from app.tools.monday_api import fetch_board_items
from app.tools.data_cleaner import clean_deals_data, clean_work_orders_data
from app.tools.analytics import (
    total_pipeline_value,
    revenue_by_sector,
    deal_count_by_stage,
    average_deal_size,
    sector_concentration_risk,
    work_order_status_distribution,
    total_realized_revenue,
    delay_analysis
)
from app.config import DEALS_BOARD_ID, WORK_ORDERS_BOARD_ID
from app.trace import TraceCollector

DOMAIN_TERMS = {
    "pipeline", "deal", "deals", "sector", "revenue", "work", "order", "orders",
    "execution", "delay", "forecast", "stage", "status", "risk", "monday", "board",
    "conversion", "close", "won", "dead", "billing", "collection",
}


def _tokenize(text: str) -> set[str]:
    return set(re.findall(r"[a-z0-9]+", (text or "").lower()))


def _build_rag_corpus(metrics: Dict) -> List[Dict[str, str]]:
    pipeline = metrics["pipeline"]
    sector_risk = metrics.get("sector_risk") or {}
    return [
        {
            "title": "Pipeline Overview",
            "content": (
                f"Total pipeline value {pipeline.get('total_pipeline_value', 0)}. "
                f"Excluded missing revenue rows {pipeline.get('excluded_missing_revenue', 0)}."
            ),
        },
        {
            "title": "Sector Concentration",
            "content": (
                f"Revenue by sector {metrics.get('revenue_by_sector', {})}. "
                f"Top sector {sector_risk.get('top_sector')} at "
                f"{sector_risk.get('percentage_contribution')} percent."
            ),
        },
        {
            "title": "Deal Stage Distribution",
            "content": f"Deal count by stage {metrics.get('deal_count_by_stage', {})}.",
        },
        {
            "title": "Execution Summary",
            "content": (
                f"Work order status {metrics.get('work_order_status', {})}. "
                f"Realized revenue {metrics.get('realized_revenue', 0)}. "
                f"Delay percentage {metrics.get('delay_analysis', {}).get('delayed_percentage', 0)}."
            ),
        },
    ]


def _retrieve_context(query: str, corpus: List[Dict[str, str]], top_k: int = 2) -> List[Dict[str, str]]:
    query_tokens = _tokenize(query)
    ranked = []
    for doc in corpus:
        doc_tokens = _tokenize(f"{doc['title']} {doc['content']}")
        score = len(query_tokens & doc_tokens)
        if score > 0:
            ranked.append((score, doc))
    ranked.sort(key=lambda x: x[0], reverse=True)
    return [doc for _, doc in ranked[:top_k]]


def _is_domain_query(query: str) -> bool:
    q_tokens = _tokenize(query)
    return len(q_tokens & DOMAIN_TERMS) > 0


def classify_intent(query: str) -> str:
    q = (query or "").lower()
    if any(word in q for word in ["pipeline", "deal stage", "close", "funnel"]):
        return "pipeline"
    if any(word in q for word in ["sector", "concentration", "industry", "mix"]):
        return "sector"
    if any(word in q for word in ["work order", "execution", "delay", "delivery", "ops"]):
        return "execution"
    if any(word in q for word in ["hello", "hi", "name is", "who are you"]):
        return "assistant"
    return "general"


def _general_summary(metrics):
    pipeline = metrics["pipeline"]
    sector_risk = metrics["sector_risk"]
    avg = metrics["average_deal_size"]
    stage_dist = metrics["deal_count_by_stage"]
    work_status = metrics["work_order_status"]
    realized_revenue = metrics["realized_revenue"]
    delay_info = metrics["delay_analysis"]

    summary = []
    summary.append(
        f"Total pipeline value stands at {pipeline['total_pipeline_value']}."
    )
    if pipeline["excluded_missing_revenue"] > 0:
        summary.append(
            f"{pipeline['excluded_missing_revenue']} deals were excluded due to missing revenue data."
        )
    if sector_risk:
        summary.append(
            f"The top contributing sector is {sector_risk['top_sector']} "
            f"accounting for {sector_risk['percentage_contribution']}% of total revenue."
        )
        if sector_risk["percentage_contribution"] > 60:
            summary.append("There is significant concentration risk in this sector.")
    summary.append(f"Average deal size is {round(avg, 2)}.")
    summary.append(f"Deal distribution by stage: {stage_dist}.")
    summary.append(f"Work order status distribution: {work_status}.")
    summary.append(f"Total realized revenue from executed work orders is {realized_revenue}.")
    if delay_info.get("delayed_percentage", 0) > 20:
        summary.append(
            f"{delay_info['delayed_percentage']}% of work orders are delayed, indicating execution risk."
        )
    else:
        summary.append(
            f"Delay rate is {delay_info.get('delayed_percentage', 0)}%, indicating stable execution."
        )

    summary.append(
        "Recommendation: Monitor deal-to-execution conversion closely and diversify sector exposure."
    )
    return " ".join(summary)


def _pipeline_response(metrics):
    pipeline = metrics["pipeline"]
    stage_dist = metrics["deal_count_by_stage"]
    avg = metrics["average_deal_size"]
    return (
        f"Pipeline value: {pipeline['total_pipeline_value']}. "
        f"Average deal size: {round(avg, 2)}. "
        f"Stage distribution: {stage_dist}. "
        f"Missing revenue rows excluded: {pipeline['excluded_missing_revenue']}."
    )


def _sector_response(metrics):
    sector_totals = metrics["revenue_by_sector"]
    sector_risk = metrics["sector_risk"]
    if not sector_totals:
        return "Sector-wise revenue data is unavailable in the current board snapshot."
    top_three = sorted(sector_totals.items(), key=lambda x: x[1], reverse=True)[:3]
    top_text = ", ".join([f"{name}: {value}" for name, value in top_three])
    if sector_risk:
        return (
            f"Top sectors by revenue: {top_text}. "
            f"Highest concentration is {sector_risk['top_sector']} at "
            f"{sector_risk['percentage_contribution']}% of total sector revenue."
        )
    return f"Top sectors by revenue: {top_text}."


def _execution_response(metrics):
    work_status = metrics["work_order_status"]
    delay_info = metrics["delay_analysis"]
    realized_revenue = metrics["realized_revenue"]
    delayed = delay_info.get("delayed_percentage", 0)
    risk_line = (
        "Execution risk is elevated due to delays."
        if delayed > 20
        else "Execution is broadly stable by delay trend."
    )
    return (
        f"Work order status distribution: {work_status}. "
        f"Realized revenue from work orders: {realized_revenue}. "
        f"Delayed work orders: {delayed}%. {risk_line}"
    )


def generate_executive_summary(query, metrics, retrieved_context: List[Dict[str, str]]):
    """
    Deterministic query-aware insight generator using both boards with lightweight retrieval.
    """
    if not _is_domain_query(query):
        return (
            "I can only answer monday.com business intelligence questions about Deals and Work Orders. "
            "Try asking about pipeline, sector concentration, execution risk, or forecast."
        )

    intent = classify_intent(query)
    if intent == "pipeline":
        return _pipeline_response(metrics)
    if intent == "sector":
        return _sector_response(metrics)
    if intent == "execution":
        return _execution_response(metrics)
    if intent == "assistant":
        return (
            "I can help with monday.com BI queries across Deals and Work Orders. "
            "Try asking about pipeline, sector concentration, or execution risk."
        )
    summary = _general_summary(metrics)
    if retrieved_context:
        titles = ", ".join(doc["title"] for doc in retrieved_context)
        return f"{summary} Retrieved context used: {titles}."
    return summary


def _generate_caveats(metrics) -> List[str]:
    caveats: List[str] = []
    excluded = metrics["pipeline"].get("excluded_missing_revenue", 0)
    if excluded > 0:
        caveats.append(
            f"{excluded} deals were excluded from pipeline totals due to missing revenue values."
        )
    if metrics.get("average_deal_size", 0) == 0:
        caveats.append("Average deal size is zero; numeric revenue mapping may be incomplete.")
    if metrics.get("realized_revenue", 0) == 0:
        caveats.append("Realized work-order revenue is zero or unavailable in current board data.")
    if not metrics.get("revenue_by_sector"):
        caveats.append("Sector revenue distribution is unavailable for current snapshot.")
    return caveats


def _build_forecast(deals) -> Dict[str, int]:
    today = date.today()
    window_start = today - timedelta(days=90)
    recent = [
        d for d in deals
        if d.get("created_date") and d["created_date"] >= window_start
    ]
    recent_revenue = sum(d.get("revenue") or 0 for d in recent)
    return {
        "forecast_next_90d_revenue": int(recent_revenue),
        "forecast_next_90d_deals": int(len(recent)),
    }


def process_query(
    user_query: str,
    deals_board_id: Optional[str] = None,
    work_orders_board_id: Optional[str] = None,
) -> Dict:

    trace = TraceCollector()
    resolved_deals_board_id = deals_board_id or DEALS_BOARD_ID
    resolved_work_orders_board_id = work_orders_board_id or WORK_ORDERS_BOARD_ID
    if not resolved_deals_board_id or not resolved_work_orders_board_id:
        raise ValueError("Board IDs are not configured. Set DEALS_BOARD_ID and WORK_ORDERS_BOARD_ID.")

    trace.add(f"Fetching Deals board {resolved_deals_board_id} from monday.com (live API call)")
    raw_deals = fetch_board_items(resolved_deals_board_id)

    trace.add(f"Fetching Work Orders board {resolved_work_orders_board_id} from monday.com (live API call)")
    raw_work_orders = fetch_board_items(resolved_work_orders_board_id)

    trace.add("Cleaning and normalizing data")
    deals = clean_deals_data(raw_deals)
    work_orders = clean_work_orders_data(raw_work_orders)

    trace.add("Computing cross-board business metrics")
    metrics = {
        "pipeline": total_pipeline_value(deals),
        "revenue_by_sector": revenue_by_sector(deals),
        "deal_count_by_stage": deal_count_by_stage(deals),
        "average_deal_size": average_deal_size(deals),
        "sector_risk": sector_concentration_risk(deals),
        "work_order_status": work_order_status_distribution(work_orders),
        "realized_revenue": total_realized_revenue(work_orders),
        "delay_analysis": delay_analysis(work_orders),
    }

    intent = classify_intent(user_query)
    rag_corpus = _build_rag_corpus(metrics)
    retrieved_context = _retrieve_context(user_query, rag_corpus, top_k=2)
    if retrieved_context:
        trace.add(
            "Retrieved context chunks: "
            + ", ".join(chunk["title"] for chunk in retrieved_context)
        )
    else:
        trace.add("Retrieved context chunks: none")

    trace.add(f"Classified query intent: {intent}")
    trace.add("Generating executive summary")
    insight = generate_executive_summary(user_query, metrics, retrieved_context)
    forecast = _build_forecast(deals)
    sector_risk = metrics.get("sector_risk") or {}
    kpis = {
        "total_pipeline_value": metrics["pipeline"].get("total_pipeline_value", 0),
        "excluded_missing_revenue": metrics["pipeline"].get("excluded_missing_revenue", 0),
        "average_deal_size": round(metrics.get("average_deal_size", 0), 2),
        "top_sector": sector_risk.get("top_sector"),
        "sector_concentration_pct": sector_risk.get("percentage_contribution"),
        "realized_revenue": metrics.get("realized_revenue", 0),
        "delay_pct": metrics.get("delay_analysis", {}).get("delayed_percentage", 0),
        "forecast_next_90d_revenue": forecast["forecast_next_90d_revenue"],
        "forecast_next_90d_deals": forecast["forecast_next_90d_deals"],
    }
    charts = {
        "revenue_by_sector": metrics.get("revenue_by_sector", {}),
        "deal_count_by_stage": metrics.get("deal_count_by_stage", {}),
        "work_order_status": metrics.get("work_order_status", {}),
    }
    caveats = _generate_caveats(metrics)

    return {
        "intent": intent,
        "summary": insight,
        "kpis": kpis,
        "charts": charts,
        "caveats": caveats,
        "metrics": metrics,
        "tenant_context": {
            "deals_board_id": str(resolved_deals_board_id),
            "work_orders_board_id": str(resolved_work_orders_board_id),
        },
        "response": insight,
        "trace": trace.as_list()
    }
