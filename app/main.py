import datetime
import re
from pathlib import Path
from typing import Optional

from fastapi import FastAPI, HTTPException, Request
from fastapi.responses import HTMLResponse
from fastapi.templating import Jinja2Templates
from pydantic import BaseModel

from app.analytics import (
    compute_dashboard_analytics,
    load_snapshots,
    save_snapshots,
    simulate_rep,
)
from app.parser import parse_leaderboard_paste
from app.personal import (
    add_meeting,
    compute_personal_analytics,
    delete_meeting,
    load_personal,
    update_meeting,
    upsert_daily_log,
)

BASE_DIR = Path(__file__).resolve().parent
templates = Jinja2Templates(directory=str(BASE_DIR / "templates"))

app = FastAPI(title="Motive ENT SDR Command Center")


class IngestRequest(BaseModel):
    label: str
    period_date: Optional[str] = None
    quota: int = 10
    raw_left: str
    raw_right: Optional[str] = None


class SimulateRequest(BaseModel):
    snapshot_id: str
    monthly_calls: int
    connect_rate: float
    conv_rate: float
    held_rate: float


class DailyLogRequest(BaseModel):
    date: str
    dials: int = 0
    connects: int = 0
    booked: int = 0
    held: int = 0
    no_shows: int = 0
    prospects: int = 0
    notes: str = ""


class MeetingCreateRequest(BaseModel):
    account: str
    fleet_size: str = ""
    contact: str
    title: str = ""
    meeting_date: str
    status: str = "Scheduled"
    invite_accepted: bool = False
    multi_threaded: bool = False
    confirmed_24h: bool = False
    notes: str = ""


class MeetingPatchRequest(BaseModel):
    status: Optional[str] = None
    invite_accepted: Optional[bool] = None
    multi_threaded: Optional[bool] = None
    confirmed_24h: Optional[bool] = None
    meeting_date: Optional[str] = None
    notes: Optional[str] = None


@app.get("/", response_class=HTMLResponse)
async def dashboard(request: Request, snapshot_id: Optional[str] = None, view: str = "team"):
    snapshots = load_snapshots()
    active = next((s for s in snapshots if s["id"] == snapshot_id), snapshots[0])
    analytics = compute_dashboard_analytics(active)

    personal_raw = load_personal()
    personal_analytics = compute_personal_analytics(
        personal_data=personal_raw,
        team_medians=analytics["medians"],
        remaining_bdays=analytics["calendar"]["remaining_bdays"],
    )

    return templates.TemplateResponse(
        "index.html",
        {
            "request": request,
            "snapshots": snapshots,
            "active_id": active["id"],
            "active_view": view if view in ("team", "personal") else "team",
            "analytics": analytics,
            "personal": personal_analytics,
        },
    )


@app.post("/api/ingest")
async def ingest_snapshot(payload: IngestRequest):
    try:
        reps = parse_leaderboard_paste(payload.raw_left, payload.raw_right)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc))

    slug = re.sub(r"[^a-z0-9]+", "-", payload.label.lower()).strip("-") or "snapshot"
    snapshots = load_snapshots()
    existing_ids = {s["id"] for s in snapshots}
    final_id = slug
    counter = 2
    while final_id in existing_ids:
        final_id = f"{slug}-{counter}"
        counter += 1

    period_date = (payload.period_date or "").strip() or datetime.date.today().isoformat()

    new_snap = {
        "id": final_id,
        "label": payload.label.strip(),
        "period_date": period_date,
        "quota": payload.quota,
        "reps": reps,
    }
    snapshots.insert(0, new_snap)
    save_snapshots(snapshots)
    return {"id": final_id}


@app.delete("/api/snapshots/{snapshot_id}")
async def remove_snapshot(snapshot_id: str):
    snapshots = load_snapshots()
    if len(snapshots) <= 1:
        raise HTTPException(status_code=400, detail="Cannot delete the last remaining snapshot.")
    updated = [s for s in snapshots if s["id"] != snapshot_id]
    if len(updated) == len(snapshots):
        raise HTTPException(status_code=404, detail="Snapshot not found.")
    save_snapshots(updated)
    return {"ok": True}


@app.post("/api/simulate")
async def run_simulation(payload: SimulateRequest):
    snapshots = load_snapshots()
    active = next((s for s in snapshots if s["id"] == payload.snapshot_id), snapshots[0])
    return simulate_rep(
        snapshot=active,
        monthly_calls=payload.monthly_calls,
        connect_rate=payload.connect_rate,
        conv_rate=payload.conv_rate,
        held_rate=payload.held_rate,
    )


@app.post("/api/personal/log")
async def save_daily_log(payload: DailyLogRequest):
    upsert_daily_log(payload.dict())
    return {"ok": True}


@app.post("/api/personal/meetings")
async def create_personal_meeting(payload: MeetingCreateRequest):
    add_meeting(payload.dict())
    return {"ok": True}


@app.patch("/api/personal/meetings/{meeting_id}")
async def patch_personal_meeting(meeting_id: str, payload: MeetingPatchRequest):
    ok = update_meeting(meeting_id, payload.dict(exclude_unset=True))
    if not ok:
        raise HTTPException(status_code=404, detail="Meeting not found.")
    return {"ok": True}


@app.delete("/api/personal/meetings/{meeting_id}")
async def remove_personal_meeting(meeting_id: str):
    ok = delete_meeting(meeting_id)
    if not ok:
        raise HTTPException(status_code=404, detail="Meeting not found.")
    return {"ok": True}