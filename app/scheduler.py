import asyncio
import logging
from datetime import timedelta

from sqlalchemy import select
from sqlalchemy.orm import Session

from .checker import check_url
from .database import SessionLocal
from .models import Check, Incident, Monitor, now

log = logging.getLogger("uvicorn.error")


def save_check(db: Session, monitor: Monitor) -> Check:
    check = Check(monitor_id=monitor.id, **check_url(monitor.url))
    monitor.last_checked_at = now()
    db.add(check)
    db.flush()
    update_incident(db, monitor, check)
    db.commit()
    return check


def update_incident(db: Session, monitor: Monitor, check: Check) -> None:
    """Open an incident after 2 failures in a row; close it on recovery."""
    open_incident = db.scalar(
        select(Incident).where(Incident.monitor_id == monitor.id, Incident.resolved_at.is_(None))
    )
    if check.is_up:
        if open_incident:
            open_incident.resolved_at = now()
            log.info("RECOVERED: %s", monitor.name)
        return
    last_two = db.scalars(
        select(Check).where(Check.monitor_id == monitor.id).order_by(Check.id.desc()).limit(2)
    ).all()
    if not open_incident and len(last_two) == 2 and not any(c.is_up for c in last_two):
        reason = check.error or f"HTTP {check.status_code}"
        db.add(Incident(monitor_id=monitor.id, reason=reason))
        log.warning("ALERT: %s is down (%s)", monitor.name, reason)


def run_due_checks() -> None:
    with SessionLocal() as db:
        for monitor in db.scalars(select(Monitor)).all():
            wait = timedelta(minutes=monitor.interval_minutes)
            if monitor.last_checked_at is None or now() - monitor.last_checked_at >= wait:
                check = save_check(db, monitor)
                log.info("Checked %s: %s", monitor.name, "UP" if check.is_up else "DOWN")


async def run_forever() -> None:
    while True:
        try:
            await asyncio.to_thread(run_due_checks)  # keeps the API responsive
        except Exception:
            log.exception("Scheduled check failed")
        await asyncio.sleep(30)
