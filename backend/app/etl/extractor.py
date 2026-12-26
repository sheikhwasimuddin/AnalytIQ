from pathlib import Path

import pandas as pd

SUPPORTED_EXTENSIONS = {".csv", ".xlsx", ".xls"}


class ExtractionError(ValueError):
    """Raised when an input file cannot be parsed or is unsupported."""


def validate_file_extension(filename: str) -> str:
    ext = Path(filename).suffix.lower()
    if ext not in SUPPORTED_EXTENSIONS:
        raise ExtractionError(
            f"Unsupported file format '{ext}'. Allowed formats: {', '.join(sorted(SUPPORTED_EXTENSIONS))}."
        )
    return ext


def extract_dataframe(file_path: Path) -> tuple[pd.DataFrame, str]:
    """Read a CSV or Excel file into a Pandas DataFrame.

    Handles UTF-8, UTF-8-SIG, and Latin-1 encodings for CSV files.
    """
    if not file_path.exists():
        raise ExtractionError(f"Source file not found: {file_path}")

    ext = validate_file_extension(file_path.name)

    try:
        if ext == ".csv":
            last_error: Exception | None = None
            for encoding in ("utf-8-sig", "utf-8", "latin-1"):
                try:
                    df = pd.read_csv(file_path, encoding=encoding, low_memory=False)
                    return df, "csv"
                except UnicodeDecodeError as exc:
                    last_error = exc
            raise ExtractionError(f"Unable to decode CSV file encoding: {last_error}")

        df = pd.read_excel(file_path, engine="openpyxl" if ext == ".xlsx" else None)
        return df, ext.lstrip(".")
    except ExtractionError:
        raise
    except Exception as exc:
        raise ExtractionError(f"Failed to read file '{file_path.name}': {exc}") from exc
