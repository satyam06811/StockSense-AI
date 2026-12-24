"""Shared analytics filter validation and SQL WHERE clause builders."""

from dataclasses import dataclass
from datetime import date, datetime, time, timezone
from typing import Any, Dict, List, Optional, Tuple


class InvalidFilterError(ValueError):
    """Raised when analytics query parameters (such as date ranges) are invalid."""


@dataclass(frozen=True)
class AnalyticsFilters:
    """Validated query filters applied uniformly across analytics queries."""

    business_id: int
    start_date: Optional[date] = None
    end_date: Optional[date] = None
    stock_code: Optional[str] = None
    country: Optional[str] = None
    upload_id: Optional[int] = None

    def validate(self) -> "AnalyticsFilters":
        """Ensure date bounds and text filters are valid."""
        if self.start_date and self.end_date and self.start_date > self.end_date:
            raise InvalidFilterError(
                "Invalid date range: start_date cannot be after end_date."
            )
        return self


def build_common_where(
    filters: AnalyticsFilters,
    *,
    ordinary_only: bool = True,
    table_alias: str = "ct",
    upload_alias: str = "uh",
) -> Tuple[str, Dict[str, Any]]:
    """Construct parameterized SQL WHERE clause and bind dictionary."""
    filters.validate()
    t = table_alias
    u = upload_alias
    clauses: List[str] = [
        f"{t}.business_id = :business_id",
        f"{u}.upload_status = 'completed'",
        f"{t}.invoice_date IS NOT NULL",
    ]
    params: Dict[str, Any] = {"business_id": filters.business_id}

    if ordinary_only:
        clauses.extend(
            [
                f"{t}.record_status = 'ordinary_sale'",
                f"{t}.is_cancellation = 0",
                f"{t}.quantity > 0",
                f"{t}.unit_price > 0",
            ]
        )
    else:
        clauses.append(f"({t}.record_status = 'cancellation' OR {t}.is_cancellation = 1)")

    if filters.start_date is not None:
        clauses.append(f"{t}.invoice_date >= :start_dt")
        params["start_dt"] = datetime.combine(
            filters.start_date, time.min, tzinfo=timezone.utc
        )

    if filters.end_date is not None:
        clauses.append(f"{t}.invoice_date <= :end_dt")
        params["end_dt"] = datetime.combine(
            filters.end_date, time.max, tzinfo=timezone.utc
        )

    if filters.stock_code:
        clauses.append(f"{t}.stock_code = :stock_code")
        params["stock_code"] = filters.stock_code.strip()

    if filters.country:
        clauses.append(f"{t}.country = :country")
        params["country"] = filters.country.strip()

    if filters.upload_id is not None:
        clauses.append(f"{t}.upload_id = :upload_id")
        params["upload_id"] = filters.upload_id

    return " AND ".join(clauses), params
