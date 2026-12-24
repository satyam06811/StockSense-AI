"""File validation, safe storage, and Pandas DataFrame loading for CSV/Excel files."""

import io
import os
import re
import shutil
import tempfile
import uuid
from pathlib import Path
from typing import Any, Dict, List, Tuple

import numpy as np
import pandas as pd
from fastapi import UploadFile

from app.services.data_processing.constants import ALLOWED_EXTENSIONS

UPLOAD_CHUNK_SIZE_BYTES = 1024 * 1024  # 1 MB streaming chunks


class FileValidationError(ValueError):
    """Raised when an uploaded dataset fails format, signature, or size validation."""


class FileTooLargeError(FileValidationError):
    """Raised when an uploaded file exceeds MAX_UPLOAD_SIZE_MB (HTTP 413)."""


def sanitize_filename(filename: str) -> str:
    """Strip directory components and unsafe characters from a user-provided filename."""
    base = Path(filename or "dataset").name
    cleaned = re.sub(r"[^A-Za-z0-9._-]+", "_", base).strip("._")
    return cleaned or "dataset"


def validate_upload_file(
    filename: str, content: bytes, max_size_mb: int
) -> Tuple[str, str]:
    """Validate extension, non-empty payload, size limit, and file signature."""
    if not filename:
        raise FileValidationError("Filename is required.")

    ext = Path(filename).suffix.lower()
    if ext not in ALLOWED_EXTENSIONS:
        raise FileValidationError(
            f"Unsupported file format '{ext or 'unknown'}'. Allowed formats: CSV, XLSX, XLS."
        )

    if not content:
        raise FileValidationError("Uploaded file is empty.")

    max_bytes = max_size_mb * 1024 * 1024
    if len(content) > max_bytes:
        raise FileValidationError(
            f"File exceeds maximum allowed size of {max_size_mb} MB."
        )

    # Signature sanity checks to reject renamed non-tabular binaries
    if ext == ".xlsx" and not content.startswith(b"PK\x03\x04"):
        raise FileValidationError(
            "Invalid .xlsx file signature. Please upload a valid Excel workbook."
        )
    if ext == ".xls" and not content.startswith(b"\xD0\xCF\x11\xE0"):
        raise FileValidationError(
            "Invalid .xls file signature. Please upload a valid Excel 97-2003 workbook."
        )

    return sanitize_filename(filename), ext


async def stream_upload_to_temp_file(
    upload_file: UploadFile, max_size_mb: int
) -> Tuple[Path, str, str, int]:
    """Stream an UploadFile in 1 MB chunks to a temp file, enforcing max_size_mb.

    Returns (temp_path, safe_filename, ext, total_bytes).
    Cleans up the temp file automatically if validation fails.
    """
    filename = upload_file.filename or ""
    if not filename:
        raise FileValidationError("Filename is required.")

    ext = Path(filename).suffix.lower()
    if ext not in ALLOWED_EXTENSIONS:
        raise FileValidationError(
            f"Unsupported file format '{ext or 'unknown'}'. Allowed formats: CSV, XLSX, XLS."
        )

    max_bytes = max_size_mb * 1024 * 1024
    safe_name = sanitize_filename(filename)
    tmp_fd, tmp_name = tempfile.mkstemp(prefix="stocksense_upload_", suffix=ext)
    os.close(tmp_fd)
    tmp_path = Path(tmp_name)

    total_bytes = 0
    header_bytes = b""

    try:
        with open(tmp_path, "wb") as out_f:
            while True:
                chunk = await upload_file.read(UPLOAD_CHUNK_SIZE_BYTES)
                if not chunk:
                    break
                if len(header_bytes) < 8:
                    header_bytes += chunk[: 8 - len(header_bytes)]
                total_bytes += len(chunk)
                if total_bytes > max_bytes:
                    raise FileTooLargeError(
                        f"File exceeds maximum allowed size of {max_size_mb} MB ({max_bytes:,} bytes)."
                    )
                out_f.write(chunk)

        if total_bytes == 0:
            raise FileValidationError("Uploaded file is empty.")

        if ext == ".xlsx" and not header_bytes.startswith(b"PK\x03\x04"):
            raise FileValidationError(
                "Invalid .xlsx file signature. Please upload a valid Excel workbook."
            )
        if ext == ".xls" and not header_bytes.startswith(b"\xD0\xCF\x11\xE0"):
            raise FileValidationError(
                "Invalid .xls file signature. Please upload a valid Excel 97-2003 workbook."
            )

        return tmp_path, safe_name, ext, total_bytes
    except Exception:
        tmp_path.unlink(missing_ok=True)
        raise


def move_temp_to_original_storage(
    business_id: int, safe_filename: str, temp_path: Path, storage_root: str
) -> str:
    """Move a validated temp file into business-scoped permanent storage."""
    root_path = Path(storage_root).resolve()
    business_dir = (root_path / f"business_{business_id}").resolve()
    if not str(business_dir).startswith(str(root_path)):
        raise FileValidationError("Invalid storage directory target.")

    business_dir.mkdir(parents=True, exist_ok=True)
    unique_name = f"{uuid.uuid4().hex}_{safe_filename}"
    target_path = (business_dir / unique_name).resolve()
    if not str(target_path).startswith(str(business_dir)):
        raise FileValidationError("Invalid target file path.")

    shutil.move(str(temp_path), str(target_path))
    return str(target_path)


