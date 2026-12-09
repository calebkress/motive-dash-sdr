import datetime
import json
import os
import shutil
import uuid
from pathlib import Path
from typing import Any, Dict, List, Optional

PERSONAL_FILE = Path(__file__).resolve().parent.parent / "data" / "personal.json"

DEFAULT_PERSONAL_DATA: Dict[str, Any] = {
    "rep_name": "Caleb Kress",
    "monthly_quota": 10,
    "daily_logs": [],
    "meetings": [],
}


def load_personal() -> Dict[str, Any]:
    PERSONAL_FILE.parent.mkdir(parents=True, exist_ok=True)
    if not PERSONAL_FILE.exists():
        save_personal(DEFAULT_PERSONAL_DATA)
        return DEFAULT_PERSONAL_DATA
    return json.loads(PERSONAL_FILE.read_text(encoding="utf-8"))


def save_personal(data: Dict[str, Any]) -> None:
    PERSONAL_FILE.parent.mkdir(parents=True, exist_ok=True)
    if PERSONAL_FILE.exists():
        shutil.copy2(PERSONAL_FILE, PERSONAL_FILE.with_suffix(".json.bak"))
    tmp_file = PERSONAL_FILE.with_suffix(".json.tmp")
    tmp_file.write_text(json.dumps(data, indent=2), encoding="utf-8")
    os.replace(tmp_file, PERSONAL_FILE)


def compute_personal_analytics(
    personal_data: Dict[str, Any],
    team_medians: Dict[str, float],
    remaining_bdays: int,
) -> Dict[str, Any]:
    today = datetime.date.today()
    cur_ym = today.strftime("%Y-%m")

    logs = sorted(personal_data.get("daily_logs", []), key=lambda x: x.get("date", ""))
    meetings = sorted(personal_data.get("meetings", []), key=lambda x: x.get("meeting_date", ""))
    quota = personal_data.get("monthly_quota", 10)

    mtd_logs = [l for l in logs if l.get("date", "").startswith(cur_ym)]

    total_dials = sum(int(l.get("dials", 0)) for l in mtd_logs)
    total_connects = sum(int(l.get("connects", 0)) for l in mtd_logs)
    total_booked = sum(int(l.get("booked", 0)) for l in mtd_logs)
    total_held = sum(int(l.get("held", 0)) for l in mtd_logs)
    total_no_shows = sum(int(l.get("no_shows", 0)) for l in mtd_logs)
    total_prospects = sum(int(l.get("prospects", 0)) for l in mtd_logs)

    active_days = len(mtd_logs)
    avg_dials_day = round(total_dials / active_days, 1) if active_days > 0 else 0.0
    avg_connects_day = round(total_connects / active_days, 1) if active_days > 0 else 0.0
    calls_per_prospect = round(total_dials / total_prospects, 1) if total_prospects > 0 else 0.0

    connect_rate = round((total_connects / total_dials) * 100.0, 1) if total_dials > 0 else 0.0
    conv_rate = round((total_booked / total_connects) * 100.0, 1) if total_connects > 0 else 0.0

    completed_outcomes = total_held + total_no_shows
    held_rate = round((total_held / completed_outcomes) * 100.0, 1) if completed_outcomes > 0 else 0.0
    p100_held = round((total_held / total_dials) * 100.0, 2) if total_dials > 0 else 0.0

    # Daily progression series for Plotly chart and log table
    daily_series = []
    cum_held = 0
    for l in mtd_logs:
        d = int(l.get("dials", 0))
        c = int(l.get("connects", 0))
        b = int(l.get("booked", 0))
        h = int(l.get("held", 0))
        ns = int(l.get("no_shows", 0))
        cum_held += h
        daily_series.append({
            "date": l.get("date", ""),
            "dials": d,
            "connects": c,
            "booked": b,
            "held": h,
            "no_shows": ns,
            "cum_held": cum_held,
            "connect_rate": round((c / d) * 100.0, 1) if d > 0 else 0.0,
            "conv_rate": round((b / c) * 100.0, 1) if c > 0 else 0.0,
            "show_rate": round((h / (h + ns)) * 100.0, 1) if (h + ns) > 0 else None,
            "notes": l.get("notes", ""),
        })

    # Enrich meetings with risk scoring & carry-over flags
    enriched_meetings = []
    upcoming_this_month = 0
    carry_over_next_month = 0
    at_risk_count = 0

    for m in meetings:
        m_date_str = m.get("meeting_date", "")
        status = m.get("status", "Scheduled")
        accepted = bool(m.get("invite_accepted", False))
        multi_threaded = bool(m.get("multi_threaded", False))
        confirmed_24h = bool(m.get("confirmed_24h", False))

        days_away: Optional[int] = None
        is_next_month = False
        if m_date_str:
            try:
                m_date = datetime.date.fromisoformat(m_date_str[:10])
                days_away = (m_date - today).days
                is_next_month = m_date.strftime("%Y-%m") > cur_ym
            except ValueError:
                pass

        is_upcoming = status in ("Scheduled", "Confirmed 24h", "Rescheduled")
        if is_upcoming:
            if is_next_month:
                carry_over_next_month += 1
            else:
                upcoming_this_month += 1

        # Risk detection for upcoming meetings
        risk_reasons = []
        if is_upcoming:
            if not accepted:
                risk_reasons.append("Invite Unaccepted")
            if not multi_threaded:
                risk_reasons.append("Single-Threaded")
            if days_away is not None and days_away <= 2 and not confirmed_24h:
                risk_reasons.append("Needs 24h Confirm")

        if is_upcoming and risk_reasons:
            at_risk_count += 1

        enriched_meetings.append({
            **m,
            "days_away": days_away,
            "is_next_month": is_next_month,
            "is_upcoming": is_upcoming,
            "risk_reasons": risk_reasons,
            "risk_level": "high" if (is_upcoming and days_away is not None and days_away <= 2 and risk_reasons) else ("medium" if risk_reasons else "low"),
        })

    gap_to_quota = max(0, quota - total_held)
    needed_dials_day = 0
    if gap_to_quota > 0 and remaining_bdays > 0:
        eff_conn = (connect_rate / 100.0) if connect_rate > 0 else (team_medians.get("connect_rate", 11.0) / 100.0)
        eff_conv = (conv_rate / 100.0) if conv_rate > 0 else (team_medians.get("conv_rate", 18.0) / 100.0)
        eff_held = (held_rate / 100.0) if held_rate > 0 else (team_medians.get("held_rate", 85.0) / 100.0)
        req_dials = gap_to_quota / max(0.001, eff_conn * eff_conv * eff_held)
        needed_dials_day = round(req_dials / remaining_bdays)

    return {
        "rep_name": personal_data.get("rep_name", "Caleb Kress"),
        "quota": quota,
        "summary": {
            "active_days": active_days,
            "total_dials": total_dials,
            "total_connects": total_connects,
            "total_booked": total_booked,
            "total_held": total_held,
            "total_no_shows": total_no_shows,
            "total_prospects": total_prospects,
            "avg_dials_day": avg_dials_day,
            "avg_connects_day": avg_connects_day,
            "calls_per_prospect": calls_per_prospect,
            "connect_rate": connect_rate,
            "conv_rate": conv_rate,
            "held_rate": held_rate,
            "p100_held": p100_held,
            "attainment": round((total_held / quota) * 100.0, 1) if quota > 0 else 0.0,
            "upcoming_this_month": upcoming_this_month,
            "carry_over_next_month": carry_over_next_month,
            "at_risk_count": at_risk_count,
            "needed_dials_day": needed_dials_day,
        },
        "daily_series": daily_series,
        "meetings": enriched_meetings,
    }


