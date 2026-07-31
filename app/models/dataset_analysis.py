from datetime import datetime
from typing import Any

from sqlalchemy import DateTime, ForeignKey, JSON, String, Text
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.session import Base


class DatasetAnalysis(Base):
    __tablename__ = "dataset_analyses"

    id: Mapped[int] = mapped_column(primary_key=True)
    dataset_id: Mapped[int] = mapped_column(ForeignKey("datasets.id"), unique=True, index=True)
    dataset_type: Mapped[str] = mapped_column(String(40))
    problem_type: Mapped[str] = mapped_column(String(40))
    selected_pipeline: Mapped[str] = mapped_column(String(80))
    target_column: Mapped[str | None] = mapped_column(String(255), nullable=True)
    summary: Mapped[dict[str, Any]] = mapped_column(JSON)
    preprocessing_steps: Mapped[list[str]] = mapped_column(JSON)
    status: Mapped[str] = mapped_column(String(20), default="complete")
    error_message: Mapped[str | None] = mapped_column(Text, nullable=True)
    analyzed_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)

    dataset = relationship("Dataset", back_populates="analysis")
