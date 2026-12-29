import asyncio
from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import Depends, FastAPI, HTTPException
from fastapi.responses import FileResponse
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from .auth import current_user, router as auth_router
from .checker import is_public_url
from .database import Base, engine, get_db
from .models import Check, Incident, Monitor, User
from .scheduler import run_forever, save_check
from .schemas import CheckOut, MonitorCreate, MonitorOut

Base.metadata.create_all(engine)


@asynccontextmanager
async def lifespan(app: FastAPI):
    task = asyncio.create_task(run_forever())  # starts with the server
    yield
    task.cancel()


app = FastAPI(title="PulseWatch", lifespan=lifespan)
app.include_router(auth_router)


@app.get("/", include_in_schema=False)
def dashboard():
    return FileResponse(Path(__file__).parent / "static" / "index.html")


@app.get("/incidents")
def list_incidents(db: Session = Depends(get_db), user: User = Depends(current_user)):
    query = (
        select(Incident, Monitor.name)
        .join(Monitor, Monitor.id == Incident.monitor_id)
        .where(Monitor.owner_id == user.id)
        .order_by(Incident.id.desc())
        .limit(20)
    )
    return [
        {"name": name, "reason": i.reason, "started_at": i.started_at, "resolved_at": i.resolved_at}
        for i, name in db.execute(query)
    ]


def find_monitor(
    monitor_id: int, db: Session = Depends(get_db), user: User = Depends(current_user)
) -> Monitor:
    monitor = db.get(Monitor, monitor_id)
    if monitor is None or monitor.owner_id != user.id:
        raise HTTPException(404, "Monitor not found")
    return monitor


@app.post("/monitors", response_model=MonitorOut, status_code=201)
def create_monitor(
    data: MonitorCreate, db: Session = Depends(get_db), user: User = Depends(current_user)
):
    count = db.scalar(select(func.count()).where(Monitor.owner_id == user.id))
    if count >= 10:
        raise HTTPException(400, "Limit of 10 websites reached")
    url = str(data.url)
    if len(url) > 500 or not is_public_url(url):
        raise HTTPException(400, "Enter a public website address")
    monitor = Monitor(
        name=data.name, url=url, owner_id=user.id, interval_minutes=data.interval_minutes
    )
    db.add(monitor)
    db.commit()
    return monitor


@app.get("/monitors", response_model=list[MonitorOut])
def list_monitors(db: Session = Depends(get_db), user: User = Depends(current_user)):
    query = select(Monitor).where(Monitor.owner_id == user.id).order_by(Monitor.id)
    return db.scalars(query).all()


@app.post("/monitors/{monitor_id}/check", response_model=CheckOut)
def run_check(monitor: Monitor = Depends(find_monitor), db: Session = Depends(get_db)):
    return save_check(db, monitor)


@app.get("/monitors/{monitor_id}/report")
def report(monitor: Monitor = Depends(find_monitor), db: Session = Depends(get_db)):
    mine = Check.monitor_id == monitor.id
    total = db.scalar(select(func.count()).where(mine))
    up = db.scalar(select(func.count()).where(mine, Check.is_up))
    average = db.scalar(select(func.avg(Check.response_ms)).where(mine))
    recent = db.scalars(select(Check).where(mine).order_by(Check.id.desc()).limit(10)).all()
    return {
        "total_checks": total,
        "uptime_percent": round(up * 100 / total, 2) if total else None,
        "average_ms": round(average) if average is not None else None,
        "recent": [CheckOut.model_validate(c) for c in recent],
    }


@app.delete("/monitors/{monitor_id}", status_code=204)
def delete_monitor(monitor: Monitor = Depends(find_monitor), db: Session = Depends(get_db)):
    db.delete(monitor)
    db.commit()