def save_original_file(
    business_id: int, safe_filename: str, content: bytes, storage_root: str
) -> str:
    """Persist the untouched original file inside a business-scoped directory."""
    root_path = Path(storage_root).resolve()
    business_dir = (root_path / f"business_{business_id}").resolve()
    if not str(business_dir).startswith(str(root_path)):
        raise FileValidationError("Invalid storage directory target.")

    business_dir.mkdir(parents=True, exist_ok=True)
    unique_name = f"{uuid.uuid4().hex}_{safe_filename}"
    target_path = (business_dir / unique_name).resolve()
    if not str(target_path).startswith(str(business_dir)):
        raise FileValidationError("Invalid target file path.")

    target_path.write_bytes(content)
    return str(target_path)


def _read_csv_with_fallback(content: bytes) -> pd.DataFrame:
    """Read CSV bytes trying common retail file encodings."""
    last_error: Exception | None = None
    for encoding in ("utf-8-sig", "utf-8", "cp1252", "latin-1"):
        try:
            text_stream = io.StringIO(content.decode(encoding))
            df = pd.read_csv(
                text_stream,
                dtype=str,
                keep_default_na=True,
                na_values=["", "NA", "N/A", "null", "NULL", "None", "nan", "NaN"],
            )
            return df
        except UnicodeDecodeError as exc:
            last_error = exc
        except pd.errors.EmptyDataError as exc:
            raise FileValidationError("CSV file contains no tabular data.") from exc
        except Exception as exc:
            raise FileValidationError(f"Unable to parse CSV file: {exc}") from exc

    raise FileValidationError(
        f"Unable to decode CSV file encoding: {last_error}"
    )


def load_dataframe_from_bytes(content: bytes, file_ext: str) -> pd.DataFrame:
    """Load CSV, XLSX, or XLS bytes into a clean Pandas DataFrame."""
    ext = file_ext.lower()
    if ext == ".csv":
        df = _read_csv_with_fallback(content)
    elif ext == ".xlsx":
        try:
            df = pd.read_excel(
                io.BytesIO(content),
                engine="openpyxl",
                dtype=str,
                keep_default_na=True,
            )
        except Exception as exc:
            raise FileValidationError(f"Unable to read .xlsx workbook: {exc}") from exc
    elif ext == ".xls":
        try:
            df = pd.read_excel(
                io.BytesIO(content),
                engine="xlrd",
                dtype=str,
                keep_default_na=True,
            )
        except Exception as exc:
            raise FileValidationError(f"Unable to read .xls workbook: {exc}") from exc
    else:
        raise FileValidationError(f"Unsupported file format: {ext}")

    # Normalize column headers (handle unnamed or whitespace headers cleanly)
    df.columns = [
        str(col).strip() if str(col).strip() else f"Column_{idx + 1}"
        for idx, col in enumerate(df.columns)
    ]

    if df.empty or len(df.columns) == 0:
        raise FileValidationError(
            "Uploaded file contains headers only or zero data rows."
        )

    # Drop completely empty trailing Excel rows while keeping genuine partial rows
    df = df.dropna(how="all").reset_index(drop=True)
    if df.empty:
        raise FileValidationError("Uploaded file contains no non-empty rows.")

    return df


def load_dataframe_from_path(file_path: str, file_ext: str) -> pd.DataFrame:
    """Reload an original persisted file from disk."""
    path = Path(file_path)
    if not path.is_file():
        raise FileValidationError("Original uploaded file could not be located on disk.")
    return load_dataframe_from_bytes(path.read_bytes(), file_ext)


def json_safe_value(value: Any) -> Any:
    """Convert Pandas/NumPy scalar values into JSON-serializable Python primitives."""
    if value is None:
        return None
    if isinstance(value, float) and (np.isnan(value) or np.isinf(value)):
        return None
    try:
        if pd.isna(value):
            return None
    except (TypeError, ValueError):
        pass
    if isinstance(value, (np.integer,)):
        return int(value)
    if isinstance(value, (np.floating,)):
        val = float(value)
        return None if (np.isnan(val) or np.isinf(val)) else val
    if isinstance(value, (np.bool_,)):
        return bool(value)
    if isinstance(value, pd.Timestamp):
        return value.isoformat()
    return str(value) if not isinstance(value, (str, int, float, bool)) else value


def dataframe_preview_rows(df: pd.DataFrame, limit: int = 15) -> List[Dict[str, Any]]:
    """Return first `limit` rows as JSON-safe dictionaries."""
    sample = df.head(limit)
    rows: List[Dict[str, Any]] = []
    for _, series in sample.iterrows():
        rows.append({col: json_safe_value(series[col]) for col in sample.columns})
    return rows


def clean_text_value(value: Any, collapse_whitespace: bool = True) -> str | None:
    """Trim whitespace, collapse internal spacing, and convert empty strings to None."""
    if value is None or pd.isna(value):
        return None
    text = str(value).strip()
    if text == "" or text.lower() in {"nan", "none", "null"}:
        return None
    if collapse_whitespace:
        text = re.sub(r"\s+", " ", text)
    return text


def ensure_safe_download_path(file_path: str, storage_root: str) -> Path:
    """Verify a stored file path resides safely inside storage_root and exists."""
    root = Path(storage_root).resolve()
    target = Path(file_path).resolve()
    if not str(target).startswith(str(root)):
        raise FileValidationError("Access denied to file outside storage root.")
    if not os.path.isfile(target):
        raise FileValidationError("Stored original file no longer exists on disk.")
    return target
