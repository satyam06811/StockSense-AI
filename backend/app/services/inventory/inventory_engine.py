"""Inventory Intelligence engine: ROP, safety stock, alerts, turnover, and dead stock."""

import math
from datetime import date, timedelta
from typing import Any, Dict, List, Optional

import numpy as np
import pandas as pd
from sqlalchemy import text
from sqlalchemy.orm import Session

from app.models.inventory import Inventory

DEFAULT_ASSUMED_LEAD_TIME_DAYS = 7


def _fetch_sales_demand_by_sku(
    db: Session, business_id: int
) -> tuple[Dict[str, Dict[str, Any]], int, Optional[date]]:
    """Aggregate daily ordinary demand per SKU strictly excluding cancellations."""
    bounds_sql = text(
        """
        SELECT
            MIN(DATE(ct.invoice_date)) AS min_dt,
            MAX(DATE(ct.invoice_date)) AS max_dt
        FROM cleaned_transactions ct
        INNER JOIN upload_history uh ON uh.id = ct.upload_id
        WHERE ct.business_id = :business_id
          AND uh.upload_status = 'completed'
          AND ct.record_status = 'ordinary_sale'
          AND ct.is_cancellation = 0
          AND ct.quantity > 0
          AND ct.unit_price > 0
          AND ct.invoice_date IS NOT NULL
        """
    )
    bounds = db.execute(bounds_sql, {"business_id": business_id}).mappings().first()
    if not bounds or bounds["min_dt"] is None or bounds["max_dt"] is None:
        return {}, 0, None

    min_dt = pd.to_datetime(bounds["min_dt"]).date()
    max_dt = pd.to_datetime(bounds["max_dt"]).date()
    global_span_days = max(1, (max_dt - min_dt).days + 1)
    cutoff_30d = max_dt - timedelta(days=29)

    daily_sql = text(
        """
        SELECT
            ct.stock_code AS sku,
            DATE(ct.invoice_date) AS sale_date,
            COALESCE(SUM(ct.quantity), 0) AS units_sold
        FROM cleaned_transactions ct
        INNER JOIN upload_history uh ON uh.id = ct.upload_id
        WHERE ct.business_id = :business_id
          AND uh.upload_status = 'completed'
          AND ct.record_status = 'ordinary_sale'
          AND ct.is_cancellation = 0
          AND ct.quantity > 0
          AND ct.unit_price > 0
          AND ct.invoice_date IS NOT NULL
          AND ct.stock_code IS NOT NULL
        GROUP BY ct.stock_code, DATE(ct.invoice_date)
        """
    )
    rows = [dict(r) for r in db.execute(daily_sql, {"business_id": business_id}).mappings().all()]
    if not rows:
        return {}, global_span_days, max_dt

    df = pd.DataFrame(rows)
    df["sale_date"] = pd.to_datetime(df["sale_date"])
    df["units_sold"] = df["units_sold"].astype(float)

    full_idx = pd.date_range(start=min_dt, end=max_dt, freq="D")
    stats_by_sku: Dict[str, Dict[str, Any]] = {}

    for sku, grp in df.groupby("sku"):
        series = (
            grp.set_index("sale_date")["units_sold"]
            .reindex(full_idx)
            .fillna(0.0)
        )
        total_units = int(series.sum())
        avg_daily = float(series.mean())
        std_daily = float(series.std(ddof=1)) if len(series) >= 2 else 0.0
        units_last_30 = int(series.loc[series.index >= pd.Timestamp(cutoff_30d)].sum())

        stats_by_sku[str(sku)] = {
            "avg_daily_demand": avg_daily,
            "demand_std_dev": std_daily,
            "sales_units_observed": total_units,
            "sales_span_days": global_span_days,
            "units_last_30d": units_last_30,
        }

    return stats_by_sku, global_span_days, max_dt