def upsert_daily_log(entry: Dict[str, Any]) -> None:
    data = load_personal()
    logs = data.get("daily_logs", [])
    date_str = entry["date"]
    existing_idx = next((i for i, l in enumerate(logs) if l.get("date") == date_str), None)
    clean_entry = {
        "date": date_str,
        "dials": int(entry.get("dials", 0)),
        "connects": int(entry.get("connects", 0)),
        "booked": int(entry.get("booked", 0)),
        "held": int(entry.get("held", 0)),
        "no_shows": int(entry.get("no_shows", 0)),
        "prospects": int(entry.get("prospects", 0)),
        "notes": str(entry.get("notes", "")).strip(),
    }
    if existing_idx is not None:
        logs[existing_idx] = clean_entry
    else:
        logs.append(clean_entry)
    data["daily_logs"] = logs
    save_personal(data)


def add_meeting(entry: Dict[str, Any]) -> None:
    data = load_personal()
    meetings = data.get("meetings", [])
    meetings.append({
        "id": f"mtg-{uuid.uuid4().hex[:8]}",
        "account": str(entry.get("account", "")).strip(),
        "fleet_size": str(entry.get("fleet_size", "")).strip(),
        "contact": str(entry.get("contact", "")).strip(),
        "title": str(entry.get("title", "")).strip(),
        "meeting_date": str(entry.get("meeting_date", "")).strip(),
        "status": str(entry.get("status", "Scheduled")).strip(),
        "invite_accepted": bool(entry.get("invite_accepted", False)),
        "multi_threaded": bool(entry.get("multi_threaded", False)),
        "confirmed_24h": bool(entry.get("confirmed_24h", False)),
        "notes": str(entry.get("notes", "")).strip(),
    })
    data["meetings"] = meetings
    save_personal(data)


def update_meeting(meeting_id: str, patch: Dict[str, Any]) -> bool:
    data = load_personal()
    for m in data.get("meetings", []):
        if m.get("id") == meeting_id:
            for k in ("status", "invite_accepted", "multi_threaded", "confirmed_24h", "meeting_date", "notes"):
                if k in patch and patch[k] is not None:
                    m[k] = patch[k]
            save_personal(data)
            return True
    return False


def delete_meeting(meeting_id: str) -> bool:
    data = load_personal()
    orig = data.get("meetings", [])
    updated = [m for m in orig if m.get("id") != meeting_id]
    if len(updated) == len(orig):
        return False
    data["meetings"] = updated
    save_personal(data)
    return True