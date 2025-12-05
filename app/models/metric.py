from datetime import datetime
from typing import Optional
from dataclasses import dataclass, field


try:
    from sqlalchemy import String, DateTime, Float, Integer, func
    from sqlalchemy.orm import Mapped, mapped_column
    from app.models.trace import Base

    class MetricRollup(Base):
        __tablename__ = "metric_rollups"
        id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
        service_name: Mapped[str] = mapped_column(String, nullable=False)
        window_size: Mapped[str] = mapped_column(String, nullable=False)
        window_start: Mapped[datetime] = mapped_column(DateTime, nullable=False)
        window_end: Mapped[datetime] = mapped_column(DateTime, nullable=False)
        p50_latency_ms: Mapped[float] = mapped_column(Float, nullable=False, default=0.0)
        p95_latency_ms: Mapped[float] = mapped_column(Float, nullable=False, default=0.0)
        p99_latency_ms: Mapped[float] = mapped_column(Float, nullable=False, default=0.0)
        error_rate: Mapped[float] = mapped_column(Float, nullable=False, default=0.0)
        throughput: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
        created_at: Mapped[datetime] = mapped_column(DateTime, server_default=func.now())

except ImportError:
    @dataclass
    class MetricRollup:
        service_name: str
        window_size: str
        window_start: datetime
        window_end: datetime
        p50_latency_ms: float = 0.0
        p95_latency_ms: float = 0.0
        p99_latency_ms: float = 0.0
        error_rate: float = 0.0
        throughput: int = 0
        id: int = 0
        created_at: datetime = field(default_factory=datetime.utcnow)