def evaluate_inventory_records(
    db: Session,
    business_id: int,
    inventory_rows: List[Inventory],
) -> Dict[str, Any]:
    """Compute stock health, ROP, safety stock, turnover, and replenishment insights."""
    if not inventory_rows:
        return {
            "business_id": business_id,
            "has_inventory": False,
            "assumed_lead_time_default_days": DEFAULT_ASSUMED_LEAD_TIME_DAYS,
            "assumptions_notice": [],
            "summary": {
                "total_tracked_skus": 0,
                "total_units_on_hand": 0,
                "out_of_stock_count": 0,
                "low_stock_count": 0,
                "excess_stock_count": 0,
                "healthy_stock_count": 0,
                "slow_moving_count": 0,
                "dead_stock_count": 0,
                "reorder_needed_count": 0,
                "total_inventory_cost_value": None,
                "skus_with_cost_data": 0,
                "skus_with_assumed_lead_time": 0,
            },
            "alerts": [],
            "replenishment_recommendations": [],
            "items": [],
        }

    demand_by_sku, global_span_days, max_sales_date = _fetch_sales_demand_by_sku(
        db, business_id
    )

    evaluated_items: List[Dict[str, Any]] = []
    total_cost_value = 0.0
    skus_with_cost = 0
    skus_assumed_lt = 0
    total_units_on_hand = 0

    for inv in inventory_rows:
        product = inv.product
        sku = product.sku
        demand_info = demand_by_sku.get(sku)

        is_demand_available = demand_info is not None
        avg_daily = float(demand_info["avg_daily_demand"]) if demand_info else 0.0
        std_daily = float(demand_info["demand_std_dev"]) if demand_info else 0.0
        units_observed = int(demand_info["sales_units_observed"]) if demand_info else 0
        sales_span = int(demand_info["sales_span_days"]) if demand_info else global_span_days
        units_last_30 = int(demand_info["units_last_30d"]) if demand_info else 0

        is_lt_assumed = inv.lead_time_days is None
        effective_lt = (
            int(inv.lead_time_days)
            if inv.lead_time_days is not None
            else DEFAULT_ASSUMED_LEAD_TIME_DAYS
        )
        if is_lt_assumed:
            skus_assumed_lt += 1

        # Safety Stock (user override or statistical 95% service-level Z=1.65)
        if inv.safety_stock_override is not None:
            safety_stock = int(inv.safety_stock_override)
            safety_source = "user_configured"
        else:
            safety_stock = int(
                math.ceil(1.65 * std_daily * math.sqrt(effective_lt))
            )
            safety_source = "calculated_from_demand"

        # Transparent Reorder Point = Average Daily Demand * Lead Time + Safety Stock
        rop_exact = (avg_daily * effective_lt) + safety_stock
        reorder_point = int(math.ceil(rop_exact))
        rop_formula = (
            f"{avg_daily:.2f} × {effective_lt}d + {safety_stock} = {reorder_point}"
        )

        effective_threshold = max(int(inv.minimum_stock), reorder_point)
        current_stock = int(inv.current_stock)
        opening_stock = int(inv.opening_stock)
        total_units_on_hand += current_stock

        days_of_supply: Optional[float] = (
            round(current_stock / avg_daily, 1) if avg_daily > 0 else None
        )

        # Stock status
        if current_stock <= 0:
            stock_status = "out_of_stock"
        elif current_stock <= effective_threshold:
            stock_status = "low_stock"
        elif (days_of_supply is not None and days_of_supply > 90.0) or (
            avg_daily > 0 and current_stock > max(effective_threshold * 3, 1)
        ):
            stock_status = "excess_stock"
        else:
            stock_status = "healthy"

        # Inventory Turnover (only when unit_cost exists)
        unit_cost_val = float(inv.unit_cost) if inv.unit_cost is not None else None
        inventory_value: Optional[float] = None
        inventory_turnover: Optional[float] = None

        if unit_cost_val is not None and unit_cost_val > 0:
            skus_with_cost += 1
            inventory_value = round(current_stock * unit_cost_val, 2)
            total_cost_value += inventory_value

            avg_inv_units = (opening_stock + current_stock) / 2.0
            if units_observed > 0 and avg_inv_units > 0:
                cogs = units_observed * unit_cost_val
                avg_inv_val = avg_inv_units * unit_cost_val
                inventory_turnover = round(cogs / avg_inv_val, 2)
                turnover_note = (
                    f"COGS (${cogs:,.2f}) / Avg Inventory Value (${avg_inv_val:,.2f}) "
                    f"across {sales_span}d sales window."
                )
            else:
                turnover_note = (
                    "Cannot compute turnover: requires positive observed sales and average inventory > 0."
                )
        else:
            turnover_note = (
                "Unit cost missing — provide unit_cost to compute Inventory Turnover."
            )

        # Movement status: Slow Moving & Dead Stock (requires >= 30d history)
        stock_holding_days = 0
        if inv.stock_as_of_date is not None:
            ref_end = max_sales_date or date.today()
            stock_holding_days = max(0, (ref_end - inv.stock_as_of_date).days + 1)
        effective_history_days = max(sales_span, stock_holding_days)

        if current_stock <= 0:
            movement_status = "normal"
            movement_note = "Out of stock — replenishment required."
        elif effective_history_days < 30:
            if is_demand_available and effective_history_days >= 14 and avg_daily <= 0.15:
                movement_status = "slow_moving"
                movement_note = (
                    f"Slow velocity ({avg_daily:.2f} units/day over {effective_history_days}d)."
                )
            else:
                movement_status = "insufficient_history"
                movement_note = (
                    f"Only {effective_history_days}d of stock/sales history available; "
                    ">= 30 days required for Dead Stock analysis."
                )
        else:
            if units_last_30 == 0:
                movement_status = "dead_stock"
                movement_note = (
                    f"Zero units sold in the last 30+ days across {effective_history_days}d "
                    f"history while holding {current_stock} units."
                )
            elif avg_daily <= 0.15 or (
                days_of_supply is not None and days_of_supply > 120.0
            ):
                movement_status = "slow_moving"
                movement_note = (
                    f"Low velocity ({avg_daily:.2f} units/day"
                    + (
                        f", {days_of_supply:.0f} days of supply)."
                        if days_of_supply is not None
                        else ")."
                    )
                )
            else:
                movement_status = "normal"
                movement_note = f"Active movement ({avg_daily:.2f} units/day)."

        # Replenishment recommendations
        needs_reorder = current_stock <= effective_threshold
        recommended_qty = 0
        reorder_priority = None
        if needs_reorder:
            cycle_demand = int(math.ceil(avg_daily * max(effective_lt, 14)))
            target_stock = effective_threshold + cycle_demand
            computed_qty = max(1, target_stock - current_stock)
            recommended_qty = max(inv.reorder_quantity or 0, computed_qty)
            if current_stock <= 0:
                reorder_priority = "critical"
            elif current_stock <= safety_stock or current_stock <= int(inv.minimum_stock):
                reorder_priority = "high"
            else:
                reorder_priority = "medium"

        evaluated_items.append(
            {
                "inventory_id": inv.id,
                "product_id": product.id,
                "sku": sku,
                "product_name": product.product_name,
                "category": product.category,
                "selling_price": float(product.selling_price),
                "opening_stock": opening_stock,
                "current_stock": current_stock,
                "minimum_stock": int(inv.minimum_stock),
                "lead_time_days": inv.lead_time_days,
                "effective_lead_time_days": effective_lt,
                "is_lead_time_assumed": is_lt_assumed,
                "avg_daily_demand": round(avg_daily, 3),
                "demand_std_dev": round(std_daily, 3),
                "sales_units_observed": units_observed,
                "sales_span_days": sales_span,
                "is_demand_available": is_demand_available,
                "safety_stock": safety_stock,
                "safety_stock_source": safety_source,
                "reorder_point": reorder_point,
                "reorder_point_formula": rop_formula,
                "days_of_supply": days_of_supply,
                "stock_status": stock_status,
                "movement_status": movement_status,
                "movement_note": movement_note,
                "unit_cost": unit_cost_val,
                "inventory_value": inventory_value,
                "inventory_turnover": inventory_turnover,
                "turnover_note": turnover_note,
                "needs_reorder": needs_reorder,
                "recommended_reorder_qty": recommended_qty,
                "reorder_priority": reorder_priority,
                "supplier_name": inv.supplier_name,
                "supplier_contact": inv.supplier_contact,
                "reorder_quantity_configured": inv.reorder_quantity,
                "data_source": inv.data_source,
                "stock_as_of_date": inv.stock_as_of_date,
                "updated_at": inv.updated_at,
            }
        )

    out_of_stock = [i for i in evaluated_items if i["stock_status"] == "out_of_stock"]
    low_stock = [i for i in evaluated_items if i["stock_status"] == "low_stock"]
    excess_stock = [i for i in evaluated_items if i["stock_status"] == "excess_stock"]
    healthy_stock = [i for i in evaluated_items if i["stock_status"] == "healthy"]
    slow_moving = [i for i in evaluated_items if i["movement_status"] == "slow_moving"]
    dead_stock = [i for i in evaluated_items if i["movement_status"] == "dead_stock"]

    alerts = sorted(
        out_of_stock + low_stock,
        key=lambda x: (0 if x["stock_status"] == "out_of_stock" else 1, x["current_stock"]),
    )
    recommendations = sorted(
        [i for i in evaluated_items if i["needs_reorder"]],
        key=lambda x: (
            {"critical": 0, "high": 1, "medium": 2}.get(x["reorder_priority"], 3),
            -x["recommended_reorder_qty"],
        ),
    )

    assumptions_notice: List[str] = []
    if skus_assumed_lt > 0:
        assumptions_notice.append(
            f"{skus_assumed_lt} SKU(s) did not specify supplier lead time and use an assumed default of {DEFAULT_ASSUMED_LEAD_TIME_DAYS} days (clearly tagged in the table)."
        )
    if skus_with_cost < len(evaluated_items):
        missing_cost = len(evaluated_items) - skus_with_cost
        assumptions_notice.append(
            f"{missing_cost} SKU(s) lack unit_cost data; Inventory Turnover is withheld for those items instead of fabricating costs."
        )

    return {
        "business_id": business_id,
        "has_inventory": True,
        "assumed_lead_time_default_days": DEFAULT_ASSUMED_LEAD_TIME_DAYS,
        "assumptions_notice": assumptions_notice,
        "summary": {
            "total_tracked_skus": len(evaluated_items),
            "total_units_on_hand": total_units_on_hand,
            "out_of_stock_count": len(out_of_stock),
            "low_stock_count": len(low_stock),
            "excess_stock_count": len(excess_stock),
            "healthy_stock_count": len(healthy_stock),
            "slow_moving_count": len(slow_moving),
            "dead_stock_count": len(dead_stock),
            "reorder_needed_count": len(recommendations),
            "total_inventory_cost_value": (
                round(total_cost_value, 2) if skus_with_cost > 0 else None
            ),
            "skus_with_cost_data": skus_with_cost,
            "skus_with_assumed_lead_time": skus_assumed_lt,
        },
        "alerts": alerts,
        "replenishment_recommendations": recommendations,
        "items": evaluated_items,
    }
