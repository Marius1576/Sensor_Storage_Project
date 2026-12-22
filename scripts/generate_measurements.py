"""
Generates measurement/modeling results for Chapter 2 of the course project.
Run: python scripts/generate_measurements.py
Outputs:
  - measurements/measurement_results.json
  - measurements/levels_summary.csv
  - measurements/quality_summary.csv
"""
import numpy as np, json, os, math, time, csv

np.random.seed(42)
os.makedirs("measurements", exist_ok=True)

n_seconds = 24 * 3600  # 86400
n_sensors = 5
sensor_names = ["temperature_boiler", "pressure_line_a", "vibration_motor_1", "current_pump_2", "flow_gas_main"]
base = np.array([78.0, 4.2, 2.5, 18.0, 120.0])
noise = np.array([1.5, 0.15, 0.4, 1.0, 5.0])
drift = np.array([0.00002, 0.000005, 0.00001, 0.00003, 0.0001])

t = np.arange(n_seconds, dtype=np.float64)
data = {}
for i, name in enumerate(sensor_names):
    daily = 2 * noise[i] * np.sin(2 * math.pi * t / 86400 + i)
    n = np.random.normal(0, noise[i] * 0.3, n_seconds)
    spikes = np.zeros(n_seconds)
    idx = np.random.choice(n_seconds, size=50, replace=False)
    spikes[idx] = np.random.normal(0, noise[i] * 3, size=50)
    series = base[i] + drift[i] * t + daily + n + spikes
    data[name] = series.astype(np.float64)

bytes_per_row_raw = 59      # id+sensor_id+ts+value+created_at + PG overhead estimate
bytes_per_row_rollup = 91   # rollup row (avg/min/max/sum/count + keys)

def bucket_aggregate(series, bucket_size):
    n = len(series)
    n_buckets = int(math.ceil(n / bucket_size))
    pad_len = n_buckets * bucket_size - n
    trimmed = np.concatenate([series, np.full(pad_len, series[-1])]) if pad_len > 0 else series
    reshaped = trimmed.reshape(n_buckets, bucket_size)
    return {
        "avg": np.mean(reshaped, axis=1),
        "min": np.min(reshaped, axis=1),
        "max": np.max(reshaped, axis=1),
        "count": np.full(n_buckets, bucket_size, dtype=np.int32),
        "sum": np.sum(reshaped, axis=1),
    }

def decimate(series, step):
    return series[::step]

def lttb(series, threshold):
    n = len(series)
    if threshold >= n:
        return series.copy(), np.arange(n)
    if threshold <= 2:
        return np.array([series[0], series[-1]]), np.array([0, n - 1], dtype=np.int64)
    sampled = np.empty(threshold)
    sampled_idx = np.empty(threshold, dtype=np.int64)
    sampled[0] = series[0]
    sampled_idx[0] = 0
    every = (n - 2) / (threshold - 2)
    a = 0
    for i in range(threshold - 2):
        avg_start = int(math.floor((i + 1) * every) + 1)
        avg_end = int(math.floor((i + 2) * every) + 1)
        avg_end = min(avg_end, n)
        avg_start = min(avg_start, n - 1)
        if avg_end <= avg_start:
            avg_end = min(avg_start + 1, n)
        avg_x = np.mean(np.arange(avg_start, avg_end))
        avg_y = np.mean(series[avg_start:avg_end])
        range_start = int(math.floor(i * every) + 1)
        range_end = int(math.floor((i + 1) * every) + 1)
        range_end = min(range_end, n - 1)
        if range_end <= range_start:
            range_end = range_start + 1
        xs = np.arange(range_start, range_end)
        ys = series[range_start:range_end]
        areas = np.abs((xs - avg_x) * (series[a] - avg_y) - (a - avg_x) * (ys - avg_y)) * 0.5
        max_idx = range_start + int(np.argmax(areas))
        sampled[i + 1] = series[max_idx]
        sampled_idx[i + 1] = max_idx
        a = max_idx
    sampled[-1] = series[-1]
    sampled_idx[-1] = n - 1
    return sampled, sampled_idx

def reconstruct_step(avg_values, bucket_size, total_len):
    return np.repeat(avg_values, bucket_size)[:total_len]

def rmse(a, b): return float(np.sqrt(np.mean((a - b) ** 2)))
def mae(a, b): return float(np.mean(np.abs(a - b)))
def mape(a, b):
    denom = np.where(np.abs(a) < 1e-9, 1e-9, np.abs(a))
    return float(np.mean(np.abs((a - b) / denom)) * 100)
def max_err(a, b): return float(np.max(np.abs(a - b)))

levels = [
    {"name": "raw", "interval_sec": 1, "bucket": 1, "retention_days": 7, "description": "Сырые показания"},
    {"name": "1min", "interval_sec": 60, "bucket": 60, "retention_days": 90, "description": "1-минутные агрегаты"},
    {"name": "1hour", "interval_sec": 3600, "bucket": 3600, "retention_days": 730, "description": "1-часовые агрегаты"},
    {"name": "1day", "interval_sec": 86400, "bucket": 86400, "retention_days": 3650, "description": "Суточные агрегаты"},
]

