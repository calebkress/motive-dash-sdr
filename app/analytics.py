import calendar
import datetime
import json
import os
import shutil
import statistics
from pathlib import Path
from typing import Any, Dict, List

DATA_FILE = Path(__file__).resolve().parent.parent / "data" / "snapshots.json"

SEED_SNAPSHOTS = [
    {
        "id": "nov-full",
        "label": "November (Full Month)",
        "period_date": "2026-11-30",
        "quota": 10,
        "reps": [
            {"name": "Benjamin Brittan", "team": "ENT SDR", "booked": 12, "conv_rate": 18.0, "held": 14, "held_rate": 88.0, "calls": 790, "connect_rate": 11.0, "prospects": 238},
            {"name": "Sydney Lasher", "team": "ENT SDR", "booked": 13, "conv_rate": 17.0, "held": 13, "held_rate": 68.0, "calls": 737, "connect_rate": 12.0, "prospects": 246},
            {"name": "Elle Kirby", "team": "ENT SDR", "booked": 13, "conv_rate": 27.0, "held": 11, "held_rate": 92.0, "calls": 521, "connect_rate": 7.0, "prospects": 216},
            {"name": "Ayo Damolekun", "team": "ENT SDR", "booked": 11, "conv_rate": 10.0, "held": 10, "held_rate": 100.0, "calls": 612, "connect_rate": 13.0, "prospects": 116},
            {"name": "Mason Scott", "team": "ENT SDR", "booked": 15, "conv_rate": 27.0, "held": 9, "held_rate": 69.0, "calls": 752, "connect_rate": 7.0, "prospects": 150},
            {"name": "Yusuf Sterling", "team": "ENT SDR", "booked": 11, "conv_rate": 12.0, "held": 9, "held_rate": 82.0, "calls": 629, "connect_rate": 12.0, "prospects": 218},
            {"name": "Jack Davin", "team": "ENT SDR", "booked": 7, "conv_rate": 14.0, "held": 8, "held_rate": 80.0, "calls": 738, "connect_rate": 6.0, "prospects": 156},
        ],
    }
]


def load_snapshots() -> List[Dict[str, Any]]:
    DATA_FILE.parent.mkdir(parents=True, exist_ok=True)
    if not DATA_FILE.exists():
        save_snapshots(SEED_SNAPSHOTS)
        return SEED_SNAPSHOTS
    snapshots = json.loads(DATA_FILE.read_text(encoding="utf-8"))
    # Sort chronologically newest-first when period_date is present, preserving existing order otherwise
    return sorted(
        snapshots,
        key=lambda s: s.get("period_date", ""),
        reverse=True,
    ) if any(s.get("period_date") for s in snapshots) else snapshots


def save_snapshots(snapshots: List[Dict[str, Any]]) -> None:
    DATA_FILE.parent.mkdir(parents=True, exist_ok=True)
    if DATA_FILE.exists():
        shutil.copy2(DATA_FILE, DATA_FILE.with_suffix(".json.bak"))
    tmp_file = DATA_FILE.with_suffix(".json.tmp")
    tmp_file.write_text(json.dumps(snapshots, indent=2), encoding="utf-8")
    os.replace(tmp_file, DATA_FILE)


def _business_day_stats() -> Dict[str, Any]:
    today = datetime.date.today()
    _, last_day = calendar.monthrange(today.year, today.month)
    total_bdays = 0
    remaining_bdays = 0
    for day in range(1, last_day + 1):
        d = datetime.date(today.year, today.month, day)
        if d.weekday() < 5:
            total_bdays += 1
            if d >= today:
                remaining_bdays += 1
    return {
        "month_name": today.strftime("%B %Y"),
        "today_iso": today.isoformat(),
        "total_bdays": total_bdays,
        "remaining_bdays": max(1, remaining_bdays),
        "elapsed_bdays": max(0, total_bdays - remaining_bdays),
    }


