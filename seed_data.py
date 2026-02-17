"""Generate sample campaign data for demo purposes."""
import random
from datetime import date, timedelta

from database import get_db, init_db

SOURCES = [
    "Google Ads",
    "Facebook",
    "TikTok",
    "Affiliate Network",
    "Email",
    "Organic SEO",
]

# Base daily metrics per source (will be randomized +-30%)
BASE = {
    "Google Ads":        {"spend": 1500, "impressions": 50000, "clicks": 2500, "signups": 150, "ftds": 25},
    "Facebook":          {"spend": 1200, "impressions": 80000, "clicks": 3200, "signups": 200, "ftds": 18},
    "TikTok":            {"spend": 800,  "impressions": 120000,"clicks": 4000, "signups": 180, "ftds": 12},
    "Affiliate Network": {"spend": 2000, "impressions": 30000, "clicks": 1800, "signups": 100, "ftds": 35},
    "Email":             {"spend": 200,  "impressions": 15000, "clicks": 2200, "signups": 300, "ftds": 40},
    "Organic SEO":       {"spend": 0,    "impressions": 25000, "clicks": 3500, "signups": 250, "ftds": 30},
}


def vary(val, pct=0.30):
    """Add random variation."""
    return max(0, int(val * random.uniform(1 - pct, 1 + pct)))


def generate(start_date: date, end_date: date):
    init_db()
    conn = get_db()
    count = 0
    d = start_date
    while d <= end_date:
        for source in SOURCES:
            b = BASE[source]
            spend = round(vary(b["spend"]) + random.random() * 100, 2)
            if source == "Organic SEO":
                spend = 0
            impressions = vary(b["impressions"])
            clicks = vary(b["clicks"])
            signups = vary(b["signups"])
            ftds = vary(b["ftds"])

            conn.execute(
                """INSERT INTO campaigns (date, source, spend, impressions, clicks, signups, ftds)
                   VALUES (?, ?, ?, ?, ?, ?, ?)
                   ON CONFLICT(date, source) DO UPDATE SET
                       spend=excluded.spend, impressions=excluded.impressions,
                       clicks=excluded.clicks, signups=excluded.signups, ftds=excluded.ftds
                """,
                (d.isoformat(), source, spend, impressions, clicks, signups, ftds),
            )
            count += 1
        d += timedelta(days=1)

    conn.commit()
    conn.close()
    print(f"Seeded {count} rows from {start_date} to {end_date}")


if __name__ == "__main__":
    # Generate 2 months of data: Jan 2026 and Feb 2026
    generate(date(2026, 1, 1), date(2026, 2, 17))
