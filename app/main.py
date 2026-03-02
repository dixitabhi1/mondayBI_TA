from collections import defaultdict, deque
from datetime import datetime, timezone
from time import perf_counter
from uuid import uuid4

from fastapi import FastAPI, Header, HTTPException, Request
from fastapi.responses import JSONResponse
from pydantic import ValidationError

from app.agent import process_query
from app.schemas import ChatResponse, QueryRequest
from app.tools.monday_api import MondayAPIError, check_monday_connectivity

app = FastAPI(title="Monday BI Agent", version="1.1.0")

# Public demo safety: basic in-memory burst limiter per client IP.
_RATE_WINDOW_SECONDS = 60
_RATE_MAX_REQUESTS = 20
_rate_buckets = defaultdict(deque)


def _enforce_rate_limit(client_key: str):
    now = perf_counter()
    bucket = _rate_buckets[client_key]
    while bucket and (now - bucket[0]) > _RATE_WINDOW_SECONDS:
        bucket.popleft()
    if len(bucket) >= _RATE_MAX_REQUESTS:
        raise HTTPException(
            status_code=429,
            detail={
                "error": "rate_limited",
                "message": "Too many requests. Please retry in a minute.",
            },
        )
    bucket.append(now)


@app.exception_handler(MondayAPIError)
async def monday_exception_handler(_: Request, exc: MondayAPIError):
    return JSONResponse(
        status_code=502,
        content={
            "error": "monday_api_error",
            "message": str(exc),
        },
    )


@app.exception_handler(ValueError)
async def value_error_handler(_: Request, exc: ValueError):
    return JSONResponse(
        status_code=422,
        content={
            "error": "validation_error",
            "message": str(exc),
        },
    )


@app.exception_handler(ValidationError)
async def pydantic_error_handler(_: Request, exc: ValidationError):
    return JSONResponse(
        status_code=422,
        content={
            "error": "validation_error",
            "message": "Invalid request payload",
            "details": exc.errors(),
        },
    )


@app.get("/")
def root():
    return {"message": "Monday.com BI Agent is running"}


@app.get("/health")
def health():
    return {
        "status": "ok",
        "service": "monday-bi-agent",
        "timestamp_utc": datetime.now(timezone.utc).isoformat(),
    }


@app.get("/health/deps")
def health_deps():
    try:
        check_monday_connectivity()
        monday_status = "ok"
    except Exception as exc:
        monday_status = f"error: {exc}"

    status = "ok" if monday_status == "ok" else "degraded"
    return {
        "status": status,
        "dependencies": {
            "monday_api": monday_status,
        },
        "timestamp_utc": datetime.now(timezone.utc).isoformat(),
    }


def _validate_board_id(board_id: str | None, header_name: str):
    if board_id is None:
        return None
    board_id = board_id.strip()
    if not board_id:
        return None
    if not board_id.isdigit():
        raise HTTPException(
            status_code=422,
            detail={
                "error": "validation_error",
                "message": f"{header_name} must be a numeric monday board id.",
            },
        )
    return board_id


@app.post("/chat", response_model=ChatResponse)
def chat(
    request: QueryRequest,
    http_request: Request,
    x_deals_board_id: str | None = Header(default=None),
    x_work_orders_board_id: str | None = Header(default=None),
):
    client_key = http_request.client.host if http_request.client else "unknown"
    _enforce_rate_limit(client_key)

    deals_board_id = _validate_board_id(x_deals_board_id, "x-deals-board-id")
    work_orders_board_id = _validate_board_id(x_work_orders_board_id, "x-work-orders-board-id")

    request_id = str(uuid4())
    started = perf_counter()
    result = process_query(
        request.query.strip(),
        deals_board_id=deals_board_id,
        work_orders_board_id=work_orders_board_id,
    )
    latency_ms = int((perf_counter() - started) * 1000)

    return {
        "request_id": request_id,
        "timestamp_utc": datetime.now(timezone.utc).isoformat(),
        "latency_ms": latency_ms,
        "intent": result["intent"],
        "summary": result["summary"],
        "kpis": result["kpis"],
        "charts": result["charts"],
        "caveats": result["caveats"],
        "trace": result["trace"],
        "tenant_context": result["tenant_context"],
        "response": result["response"],
    }
