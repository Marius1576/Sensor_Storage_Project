"""Reproducible mixed model/runtime Score. Requires a running API + PostgreSQL.

APP_URL=http://127.0.0.1:8000 DATABASE_URL=postgresql+asyncpg://... \
python scripts/evaluate_score.py
"""
import json
import os
import statistics
import time
from pathlib import Path

import httpx
import psycopg2
from sqlalchemy.engine import make_url

ROOT = Path(__file__).resolve().parents[1]
model = json.loads((ROOT / "measurements/measurement_results.json").read_text(encoding="utf-8"))
db_url = os.environ.get("DATABASE_URL")
if not db_url:
    raise SystemExit("Set DATABASE_URL for an existing PostgreSQL database before evaluating")
url = make_url(db_url)
db = psycopg2.connect(host=url.host, port=url.port or 5432, user=url.username,
                      password=url.password, dbname=url.database)
sql = """SELECT sensor_id, date_trunc('minute', ts), avg(value), min(value),
                max(value), sum(value), count(*)
         FROM readings_raw GROUP BY sensor_id, date_trunc('minute', ts)"""
with db.cursor() as cur:
    cur.execute("SET TIME ZONE 'UTC'")
    cur.execute("SELECT COUNT(*) FROM readings_raw")
    raw_rows = cur.fetchone()[0]
    if not raw_rows:
        raise SystemExit("Database has no raw readings: run scripts/seed_demo.py first")
    times_ms = []
    for _ in range(5):
        begin = time.perf_counter()
        cur.execute(sql)
        cur.fetchall()
        times_ms.append((time.perf_counter() - begin) * 1000)
db.close()

base = os.environ.get("APP_URL", "http://127.0.0.1:8000").rstrip("/")
client = httpx.Client(base_url=base, timeout=15)
checks = {}
for name, path in [("health", "/api/health"), ("sensors", "/api/sensors"),
                   ("readings_validation", "/api/readings?level=invalid&sensor_id=1"),
                   ("storage_stats", "/api/stats/storage")]:
    r = client.get(path)
    checks[name] = r.status_code == (422 if name == "readings_validation" else 200)

# Explicit thresholds are project criteria, not measured baselines.
storage = min(model["storage_summary"]["savings_pct"] / 100, 1)
accuracy = 1 - min(model["quality_temperature_boiler"][0]["bucket_avg"]["mape_pct"] / 10, 1)
median_ms = statistics.median(times_ms)
performance = min(100 / median_ms, 1)  # 100 ms per full SQL aggregation is the design target.
usability = sum(checks.values()) / len(checks)
weights = {"storage": 0.3543952546038054, "accuracy": 0.31094600745612416,
           "performance": 0.18428240843550317, "usability": 0.1503763295045672}
parts = {"storage": storage, "accuracy": accuracy,
         "performance": performance, "usability": usability}
result = {
    "scope": "Mixed: 10-year storage/accuracy model; SQL on actual database; API smoke checks",
    "not_comparable_as_one_experiment": True,
    "raw_rows_benchmarked": raw_rows,
    "query_times_ms": times_ms,
    "median_query_time_ms": median_ms,
    "performance_target_ms": 100,
    "api_checks": checks,
    "weights": weights,
    "normalized": parts,
    "score": sum(weights[k] * parts[k] for k in parts),
}
path = ROOT / "measurements/score_evaluation.json"
path.write_text(json.dumps(result, indent=2, ensure_ascii=False), encoding="utf-8")
print(json.dumps(result, indent=2, ensure_ascii=False))
