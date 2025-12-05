from datetime import datetime
from typing import List, Optional
from dataclasses import dataclass, field


try:
    from sqlalchemy import String, DateTime, Float, Integer, Boolean, ForeignKey, func
    from sqlalchemy.orm import Mapped, mapped_column, relationship
    from app.models.trace import Base

    class SLARule(Base):
        __tablename__ = "sla_rules"
        id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
        name: Mapped[str] = mapped_column(String, unique=True, nullable=False)
        service_name: Mapped[str] = mapped_column(String, nullable=False)
        metric_name: Mapped[str] = mapped_column(String, nullable=False)
        operator: Mapped[str] = mapped_column(String, nullable=False)
        threshold: Mapped[float] = mapped_column(Float, nullable=False)
        window_size: Mapped[str] = mapped_column(String, nullable=False)
        webhook_url: Mapped[Optional[str]] = mapped_column(String, nullable=True)
        is_active: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)
        created_at: Mapped[datetime] = mapped_column(DateTime, server_default=func.now())
        violations: Mapped[List["SLAViolation"]] = relationship(
            "SLAViolation", back_populates="rule"
        )

    class SLAViolation(Base):
        __tablename__ = "sla_violations"
        id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
        rule_id: Mapped[int] = mapped_column(
            Integer, ForeignKey("sla_rules.id"), nullable=False
        )
        observed_value: Mapped[float] = mapped_column(Float, nullable=False)
        threshold: Mapped[float] = mapped_column(Float, nullable=False)
        window_start: Mapped[datetime] = mapped_column(DateTime, nullable=False)
        window_end: Mapped[datetime] = mapped_column(DateTime, nullable=False)
        webhook_dispatched: Mapped[bool] = mapped_column(
            Boolean, nullable=False, default=False
        )
        webhook_response_code: Mapped[Optional[int]] = mapped_column(Integer, nullable=True)
        deduplicated: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
        detected_at: Mapped[datetime] = mapped_column(DateTime, server_default=func.now())
        rule: Mapped["SLARule"] = relationship("SLARule", back_populates="violations")

except ImportError:
    @dataclass
    class SLARule:
        name: str
        service_name: str
        metric_name: str
        operator: str
        threshold: float
        window_size: str
        webhook_url: Optional[str] = None
        is_active: bool = True
        id: int = 0
        created_at: datetime = field(default_factory=datetime.utcnow)
        violations: List = field(default_factory=list)

    @dataclass
    class SLAViolation:
        rule_id: int
        observed_value: float
        threshold: float
        window_start: datetime
        window_end: datetime
        webhook_dispatched: bool = False
        webhook_response_code: Optional[int] = None
        deduplicated: bool = False
        id: int = 0
        detected_at: datetime = field(default_factory=datetime.utcnow)
        rule: Optional[object] = None
