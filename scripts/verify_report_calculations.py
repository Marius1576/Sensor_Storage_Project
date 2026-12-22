"""Reproduce the AHP and incomplete-interval example used in the report."""
import csv
import json
from pathlib import Path
import numpy as np

out = Path(__file__).resolve().parents[1] / "measurements"
matrix = np.array([[1, 1.3, 2, 2], [1 / 1.3, 1, 2, 2],
                   [0.5, 0.5, 1, 1.5], [0.5, 0.5, 1 / 1.5, 1]])
values, vectors = np.linalg.eig(matrix)
index = np.argmax(values.real)
lam = float(values[index].real)
weights = np.abs(vectors[:, index].real)
weights /= weights.sum()
# Same first sensor and random draw order as generate_measurements.py.
rng = np.random.RandomState(42)
t = np.arange(86400, dtype=np.float64)
noise = rng.normal(0, 1.5 * 0.3, len(t))
spikes = np.zeros(len(t))
idx = rng.choice(len(t), size=50, replace=False)
spikes[idx] = rng.normal(0, 1.5 * 3, size=50)
temperature = 78 + 0.00002 * t + 3 * np.sin(2 * np.pi * t / 86400) + noise + spikes
partial = temperature[:-1]
last_hour = partial[23 * 3600:]
minutes = [last_hour[i:i + 60] for i in range(0, len(last_hour), 60)]
simple = float(np.mean([m.mean() for m in minutes]))
weighted = float(sum(m.sum() for m in minutes) / sum(len(m) for m in minutes))
direct = float(last_hour.mean())
assert abs(weighted - direct) < 1e-12
with (out / "partial_hour_source.csv").open("w", newline="", encoding="utf-8") as f:
    writer = csv.writer(f)
    writer.writerow(["second_from_day_start", "temperature_c"])
    writer.writerows(zip(range(23 * 3600, 86399), last_hour))
result = {
    "ahp": {"matrix": matrix.tolist(), "weights": weights.tolist(),
            "lambda_max": lam, "CI": (lam - 4) / 3, "RI": 0.90,
            "CR": ((lam - 4) / 3) / 0.90},
    "partial_hour": {"seed": 42, "day_points": len(partial),
                     "hour_points": len(last_hour), "last_minute_points": len(minutes[-1]),
                     "unweighted_mean": simple, "weighted_mean": weighted,
                     "direct_mean": direct, "difference_c": simple - direct},
}
(out / "report_calculation_checks.json").write_text(json.dumps(result, indent=2), encoding="utf-8")
print(json.dumps(result, indent=2))
