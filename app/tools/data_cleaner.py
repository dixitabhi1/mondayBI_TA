import json
from datetime import datetime


def _column_list_to_dict(column_values):
    result = {}
    for col in column_values:
        value = _extract_cell_value(col)
        col_id = col.get("id")
        if col_id:
            result[col_id] = value
        title = ((col.get("column") or {}).get("title") or "").strip()
        if title:
            result[_normalize_key(title)] = value
    return result


def _safe_int(value):
    if not value:
        return None

    try:
        value = value.replace(",", "").strip()
        return int(float(value))
    except Exception:
        return None


def _extract_cell_value(column):
    text = column.get("text")
    if text not in (None, ""):
        return text

    raw_value = column.get("value")
    if not raw_value:
        return None

    try:
        parsed = json.loads(raw_value) if isinstance(raw_value, str) else raw_value
    except Exception:
        return None

    for key in ("text", "label", "number", "date"):
        val = parsed.get(key) if isinstance(parsed, dict) else None
        if val not in (None, ""):
            return str(val)
    return None


def _normalize_key(value):
    normalized = "".join(ch.lower() if ch.isalnum() else "_" for ch in value)
    while "__" in normalized:
        normalized = normalized.replace("__", "_")
    return normalized.strip("_")


def _pick(columns, *keys):
    for key in keys:
        if key in columns and columns[key] not in (None, ""):
            return columns[key]
    return None


def _safe_date(value):
    if not value:
        return None

    try:
        return datetime.strptime(value, "%Y-%m-%d").date()
    except Exception:
        pass

    try:
        return datetime.strptime(value, "%Y-%m-%d %H:%M:%S").date()
    except Exception:
        return None


def clean_deals_data(raw_items):
    cleaned = []

    for item in raw_items:
        columns = _column_list_to_dict(item["column_values"])

        cleaned_item = {
            "item_id": item["id"],
            "name": item["name"],
            "owner": _pick(columns, "owner_code", "owner", "color_mm11twtj"),
            "company": _pick(columns, "client_code", "customer_name_code", "dropdown_mm1144kb"),
            "stage": _pick(columns, "deal_status", "status", "color_mm11v85g"),
            "priority": _pick(columns, "closure_probability", "priority", "color_mm11dbrm"),
            "revenue": _safe_int(
                _pick(columns, "masked_deal_value", "numeric_mm11tp2r")
            ),
            "created_date": _safe_date(_pick(columns, "created_date", "date_mm11680a")),
            "expected_close_date": _safe_date(
                _pick(columns, "tentative_close_date", "close_date_a", "date_mm11pd8a")
            ),
            "pipeline_stage": _pick(columns, "deal_stage", "pipeline_stage", "color_mm11eqtp"),
            "product_type": _pick(columns, "product_deal", "product_type", "color_mm11rq5p"),
            "sector": _pick(columns, "sector_service", "sector", "color_mm11h2sm"),
        }

        cleaned.append(cleaned_item)

    return cleaned

def clean_work_orders_data(raw_items):
    cleaned = []

    for item in raw_items:
        columns = _column_list_to_dict(item["column_values"])

        cleaned_item = {
            "item_id": item["id"],
            "name": item["name"],
            "company": _pick(columns, "customer_name_code", "company", "dropdown_mm11vvks"),
            "linked_deal": _pick(columns, "serial", "linked_deal", "dropdown_mm11cbpf"),
            "status": _pick(
                columns,
                "wo_status_billed",
                "execution_status",
                "billing_status",
                "color_mm116g3p",
            ),
            "sector": _pick(columns, "sector", "color_mm11fds9"),
            "expected_completion": _safe_date(
                _pick(columns, "probable_end_date", "expected_completion", "date_mm11httg")
            ),
            "actual_completion": _safe_date(
                _pick(columns, "collection_date", "actual_completion", "date_mm11b661")
            ),
            "revenue": _safe_int(
                _pick(
                    columns,
                    "amount_in_rupees_excl_of_gst_masked",
                    "billed_value_in_rupees_excl_of_gst_masked",
                    "numeric_mm11nxs0",
                )
            ),
        }

        cleaned.append(cleaned_item)

    return cleaned
