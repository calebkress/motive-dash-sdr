import csv
import io
import re
from typing import Any, Dict, List, Optional


HEADER_ALIASES = {
    "name": ["name", "rep", "sdr"],
    "team": ["team", "role", "segment"],
    "booked": ["cumulative meetings booked", "meetings booked", "booked"],
    "conv_rate": ["meeting conversion rate", "conversion rate", "conv rate"],
    "held": ["meetings held", "held"],
    "held_rate": ["meetings held rate", "held rate", "show rate"],
    "calls": ["outbound calls", "calls", "dials"],
    "connect_rate": ["correct connect rate", "connect rate", "connects"],
    "prospects": ["prospects added", "prospects", "added"],
}


def _clean_num(val: Any) -> float:
    if val is None:
        return 0.0
    s = str(val).strip().replace("%", "").replace(",", "")
    if not s:
        return 0.0
    try:
        return float(s)
    except ValueError:
        return 0.0


def _map_header(raw_header: str) -> Optional[str]:
    norm = re.sub(r"[^a-z0-9\s]", "", raw_header.lower()).strip()
    for canonical, aliases in HEADER_ALIASES.items():
        if norm in aliases:
            return canonical
    for canonical, aliases in HEADER_ALIASES.items():
        if any(alias in norm for alias in aliases):
            return canonical
    return None


def _parse_single_table(raw_text: str) -> List[Dict[str, Any]]:
    lines = [line for line in raw_text.strip().splitlines() if line.strip()]
    if len(lines) < 2:
        raise ValueError("Paste must include a header row and at least one data row.")

    delimiter = "\t" if "\t" in lines[0] else ","
    reader = csv.reader(io.StringIO("\n".join(lines)), delimiter=delimiter)
    rows = list(reader)

    raw_headers = rows[0]
    col_map: Dict[int, str] = {}
    for idx, h in enumerate(raw_headers):
        mapped = _map_header(h)
        if mapped:
            col_map[idx] = mapped

    parsed_rows: List[Dict[str, Any]] = []
    for row in rows[1:]:
        if not any(cell.strip() for cell in row):
            continue
        item: Dict[str, Any] = {}
        for idx, canonical in col_map.items():
            if idx >= len(row):
                continue
            val = row[idx].strip()
            if canonical in ("name", "team"):
                item[canonical] = val
            elif canonical in ("booked", "held", "calls", "prospects"):
                item[canonical] = int(round(_clean_num(val)))
            else:
                item[canonical] = round(_clean_num(val), 1)
        if item:
            parsed_rows.append(item)

    return parsed_rows


def parse_leaderboard_paste(raw_left: str, raw_right: Optional[str] = None) -> List[Dict[str, Any]]:
    left_rows = _parse_single_table(raw_left)

    if raw_right and raw_right.strip():
        right_rows = _parse_single_table(raw_right)
        right_by_key = {
            (r.get("held"), r.get("held_rate"), r.get("calls")): r
            for r in right_rows
        }
        stitched: List[Dict[str, Any]] = []
        for idx, lrow in enumerate(left_rows):
            key = (lrow.get("held"), lrow.get("held_rate"), lrow.get("calls"))
            rrow = right_by_key.get(key) or (right_rows[idx] if idx < len(right_rows) else {})
            merged = {**rrow, **lrow}
            stitched.append(merged)
        rows = stitched
    else:
        rows = left_rows

    normalized: List[Dict[str, Any]] = []
    for r in rows:
        if not r.get("name"):
            continue
        normalized.append({
            "name": r.get("name", "Unknown"),
            "team": r.get("team", "ENT SDR"),
            "booked": int(r.get("booked", 0)),
            "conv_rate": float(r.get("conv_rate", 0.0)),
            "held": int(r.get("held", 0)),
            "held_rate": float(r.get("held_rate", 0.0)),
            "calls": int(r.get("calls", 0)),
            "connect_rate": float(r.get("connect_rate", 0.0)),
            "prospects": int(r.get("prospects", 0)),
        })

    if not normalized:
        raise ValueError("Could not parse any valid rep rows. Ensure 'Name' column is included.")

    return sorted(normalized, key=lambda x: (-x["held"], -x["booked"]))