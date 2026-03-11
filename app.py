"""
ネットワーク可視化ダッシュボード
FastAPI + SQLite → HTMX + Chart.js
"""
import json
import sqlite3
from datetime import datetime, timedelta
from pathlib import Path

from fastapi import FastAPI, Query, Request
from fastapi.responses import HTMLResponse
from fastapi.templating import Jinja2Templates

DB_PATH = "network.db"
TEMPLATES_DIR = Path(__file__).parent / "templates"

app = FastAPI(title="Network Visualizer")
templates = Jinja2Templates(directory=str(TEMPLATES_DIR))

COLORS = [
    "#4e79a7", "#f28e2b", "#e15759", "#76b7b2",
    "#59a14f", "#edc948", "#b07aa1", "#ff9da7",
    "#9c755f", "#bab0ac",
]


def get_conn() -> sqlite3.Connection:
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    return conn


@app.get("/", response_class=HTMLResponse)
def index(request: Request):
    return templates.TemplateResponse("index.html", {"request": request})


@app.get("/api/chart-data")
def chart_data(hours: int = Query(6, ge=1, le=168)):
    cutoff = (datetime.now() - timedelta(hours=hours)).isoformat(timespec="seconds")

    conn = get_conn()
    rows = conn.execute(
        """
        SELECT m.timestamp, h.hop_num, h.hostname, h.loss_pct, h.avg_rtt
        FROM measurements m
        JOIN hops h ON h.measurement_id = m.id
        WHERE m.timestamp >= ?
        ORDER BY m.timestamp, h.hop_num
        """,
        (cutoff,),
    ).fetchall()
    conn.close()

    timestamps: list[str] = []
    seen_ts: set[str] = set()
    hops: dict[int, dict] = {}

    for row in rows:
        ts = row["timestamp"]
        hop = row["hop_num"]

        if ts not in seen_ts:
            timestamps.append(ts)
            seen_ts.add(ts)

        if hop not in hops:
            hops[hop] = {"hostname": row["hostname"] or "???", "rtt": {}, "loss": {}}
        hops[hop]["rtt"][ts] = row["avg_rtt"]
        hops[hop]["loss"][ts] = row["loss_pct"]

    def fmt_ts(iso: str) -> str:
        try:
            dt = datetime.fromisoformat(iso)
            return dt.strftime("%m/%d %H:%M")
        except Exception:
            return iso

    labels = [fmt_ts(ts) for ts in timestamps]

    rtt_datasets = []
    loss_datasets = []

    for i, (hop_num, data) in enumerate(sorted(hops.items())):
        color = COLORS[i % len(COLORS)]
        host = data["hostname"]
        short = host if host == "???" else (host[:25] + "…" if len(host) > 25 else host)
        label = f"Hop {hop_num}: {short}"

        rtt_datasets.append({
            "label": label,
            "data": [data["rtt"].get(ts) for ts in timestamps],
            "borderColor": color,
            "backgroundColor": color + "44",
            "tension": 0.3,
            "pointRadius": 2,
            "fill": False,
        })
        loss_datasets.append({
            "label": label,
            "data": [data["loss"].get(ts) for ts in timestamps],
            "borderColor": color,
            "backgroundColor": color + "44",
            "tension": 0.3,
            "pointRadius": 2,
            "fill": False,
        })

    return {
        "labels": labels,
        "rtt_datasets": rtt_datasets,
        "loss_datasets": loss_datasets,
    }


@app.get("/api/latest")
def latest():
    conn = get_conn()
    m = conn.execute(
        "SELECT id, timestamp FROM measurements ORDER BY id DESC LIMIT 1"
    ).fetchone()
    if not m:
        return {"timestamp": None, "hops": []}

    hops = conn.execute(
        """
        SELECT hop_num, hostname, loss_pct, avg_rtt, best_rtt, worst_rtt, stdev_rtt
        FROM hops WHERE measurement_id = ?
        ORDER BY hop_num
        """,
        (m["id"],),
    ).fetchall()
    conn.close()

    return {"timestamp": m["timestamp"], "hops": [dict(h) for h in hops]}


@app.get("/api/stats")
def stats():
    """記録件数など基本統計"""
    conn = get_conn()
    total = conn.execute("SELECT COUNT(*) FROM measurements").fetchone()[0]
    oldest = conn.execute("SELECT MIN(timestamp) FROM measurements").fetchone()[0]
    newest = conn.execute("SELECT MAX(timestamp) FROM measurements").fetchone()[0]
    conn.close()
    return {"total_measurements": total, "oldest": oldest, "newest": newest}


@app.get("/partials/latest", response_class=HTMLResponse)
def partials_latest(request: Request, hours: int = Query(6, ge=1, le=168)):
    conn = get_conn()
    m = conn.execute(
        "SELECT id, timestamp FROM measurements ORDER BY id DESC LIMIT 1"
    ).fetchone()

    hops = []
    timestamp = None
    if m:
        timestamp = m["timestamp"]
        rows = conn.execute(
            """
            SELECT hop_num, hostname, loss_pct, avg_rtt, best_rtt, worst_rtt, stdev_rtt
            FROM hops WHERE measurement_id = ?
            ORDER BY hop_num
            """,
            (m["id"],),
        ).fetchall()
        hops = [dict(h) for h in rows]
    conn.close()

    response = templates.TemplateResponse(
        "partials/latest_table.html",
        {"request": request, "hops": hops, "timestamp": timestamp},
    )
    response.headers["HX-Trigger"] = json.dumps({"chartRefresh": {"hours": hours}})
    return response
