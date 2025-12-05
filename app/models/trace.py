from datetime import datetime
from typing import Optional, List

from sqlalchemy import String, DateTime, Float, ForeignKey, JSON, func
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column, relationship


class Base(DeclarativeBase):
    pass


class Trace(Base):
    __tablename__ = "traces"

    id: Mapped[str] = mapped_column(String, primary_key=True)
    service_name: Mapped[str] = mapped_column(String, nullable=False)
    start_time: Mapped[datetime] = mapped_column(DateTime, nullable=False)
    end_time: Mapped[Optional[datetime]] = mapped_column(DateTime, nullable=True)
    status: Mapped[str] = mapped_column(String, nullable=False, default="ok")
    created_at: Mapped[datetime] = mapped_column(DateTime, server_default=func.now())

    spans: Mapped[List["Span"]] = relationship("Span", back_populates="trace")


class Span(Base):
    __tablename__ = "spans"

    id: Mapped[str] = mapped_column(String, primary_key=True)
    trace_id: Mapped[str] = mapped_column(String, ForeignKey("traces.id"), nullable=False)
    parent_span_id: Mapped[Optional[str]] = mapped_column(
        String, ForeignKey("spans.id"), nullable=True
    )
    operation_name: Mapped[str] = mapped_column(String, nullable=False)
    service_name: Mapped[str] = mapped_column(String, nullable=False)
    start_time: Mapped[datetime] = mapped_column(DateTime, nullable=False)
    end_time: Mapped[datetime] = mapped_column(DateTime, nullable=False)
    duration_ms: Mapped[float] = mapped_column(Float, nullable=False)
    status: Mapped[str] = mapped_column(String, nullable=False, default="ok")
    attributes: Mapped[Optional[dict]] = mapped_column(JSON, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, server_default=func.now())

    trace: Mapped["Trace"] = relationship("Trace", back_populates="spans")
    children: Mapped[List["Span"]] = relationship(
        "Span",
        foreign_keys="[Span.parent_span_id]",
        back_populates="parent",
    )
    parent: Mapped[Optional["Span"]] = relationship(
        "Span",
        foreign_keys="[Span.parent_span_id]",
        remote_side="Span.id",
        back_populates="children",
    )
