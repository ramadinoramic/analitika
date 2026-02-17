import csv
import io
from datetime import date, datetime, timedelta
from typing import Optional

from fastapi import FastAPI, File, HTTPException, Query, Request, UploadFile
from fastapi.responses import HTMLResponse, JSONResponse
from fastapi.staticfiles import StaticFiles

from database import get_db, init_db

app = FastAPI(title="Analitika - Marketing Campaign Dashboard")


@app.on_event("startup")
def startup():
    init_db()


# ---------------------------------------------------------------------------
# CSV Import
# ---------------------------------------------------------------------------

@app.post("/api/import")
async def import_csv(file: UploadFile = File(...)):
    """Import campaign data from CSV.

    Expected columns: date, source, spend, impressions, clicks, signups, ftds
    Date format: YYYY-MM-DD
    """
    if not file.filename.endswith(".csv"):
        raise HTTPException(400, "Only CSV files are accepted")

    content = await file.read()
    text = content.decode("utf-8-sig")
    reader = csv.DictReader(io.StringIO(text))

    required = {"date", "source", "spend", "impressions", "clicks", "signups", "ftds"}
    if not required.issubset({c.strip().lower() for c in reader.fieldnames or []}):
        raise HTTPException(
            400,
            f"CSV must contain columns: {', '.join(sorted(required))}. "
            f"Found: {', '.join(reader.fieldnames or [])}",
        )

    conn = get_db()
    inserted = 0
    updated = 0
    errors = []

    for i, row in enumerate(reader, start=2):
        try:
            norm = {k.strip().lower(): v.strip() for k, v in row.items()}
            d = norm["date"]
            # Validate date format
            datetime.strptime(d, "%Y-%m-%d")

            conn.execute(
                """INSERT INTO campaigns (date, source, spend, impressions, clicks, signups, ftds)
                   VALUES (?, ?, ?, ?, ?, ?, ?)
                   ON CONFLICT(date, source) DO UPDATE SET
                       spend=excluded.spend,
                       impressions=excluded.impressions,
                       clicks=excluded.clicks,
                       signups=excluded.signups,
                       ftds=excluded.ftds
                """,
                (
                    d,
                    norm["source"],
                    float(norm["spend"]),
                    int(norm["impressions"]),
                    int(norm["clicks"]),
                    int(norm["signups"]),
                    int(norm["ftds"]),
                ),
            )
            inserted += 1
        except Exception as e:
            errors.append(f"Row {i}: {e}")

    conn.commit()
    conn.close()

    return {
        "imported": inserted,
        "errors": errors[:20],
    }


# ---------------------------------------------------------------------------
# Manual entry
# ---------------------------------------------------------------------------

@app.post("/api/campaigns")
async def add_campaign(request: Request):
    """Add a single campaign data row."""
    body = await request.json()
    required = ["date", "source", "spend", "impressions", "clicks", "signups", "ftds"]
    for field in required:
        if field not in body:
            raise HTTPException(400, f"Missing field: {field}")

    conn = get_db()
    conn.execute(
        """INSERT INTO campaigns (date, source, spend, impressions, clicks, signups, ftds)
           VALUES (?, ?, ?, ?, ?, ?, ?)
           ON CONFLICT(date, source) DO UPDATE SET
               spend=excluded.spend,
               impressions=excluded.impressions,
               clicks=excluded.clicks,
               signups=excluded.signups,
               ftds=excluded.ftds
        """,
        (
            body["date"],
            body["source"],
            float(body["spend"]),
            int(body["impressions"]),
            int(body["clicks"]),
            int(body["signups"]),
            int(body["ftds"]),
        ),
    )
    conn.commit()
    conn.close()
    return {"status": "ok"}


# ---------------------------------------------------------------------------
# Sources list
# ---------------------------------------------------------------------------

@app.get("/api/sources")
def get_sources():
    conn = get_db()
    rows = conn.execute("SELECT DISTINCT source FROM campaigns ORDER BY source").fetchall()
    conn.close()
    return [r["source"] for r in rows]


# ---------------------------------------------------------------------------
# Raw data listing
# ---------------------------------------------------------------------------

@app.get("/api/campaigns")
def list_campaigns(
    start: Optional[str] = None,
    end: Optional[str] = None,
    source: Optional[str] = None,
):
    conn = get_db()
    query = "SELECT * FROM campaigns WHERE 1=1"
    params = []

    if start:
        query += " AND date >= ?"
        params.append(start)
    if end:
        query += " AND date <= ?"
        params.append(end)
    if source:
        query += " AND source = ?"
        params.append(source)

    query += " ORDER BY date DESC, source"
    rows = conn.execute(query, params).fetchall()
    conn.close()
    return [dict(r) for r in rows]


# ---------------------------------------------------------------------------
# Aggregated report for a single period
# ---------------------------------------------------------------------------

