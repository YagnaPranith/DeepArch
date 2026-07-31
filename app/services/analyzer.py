"""Local, rule-based dataset analysis for the Day 2 AutoML decision stage."""

from __future__ import annotations

import json
import re
import zipfile
from pathlib import Path
from typing import Any

import pandas as pd
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models.dataset import Dataset
from app.models.dataset_analysis import DatasetAnalysis

IMAGE_EXTENSIONS = {".jpg", ".jpeg", ".png", ".bmp", ".gif", ".webp"}
TARGET_HINTS = ("target", "label", "class", "outcome", "result", "churn", "salary", "price", "score", "y")


def _prompt_target(columns: list[str], prompt: str) -> str | None:
    prompt_lower = prompt.lower()
    for column in columns:
        if re.search(rf"\b{re.escape(column.lower())}\b", prompt_lower):
            return column
    return None


def _likely_target(frame: pd.DataFrame, prompt: str) -> str | None:
    if frame.empty or not len(frame.columns):
        return None
    columns = [str(column) for column in frame.columns]
    prompted = _prompt_target(columns, prompt)
    if prompted:
        return prompted
    hinted = next((column for column in columns if any(hint in column.lower() for hint in TARGET_HINTS)), None)
    return hinted or columns[-1]


def _problem_for_target(series: pd.Series) -> str:
    values = series.dropna()
    if values.empty:
        return "unsupervised"
    unique_count = int(values.nunique())
    numeric = pd.api.types.is_numeric_dtype(values)
    if not numeric or unique_count <= min(20, max(2, int(len(values) * 0.15))):
        return "classification"
    return "regression"


def _tabular_analysis(frame: pd.DataFrame, prompt: str) -> dict[str, Any]:
    frame.columns = [str(column) for column in frame.columns]
    target = _likely_target(frame, prompt)
    problem_type = _problem_for_target(frame[target]) if target else "unsupervised"
    numeric_columns = [column for column in frame.columns if pd.api.types.is_numeric_dtype(frame[column])]
    categorical_columns = [column for column in frame.columns if column not in numeric_columns]
    missing_values = int(frame.isna().sum().sum())
    steps = ["Remove duplicate rows", "Split data into training and test sets"]
    if missing_values:
        steps.insert(0, "Impute missing numerical and categorical values")
    if categorical_columns:
        steps.append("Encode categorical features")
    if numeric_columns:
        steps.append("Scale numerical features")
    if target and problem_type != "unsupervised":
        steps.append(f"Separate target column: {target}")
    pipeline = "Deep Learning tabular pipeline" if "deep learning" in prompt.lower() else "Scikit-learn tabular ML pipeline"
    return {
        "dataset_type": "Tabular",
        "problem_type": problem_type,
        "selected_pipeline": pipeline,
        "target_column": target if problem_type != "unsupervised" else None,
        "summary": {
            "rows": int(len(frame)), "columns": int(len(frame.columns)), "numeric_columns": len(numeric_columns),
            "categorical_columns": len(categorical_columns), "missing_values": missing_values,
            "duplicate_rows": int(frame.duplicated().sum()), "column_names": frame.columns.tolist(),
        },
        "preprocessing_steps": steps,
    }


def _text_analysis(path: Path) -> dict[str, Any]:
    content = path.read_bytes()[:2_000_000].decode("utf-8", errors="replace")
    lines = [line for line in content.splitlines() if line.strip()]
    words = re.findall(r"\b\w+\b", content.lower())
    return {
        "dataset_type": "Text",
        "problem_type": "text analysis",
        "selected_pipeline": "Local NLP pipeline",
        "target_column": None,
        "summary": {"non_empty_lines": len(lines), "word_count": len(words), "sampled_bytes": min(path.stat().st_size, 2_000_000)},
        "preprocessing_steps": ["Lowercase text", "Remove punctuation", "Tokenize text", "Remove stop words", "Vectorize text with TF-IDF"],
    }


def _image_archive_analysis(path: Path) -> dict[str, Any]:
    with zipfile.ZipFile(path) as archive:
        files = [name for name in archive.namelist() if not name.endswith("/")]
    image_files = [name for name in files if Path(name).suffix.lower() in IMAGE_EXTENSIONS]
    classes = sorted({Path(name).parts[0] for name in image_files if len(Path(name).parts) > 1})
    return {
        "dataset_type": "Image" if image_files else "Archive",
        "problem_type": "image classification" if image_files and len(classes) > 1 else "image analysis" if image_files else "unknown",
        "selected_pipeline": "Local CNN image pipeline" if image_files else "Manual review required",
        "target_column": None,
        "summary": {"archive_files": len(files), "image_files": len(image_files), "detected_classes": len(classes), "class_names": classes[:25]},
        "preprocessing_steps": ["Resize images", "Normalize pixel values", "Create train-validation split", "Apply image augmentation"] if image_files else ["Inspect archive contents"],
    }


def inspect_dataset(path: Path, file_type: str, prompt: str = "") -> dict[str, Any]:
    if file_type == "csv":
        return _tabular_analysis(pd.read_csv(path, nrows=10_000), prompt)
    if file_type in {"xlsx", "xls"}:
        return _tabular_analysis(pd.read_excel(path, nrows=10_000), prompt)
    if file_type == "json":
        raw = json.loads(path.read_text(encoding="utf-8"))
        if isinstance(raw, list) and raw and isinstance(raw[0], dict):
            return _tabular_analysis(pd.json_normalize(raw[:10_000]), prompt)
        return _text_analysis(path)
    if file_type == "txt":
        return _text_analysis(path)
    if file_type == "zip":
        return _image_archive_analysis(path)
    raise ValueError(f"Unsupported analysis format: {file_type}")


def analyze_dataset(db: Session, dataset: Dataset, prompt: str = "") -> DatasetAnalysis:
    result = inspect_dataset(Path(dataset.stored_path), dataset.file_type, prompt)
    analysis = db.scalar(select(DatasetAnalysis).where(DatasetAnalysis.dataset_id == dataset.id))
    if analysis is None:
        analysis = DatasetAnalysis(dataset_id=dataset.id, **result)
        db.add(analysis)
    else:
        for field, value in result.items():
            setattr(analysis, field, value)
        analysis.status = "complete"
        analysis.error_message = None
    db.commit()
    db.refresh(analysis)
    return analysis
