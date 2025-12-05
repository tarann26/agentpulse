from datetime import datetime
from typing import List, Optional
from dataclasses import dataclass, field


try:
    from sqlalchemy import String, DateTime, Float, JSON, ForeignKey, func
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
        parent_span_id: Mapped[Optional[str]] = mapped_column(String, nullable=True)
        operation_name: Mapped[str] = mapped_column(String, nullable=False)
        service_name: Mapped[str] = mapped_column(String, nullable=False)
        start_time: Mapped[datetime] = mapped_column(DateTime, nullable=False)
        end_time: Mapped[datetime] = mapped_column(DateTime, nullable=False)
        duration_ms: Mapped[float] = mapped_column(Float, nullable=False)
        status: Mapped[str] = mapped_column(String, nullable=False, default="ok")
        attributes: Mapped[Optional[dict]] = mapped_column(JSON, nullable=True)
        created_at: Mapped[datetime] = mapped_column(DateTime, server_default=func.now())
        trace: Mapped["Trace"] = relationship("Trace", back_populates="spans")
        children: Mapped[List["Span"]] = relationship("Span", back_populates="parent")
        parent: Mapped[Optional["Span"]] = relationship("Span", remote_side=[id], back_populates="children")

except ImportError:
    # Fallback: dataclass-based models when SQLAlchemy is not installed
    class Base:
        pass

    @dataclass
    class Trace:
        id: str
        service_name: str
        start_time: datetime
        end_time: Optional[datetime] = None
        status: str = "ok"
        created_at: datetime = field(default_factory=datetime.utcnow)
        spans: List = field(default_factory=list)

    @dataclass
    class Span:
        id: str
        trace_id: str
        operation_name: str
        service_name: str
        start_time: datetime
        end_time: datetime
        duration_ms: float
        parent_span_id: Optional[str] = None
        status: str = "ok"
        attributes: Optional[dict] = None
        created_at: datetime = field(default_factory=datetime.utcnow)
        children: List = field(default_factory=list)
