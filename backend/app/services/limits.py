"""Effective limits and the daily API-spend ledger."""

from __future__ import annotations

from datetime import datetime, timezone

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from backend.app.config import Limits
from backend.app.db import utcnow
from backend.app.models import AppSetting, SpendLedger


def effective_limits(session: Session, defaults: Limits) -> Limits:
    row = session.get(AppSetting, "limits")
    merged = defaults.model_dump()
    if row and isinstance(row.value, dict):
        merged.update(row.value)
    return Limits.model_validate(merged)


def save_limits(session: Session, limits: Limits) -> Limits:
    row = session.get(AppSetting, "limits")
    payload = limits.model_dump()
    if row is None:
        session.add(AppSetting(key="limits", value=payload))
    else:
        row.value = payload
    session.commit()
    return limits


def spent_today(session: Session, now: datetime | None = None) -> float:
    moment = now or utcnow()
    if moment.tzinfo is None:
        moment = moment.replace(tzinfo=timezone.utc)
    start = moment.astimezone(timezone.utc).replace(hour=0, minute=0, second=0, microsecond=0)
    total = session.scalar(select(func.coalesce(func.sum(SpendLedger.amount_usd), 0.0)).where(SpendLedger.created_at >= start))
    return float(total or 0.0)


def record_spend(session: Session, job_id: str, amount: float) -> None:
    if amount <= 0:
        return
    session.add(SpendLedger(job_id=job_id, amount_usd=amount, created_at=utcnow()))
    session.commit()