level_results = []
for lvl in levels:
    bucket = lvl["bucket"]
    points_per_sensor = int(math.ceil(n_seconds / bucket))
    points_total = points_per_sensor * n_sensors
    row_bytes = bytes_per_row_raw if lvl["name"] == "raw" else bytes_per_row_rollup
    size_mb = points_total * row_bytes / (1024 * 1024)
    per_day = (86400 / bucket) * n_sensors
    projected_points = int(per_day * lvl["retention_days"])
    projected_mb = projected_points * row_bytes / (1024 * 1024)
    level_results.append({
        "level": lvl["name"], "description": lvl["description"], "interval_sec": lvl["interval_sec"],
        "retention_days": lvl["retention_days"], "points_per_sensor_per_day": points_per_sensor,
        "points_total_per_day": points_total, "bytes_per_row": row_bytes,
        "size_mb_per_day": round(size_mb, 3), "projected_points_retention": projected_points,
        "projected_size_mb": round(projected_mb, 2), "projected_size_gb": round(projected_mb / 1024, 4),
    })

raw_only_10y_mb = (n_seconds * n_sensors * 3650 * bytes_per_row_raw) / (1024 * 1024)
multi_level_total_mb = sum(lr["projected_size_mb"] for lr in level_results)
savings_pct = (1 - multi_level_total_mb / raw_only_10y_mb) * 100

ref = data["temperature_boiler"]
quality = []
for lvl_name, bucket in [("1min", 60), ("1hour", 3600), ("1day", 86400)]:
    agg = bucket_aggregate(ref, bucket)
    recon = reconstruct_step(agg["avg"], bucket, len(ref))
    dec = decimate(ref, bucket)
    dec_recon = reconstruct_step(dec, bucket, len(ref))
    n_buckets = int(math.ceil(len(ref) / bucket))
    lttb_sample, lttb_idx = lttb(ref, n_buckets)
    lttb_recon = np.interp(np.arange(len(ref)), lttb_idx.astype(float), lttb_sample)
    quality.append({
        "level": lvl_name, "bucket_sec": bucket, "points": n_buckets,
        "compression_ratio": round(len(ref) / n_buckets, 2),
        "bucket_avg": {"rmse": round(rmse(ref, recon), 6), "mae": round(mae(ref, recon), 6), "mape_pct": round(mape(ref, recon), 6), "max_error": round(max_err(ref, recon), 6)},
        "decimation": {"rmse": round(rmse(ref, dec_recon), 6), "mae": round(mae(ref, dec_recon), 6), "mape_pct": round(mape(ref, dec_recon), 6), "max_error": round(max_err(ref, dec_recon), 6)},
        "lttb": {"rmse": round(rmse(ref, lttb_recon), 6), "mae": round(mae(ref, lttb_recon), 6), "mape_pct": round(mape(ref, lttb_recon), 6), "max_error": round(max_err(ref, lttb_recon), 6)},
    })

t0 = time.perf_counter()
for series in data.values(): bucket_aggregate(series, 60)
agg_1min_ms = (time.perf_counter() - t0) * 1000
t0 = time.perf_counter()
for series in data.values(): bucket_aggregate(series, 3600)
agg_1hour_ms = (time.perf_counter() - t0) * 1000
t0 = time.perf_counter()
for series in data.values(): bucket_aggregate(series, 86400)
agg_1day_ms = (time.perf_counter() - t0) * 1000

result = {
    "scenario": {"sensors": n_sensors, "sensor_names": sensor_names, "frequency_sec": 1, "period": "24 hours (86400 seconds)", "raw_points_per_sensor": n_seconds, "raw_points_total": n_seconds * n_sensors},
    "levels": level_results,
    "storage_summary": {
        "raw_only_10years_mb": round(raw_only_10y_mb, 2), "raw_only_10years_tb": round(raw_only_10y_mb / (1024 * 1024), 4),
        "multi_level_total_mb": round(multi_level_total_mb, 2), "multi_level_total_gb": round(multi_level_total_mb / 1024, 4),
        "savings_pct": round(savings_pct, 2), "savings_ratio": round(raw_only_10y_mb / multi_level_total_mb, 2),
    },
    "quality_temperature_boiler": quality,
    "aggregation_performance": {"rollup_1min_5sensors_1day_ms": round(agg_1min_ms, 2), "rollup_1hour_5sensors_1day_ms": round(agg_1hour_ms, 2), "rollup_1day_5sensors_1day_ms": round(agg_1day_ms, 2), "raw_points_total_1day": n_seconds * n_sensors},
}

with open("measurements/measurement_results.json", "w", encoding="utf-8") as f:
    json.dump(result, f, ensure_ascii=False, indent=2)
with open("measurements/levels_summary.csv", "w", newline="", encoding="utf-8") as f:
    w = csv.DictWriter(f, fieldnames=list(level_results[0].keys()))
    w.writeheader(); w.writerows(level_results)
with open("measurements/quality_summary.csv", "w", newline="", encoding="utf-8") as f:
    rows = []
    for q in quality:
        rows.append({"level": q["level"], "points": q["points"], "compression_ratio": q["compression_ratio"],
            "avg_rmse": q["bucket_avg"]["rmse"], "avg_mae": q["bucket_avg"]["mae"], "avg_mape_pct": q["bucket_avg"]["mape_pct"], "avg_max_error": q["bucket_avg"]["max_error"],
            "dec_rmse": q["decimation"]["rmse"], "dec_mae": q["decimation"]["mae"], "dec_mape_pct": q["decimation"]["mape_pct"], "dec_max_error": q["decimation"]["max_error"],
            "lttb_rmse": q["lttb"]["rmse"], "lttb_mae": q["lttb"]["mae"], "lttb_mape_pct": q["lttb"]["mape_pct"], "lttb_max_error": q["lttb"]["max_error"]})
    w = csv.DictWriter(f, fieldnames=list(rows[0].keys()))
    w.writeheader(); w.writerows(rows)
print("ok")
