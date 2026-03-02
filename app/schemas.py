from typing import Dict, List, Literal, Optional
from pydantic import BaseModel, Field


class QueryRequest(BaseModel):
    query: str = Field(..., min_length=3, max_length=1000)


class KPIBlock(BaseModel):
    total_pipeline_value: int
    excluded_missing_revenue: int
    average_deal_size: float
    top_sector: Optional[str] = None
    sector_concentration_pct: Optional[float] = None
    realized_revenue: int
    delay_pct: float
    forecast_next_90d_revenue: int
    forecast_next_90d_deals: int


class ChartBlock(BaseModel):
    revenue_by_sector: Dict[str, int]
    deal_count_by_stage: Dict[str, int]
    work_order_status: Dict[str, int]


class ChatResponse(BaseModel):
    request_id: str
    timestamp_utc: str
    latency_ms: int
    intent: Literal["pipeline", "sector", "execution", "assistant", "general"]
    summary: str
    kpis: KPIBlock
    charts: ChartBlock
    caveats: List[str]
    trace: List[str]
    tenant_context: Dict[str, str]
    # Backward compatibility field for existing frontend contracts.
    response: str
