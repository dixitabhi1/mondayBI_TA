from collections import defaultdict


def total_pipeline_value(deals):
    """
    Sum of all revenue where stage is not Closed.
    """
    total = 0
    missing_count = 0

    for deal in deals:
        revenue = deal.get("revenue")

        if revenue is None:
            missing_count += 1
            continue

        total += revenue

    return {
        "total_pipeline_value": total,
        "excluded_missing_revenue": missing_count
    }


def revenue_by_sector(deals):
    """
    Aggregate revenue grouped by sector.
    """
    sector_totals = defaultdict(int)

    for deal in deals:
        sector = deal.get("sector") or "Unknown"
        revenue = deal.get("revenue") or 0

        sector_totals[sector] += revenue

    return dict(sector_totals)


def deal_count_by_stage(deals):
    """
    Count number of deals per stage.
    """
    stage_counts = defaultdict(int)

    for deal in deals:
        stage = deal.get("stage") or "Unknown"
        stage_counts[stage] += 1

    return dict(stage_counts)


def average_deal_size(deals):
    """
    Calculate average revenue across valid deals.
    """
    revenues = [d["revenue"] for d in deals if d.get("revenue")]

    if not revenues:
        return 0

    return sum(revenues) / len(revenues)


def sector_concentration_risk(deals):
    """
    Calculate percentage contribution of top sector.
    """
    sector_totals = revenue_by_sector(deals)

    if not sector_totals:
        return {}

    total_revenue = sum(sector_totals.values())

    if total_revenue == 0:
        return {}

    top_sector = max(sector_totals, key=sector_totals.get)
    top_value = sector_totals[top_sector]

    percentage = (top_value / total_revenue) * 100

    return {
        "top_sector": top_sector,
        "top_sector_revenue": top_value,
        "percentage_contribution": round(percentage, 2)
    }

def work_order_status_distribution(work_orders):
    status_counts = {}

    for wo in work_orders:
        status = wo.get("status") or "Unknown"
        status_counts[status] = status_counts.get(status, 0) + 1

    return status_counts


def total_realized_revenue(work_orders):
    total = 0

    for wo in work_orders:
        revenue = wo.get("revenue")
        if revenue:
            total += revenue

    return total


def delay_analysis(work_orders):
    delayed = 0
    total = 0

    for wo in work_orders:
        expected = wo.get("expected_completion")
        actual = wo.get("actual_completion")

        if expected and actual:
            total += 1
            if actual > expected:
                delayed += 1

    if total == 0:
        return {"delayed_percentage": 0}

    return {
        "delayed_percentage": round((delayed / total) * 100, 2)
    }