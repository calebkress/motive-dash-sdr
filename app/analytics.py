import json
import statistics
from pathlib import Path
from typing import Any

DATA_FILE = Path(__file__).resolve().parent.parent / "data" / "snapshots.json"

SEED_SNAPSHOTS = [
    {
        "id": "nov-full",
        "label": "November (Full Month)",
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


def load_snapshots() -> list[dict[str, Any]]:
    DATA_FILE.parent.mkdir(parents=True, exist_ok=True)
    if not DATA_FILE.exists():
        save_snapshots(SEED_SNAPSHOTS)
        return SEED_SNAPSHOTS
    return json.loads(DATA_FILE.read_text(encoding="utf-8"))


def save_snapshots(snapshots: list[dict[str, Any]]) -> None:
    DATA_FILE.parent.mkdir(parents=True, exist_ok=True)
    DATA_FILE.write_text(json.dumps(snapshots, indent=2), encoding="utf-8")


def compute_dashboard_analytics(snapshot: dict[str, Any]) -> dict[str, Any]:
    reps = snapshot["reps"]
    quota = snapshot.get("quota", 10)

    calls_list = [r["calls"] for r in reps]
    held_list = [r["held"] for r in reps]
    conn_list = [r["connect_rate"] for r in reps]
    conv_list = [r["conv_rate"] for r in reps]
    show_list = [r["held_rate"] for r in reps]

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
        "prospects": round(statistics.mean([r["prospects"] for r in reps]), 1),
    }

    enriched_reps = []
    for r in reps:
        est_connects = round(r["calls"] * (r["connect_rate"] / 100.0), 1)
        dials_per_held = round(r["calls"] / r["held"], 1) if r["held"] > 0 else 0.0
        attainment = round((r["held"] / quota) * 100.0, 1) if quota > 0 else 0.0

        # Identify primary leak vs team median
        deltas = {
            "Connect Rate (Data/Timing)": r["connect_rate"] - medians["connect_rate"],
            "Conversion Rate (Pitch)": r["conv_rate"] - medians["conv_rate"],
            "Held Rate (Show Defense)": r["held_rate"] - medians["held_rate"],
        }
        worst_stage = min(deltas, key=deltas.get)
        if deltas[worst_stage] >= -1.0 and r["held"] >= quota:
            diagnosis = "Balanced / Quota Hit"
        else:
            diagnosis = f"Leak: {worst_stage}"

        # Per 100 dials normalized funnel
        per_100_connects = round(r["connect_rate"], 1)
        per_100_booked = round(per_100_connects * (r["conv_rate"] / 100.0), 2)
        per_100_held = round(per_100_booked * (r["held_rate"] / 100.0), 2)

        enriched_reps.append({
            **r,
            "est_connects": est_connects,
            "dials_per_held": dials_per_held,
            "attainment": attainment,
            "diagnosis": diagnosis,
            "per_100": {
                "dials": 100,
                "connects": per_100_connects,
                "booked": per_100_booked,
                "held": per_100_held,
            },
        })

    return {
        "snapshot": snapshot,
        "medians": medians,
        "averages": averages,
        "reps": enriched_reps,
    }


def simulate_rep(
    snapshot: dict[str, Any],
    monthly_calls: int,
    connect_rate: float,
    conv_rate: float,
    held_rate: float,
) -> dict[str, Any]:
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