# Motive ENT SDR Command Center

A local-first FastAPI + Plotly dashboard for analyzing Enterprise SDR funnel performance, territory saturation, live nationwide calling windows, and quota pacing—with zero external API calls or database setup.

## Features

- **Live Nationwide Fleet Dial Windows (Austin CST Base):** Real-time ET, CT, MT, and PT clocks highlighting optimal call blocks for **Fleet/Maintenance** (`7:00–8:45 AM` & `3:30–5:15 PM` local) and **Safety/Finance Execs** (`9:15–11:45 AM` local).
- **Effort vs. Efficiency Quadrant:** Plots `Outbound Calls` against `Meetings Held` (bubble size = `Meetings Held %`) split by team medians to separate high-efficiency snipers from volume/show-rate leaks.
- **Stage Conversion & Normalized Yield Charts:** Side-by-side comparison of `Connect %`, `Conversion %`, and `Held %`, plus volume-normalized **Held Meetings per 100 Dials**.
- **Dual Ramp & Quota Simulators:**
  - **Forward Meeting Projector:** Adjust call volume and funnel conversion sliders to project held meetings, quota attainment, and live leaderboard rank.
  - **Reverse Quota & Pace Calculator:** Set a target held-meeting goal to calculate the exact daily dials, daily right-person connects, and weekly bookings required based on business days in the month.
- **Funnel Bottleneck Diagnostics & Territory Saturation:**
  - **Calls / Prospect (`x`):** Measures multi-touch persistence vs. list-churning (`4.0x+` highlighted).
  - **+Held at Median:** Counterfactual calculation showing how many additional held meetings a rep would unlock by bringing their weakest funnel stage up to the team median.
- **Split-Table Clipboard Ingestion:** Paste full TSV/CSV leaderboard exports—or stitch two horizontal-scroll panes together automatically—persisted locally in `data/snapshots.json`.

## Project Structure

```text
motive-dash-sdr/
├── app/
│   ├── main.py          # FastAPI routes (GET /, POST /api/ingest, POST /api/simulate)
│   ├── parser.py        # Fuzzy TSV/CSV paste parser + split-table stitcher
│   ├── analytics.py     # Medians, counterfactual leaks, business-day pacing & seed data
│   └── templates/
│       └── index.html   # Tailwind CSS + Plotly.js dashboard UI & client-side simulators
├── data/
│   └── snapshots.json   # Local JSON snapshot store (auto-seeded if missing)
├── requirements.txt
└── README.md