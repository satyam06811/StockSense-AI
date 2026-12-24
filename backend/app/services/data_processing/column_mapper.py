"""Column detection, smart auto-mapping, and mapping validation."""

import re
from typing import Dict, List, Optional

import pandas as pd

from app.services.data_processing.constants import (
    FIELD_ALIASES,
    REQUIRED_STANDARD_FIELDS,
    STANDARD_FIELDS,
)


class ColumnMappingError(ValueError):
    """Raised when standard retail column mappings are invalid or incomplete."""


def _normalize_header(name: str) -> str:
    """Normalize a column name for fuzzy alias comparison."""
    return re.sub(r"[^a-z0-9]", "", str(name).lower())


def suggest_column_mapping(detected_columns: List[str]) -> Dict[str, Optional[str]]:
    """Suggest mappings from detected file columns to standard StockSense fields."""
    normalized_lookup: Dict[str, str] = {}
    for col in detected_columns:
        norm = _normalize_header(col)
        if norm and norm not in normalized_lookup:
            normalized_lookup[norm] = col

    mapping: Dict[str, Optional[str]] = {field: None for field in STANDARD_FIELDS}
    used_sources = set()

    for std_field in STANDARD_FIELDS:
        candidates = [_normalize_header(std_field)] + FIELD_ALIASES.get(std_field, [])
        for alias in candidates:
            source_col = normalized_lookup.get(alias)
            if source_col and source_col not in used_sources:
                mapping[std_field] = source_col
                used_sources.add(source_col)
                break

    return mapping


def validate_column_mapping(
    mapping: Dict[str, Optional[str]], detected_columns: List[str]
) -> Dict[str, Optional[str]]:
    """Validate that required standard fields are mapped cleanly to existing columns."""
    clean_mapping: Dict[str, Optional[str]] = {}
    detected_set = set(detected_columns)
    seen_sources: Dict[str, str] = {}

    for std_field in STANDARD_FIELDS:
        source_col = mapping.get(std_field)
        if source_col is not None:
            source_col = str(source_col).strip()
            if source_col == "":
                source_col = None

        if source_col is not None:
            if source_col not in detected_set:
                raise ColumnMappingError(
                    f"Mapped column '{source_col}' for '{std_field}' was not found in uploaded file."
                )
            if source_col in seen_sources:
                raise ColumnMappingError(
                    f"Source column '{source_col}' cannot be mapped to both "
                    f"'{seen_sources[source_col]}' and '{std_field}'."
                )
            seen_sources[source_col] = std_field

        clean_mapping[std_field] = source_col

    missing_required = [
        req for req in REQUIRED_STANDARD_FIELDS if not clean_mapping.get(req)
    ]
    if missing_required:
        raise ColumnMappingError(
            f"Required fields must be mapped before analysis: {', '.join(missing_required)}."
        )

    return clean_mapping


def apply_column_mapping(
    df: pd.DataFrame, validated_mapping: Dict[str, Optional[str]]
) -> pd.DataFrame:
    """Create a standardized DataFrame preserving original 1-based row numbers."""
    mapped = pd.DataFrame(index=df.index)
    mapped["_raw_row_number"] = df.index.to_numpy() + 1

    for std_field in STANDARD_FIELDS:
        source_col = validated_mapping.get(std_field)
        if source_col and source_col in df.columns:
            mapped[std_field] = df[source_col]
        else:
            mapped[std_field] = None

    return mapped
