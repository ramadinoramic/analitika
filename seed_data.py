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
    """Generate sample data using bi-weekly date ranges (1-16 and 17-end of month)."""
    init_db()
    conn = get_db()
    count = 0

    # Build date ranges: 1-16 and 17-end for each month in the range
    ranges = []
    d = start_date
    while d <= end_date:
        year, month = d.year, d.month
        mid = date(year, month, 16)
        if month == 12:
            month_end = date(year + 1, 1, 1) - timedelta(days=1)
        else:
            month_end = date(year, month + 1, 1) - timedelta(days=1)

        # First half: 1-16
        r_start = date(year, month, 1)
        r_end = min(mid, end_date)
        if r_start >= start_date and r_start <= end_date:
            ranges.append((r_start, r_end))

        # Second half: 17-end
        r_start2 = date(year, month, 17)
        r_end2 = min(month_end, end_date)
        if r_start2 >= start_date and r_start2 <= end_date:
            ranges.append((r_start2, r_end2))

        # Move to next month
        if month == 12:
            d = date(year + 1, 1, 1)
        else:
            d = date(year, month + 1, 1)

    for r_start, r_end in ranges:
        days = (r_end - r_start).days + 1
        for source in SOURCES:
            b = BASE[source]
            spend = round((vary(b["spend"]) + random.random() * 100) * days, 2)
            if source == "Organic SEO":
                spend = 0
            impressions = vary(b["impressions"]) * days
            clicks = vary(b["clicks"]) * days
            signups = vary(b["signups"]) * days
            ftds = vary(b["ftds"]) * days

            conn.execute(
                """INSERT INTO campaigns (date_from, date_to, source, spend, impressions, clicks, signups, ftds)
                   VALUES (?, ?, ?, ?, ?, ?, ?, ?)
                   ON CONFLICT(date_from, date_to, source) DO UPDATE SET
                       spend=excluded.spend, impressions=excluded.impressions,
                       clicks=excluded.clicks, signups=excluded.signups, ftds=excluded.ftds
                """,
                (r_start.isoformat(), r_end.isoformat(), source, spend, impressions, clicks, signups, ftds),
            )
            count += 1

    conn.commit()
    conn.close()
    print(f"Seeded {count} rows ({len(ranges)} date ranges) from {start_date} to {end_date}")


if __name__ == "__main__":
    # Generate 2 months of data: Jan 2026 and Feb 2026
    generate(date(2026, 1, 1), date(2026, 2, 17))