def _aggregate(start: str, end: str, source: Optional[str] = None):
    conn = get_db()
    query = """
        SELECT
            source,
            SUM(spend) as spend,
            SUM(impressions) as impressions,
            SUM(clicks) as clicks,
            SUM(signups) as signups,
            SUM(ftds) as ftds
        FROM campaigns
        WHERE date >= ? AND date <= ?
    """
    params: list = [start, end]
    if source:
        query += " AND source = ?"
        params.append(source)

    query += " GROUP BY source ORDER BY source"
    rows = conn.execute(query, params).fetchall()
    conn.close()

    results = []
    for r in rows:
        row = dict(r)
        row["cpl"] = round(row["spend"] / row["signups"], 2) if row["signups"] else None
        row["cpa"] = round(row["spend"] / row["ftds"], 2) if row["ftds"] else None
        row["ctr"] = round((row["clicks"] / row["impressions"]) * 100, 2) if row["impressions"] else None
        results.append(row)

    # Totals row
    if results:
        totals = {
            "source": "TOTAL",
            "spend": sum(r["spend"] for r in results),
            "impressions": sum(r["impressions"] for r in results),
            "clicks": sum(r["clicks"] for r in results),
            "signups": sum(r["signups"] for r in results),
            "ftds": sum(r["ftds"] for r in results),
        }
        totals["cpl"] = round(totals["spend"] / totals["signups"], 2) if totals["signups"] else None
        totals["cpa"] = round(totals["spend"] / totals["ftds"], 2) if totals["ftds"] else None
        totals["ctr"] = round((totals["clicks"] / totals["impressions"]) * 100, 2) if totals["impressions"] else None
        results.append(totals)

    return results


@app.get("/api/report")
def report(
    start: str = Query(..., description="Start date YYYY-MM-DD"),
    end: str = Query(..., description="End date YYYY-MM-DD"),
    source: Optional[str] = None,
):
    return _aggregate(start, end, source)


# ---------------------------------------------------------------------------
# Comparison report — two periods side by side
# ---------------------------------------------------------------------------

@app.get("/api/compare")
def compare(
    start_a: str = Query(..., description="Period A start YYYY-MM-DD"),
    end_a: str = Query(..., description="Period A end YYYY-MM-DD"),
    start_b: str = Query(..., description="Period B start YYYY-MM-DD"),
    end_b: str = Query(..., description="Period B end YYYY-MM-DD"),
    source: Optional[str] = None,
):
    period_a = _aggregate(start_a, end_a, source)
    period_b = _aggregate(start_b, end_b, source)

    # Build lookup by source
    lookup_a = {r["source"]: r for r in period_a}
    lookup_b = {r["source"]: r for r in period_b}

    all_sources = list(dict.fromkeys(
        [r["source"] for r in period_a] + [r["source"] for r in period_b]
    ))

    comparison = []
    metrics = ["spend", "impressions", "clicks", "signups", "ftds", "cpl", "cpa", "ctr"]

    for src in all_sources:
        a = lookup_a.get(src, {})
        b = lookup_b.get(src, {})
        row = {"source": src}

        for m in metrics:
            val_a = a.get(m)
            val_b = b.get(m)
            row[f"{m}_a"] = val_a
            row[f"{m}_b"] = val_b

            if val_a is not None and val_b is not None and val_a != 0:
                row[f"{m}_change"] = round(((val_b - val_a) / abs(val_a)) * 100, 2)
            else:
                row[f"{m}_change"] = None

        comparison.append(row)

    return {
        "period_a": {"start": start_a, "end": end_a},
        "period_b": {"start": start_b, "end": end_b},
        "data": comparison,
    }


# ---------------------------------------------------------------------------
# Daily breakdown for charting
# ---------------------------------------------------------------------------

@app.get("/api/daily")
def daily(
    start: str = Query(...),
    end: str = Query(...),
    source: Optional[str] = None,
):
    conn = get_db()
    query = """
        SELECT
            date,
            SUM(spend) as spend,
            SUM(impressions) as impressions,
            SUM(clicks) as clicks,
            SUM(signups) as signups,
            SUM(ftds) as ftds
        FROM campaigns
        WHERE date >= ? AND date <= ?
    """
    params: list = [start, end]
    if source:
        query += " AND source = ?"
        params.append(source)
    query += " GROUP BY date ORDER BY date"

    rows = conn.execute(query, params).fetchall()
    conn.close()
    return [dict(r) for r in rows]


# ---------------------------------------------------------------------------
# Delete data
# ---------------------------------------------------------------------------

@app.delete("/api/campaigns")
def delete_campaigns(
    start: Optional[str] = None,
    end: Optional[str] = None,
    source: Optional[str] = None,
):
    conn = get_db()
    query = "DELETE FROM campaigns WHERE 1=1"
    params = []
    if start:
        query += " AND date >= ?"
        params.append(start)
    if end:
        query += " AND date <= ?"
        params.append(end)
    if source:
        query += " AND source = ?"
        params.append(source)

    cur = conn.execute(query, params)
    conn.commit()
    deleted = cur.rowcount
    conn.close()
    return {"deleted": deleted}


# ---------------------------------------------------------------------------
# Serve frontend
# ---------------------------------------------------------------------------

@app.get("/", response_class=HTMLResponse)
async def index():
    with open("static/index.html", "r") as f:
        return f.read()