def compute_dashboard_analytics(snapshot: Dict[str, Any]) -> Dict[str, Any]:
    reps = snapshot["reps"]
    quota = snapshot.get("quota", 10)

    calls_list = [r["calls"] for r in reps]
    held_list = [r["held"] for r in reps]
    conn_list = [r["connect_rate"] for r in reps if r["connect_rate"] > 0] or [0.0]
    conv_list = [r["conv_rate"] for r in reps if r["conv_rate"] > 0] or [0.0]
    show_list = [r["held_rate"] for r in reps if r["held_rate"] > 0] or [0.0]

    medians = {
        "calls": round(statistics.median(calls_list), 1),
        "held": round(statistics.median(held_list), 1),
        "connect_rate": round(statistics.median(conn_list), 1),
        "conv_rate": round(statistics.median(conv_list), 1),
        "held_rate": round(statistics.median(show_list), 1),
    }

    averages = {
        "calls": round(statistics.mean(calls_list), 1),
        "booked": round(statistics.mean([r["booked"] for r in reps]), 1),
        "held": round(statistics.mean(held_list), 1),
        "connect_rate": round(statistics.mean(conn_list), 1),
        "conv_rate": round(statistics.mean(conv_list), 1),
        "held_rate": round(statistics.mean(show_list), 1),
        "prospects": round(statistics.mean([r["prospects"] for r in reps if r["prospects"] > 0] or [0]), 1),
    }

    enriched_reps = []
    for r in reps:
        est_connects = round(r["calls"] * (r["connect_rate"] / 100.0), 1)
        dials_per_held = round(r["calls"] / r["held"], 1) if r["held"] > 0 else 0.0
        calls_per_prospect = round(r["calls"] / r["prospects"], 1) if r["prospects"] > 0 else 0.0
        attainment = round((r["held"] / quota) * 100.0, 1) if quota > 0 else 0.0

        p100_connects = round(r["connect_rate"], 1)
        p100_booked = round(p100_connects * (r["conv_rate"] / 100.0), 2)
        p100_held = round((r["held"] / r["calls"]) * 100.0, 2) if r["calls"] > 0 else 0.0

        deltas = {
            "Connect": r["connect_rate"] - medians["connect_rate"],
            "Conv": r["conv_rate"] - medians["conv_rate"],
            "Held": r["held_rate"] - medians["held_rate"],
        }
        worst_stage = min(deltas, key=deltas.get)

        c_rate = max(r["connect_rate"], medians["connect_rate"]) if worst_stage == "Connect" else r["connect_rate"]
        v_rate = max(r["conv_rate"], medians["conv_rate"]) if worst_stage == "Conv" else r["conv_rate"]
        h_rate = max(r["held_rate"], medians["held_rate"]) if worst_stage == "Held" else r["held_rate"]

        if worst_stage == "Held" and r["booked"] > 0:
            counterfactual_held = r["booked"] * (h_rate / 100.0)
        else:
            counterfactual_held = r["calls"] * (c_rate / 100.0) * (v_rate / 100.0) * (h_rate / 100.0)

        missed_held = max(0.0, round(counterfactual_held - r["held"], 1))

        stage_labels = {
            "Connect": "Connect Leak (Data/Timing)",
            "Conv": "Pitch Leak (Conv %)",
            "Held": "Show Leak (Held %)",
        }

        if (deltas[worst_stage] >= -1.0 or missed_held == 0.0) and r["held"] >= quota:
            diagnosis = "Balanced / Quota Hit"
            missed_held = 0.0
        else:
            diagnosis = stage_labels[worst_stage]

        enriched_reps.append({
            **r,
            "est_connects": est_connects,
            "dials_per_held": dials_per_held,
            "calls_per_prospect": calls_per_prospect,
            "attainment": attainment,
            "diagnosis": diagnosis,
            "missed_held": missed_held,
            "worst_stage": worst_stage,
            "p100_connects": p100_connects,
            "p100_booked": p100_booked,
            "p100_held": p100_held,
        })

    return {
        "snapshot": snapshot,
        "medians": medians,
        "averages": averages,
        "calendar": _business_day_stats(),
        "reps": enriched_reps,
    }


def simulate_rep(
    snapshot: Dict[str, Any],
    monthly_calls: int,
    connect_rate: float,
    conv_rate: float,
    held_rate: float,
) -> Dict[str, Any]:
    quota = snapshot.get("quota", 10)
    est_connects = monthly_calls * (connect_rate / 100.0)
    est_booked = est_connects * (conv_rate / 100.0)
    est_held = est_booked * (held_rate / 100.0)

    all_held = sorted([r["held"] for r in snapshot["reps"]] + [est_held], reverse=True)
    projected_rank = all_held.index(est_held) + 1

    return {
        "monthly_calls": monthly_calls,
        "est_connects": round(est_connects, 1),
        "est_booked": round(est_booked, 1),
        "est_held": round(est_held, 1),
        "attainment_pct": round((est_held / quota) * 100.0, 1) if quota else 0.0,
        "projected_rank": projected_rank,
        "total_reps": len(snapshot["reps"]) + 1,
    }