"""Populate a running local instance. Usage: python scripts/seed_demo.py"""
import math
import os
from datetime import datetime, timedelta, timezone

import httpx

base = os.environ.get("APP_URL", "http://127.0.0.1:8000").rstrip("/")
key = os.environ.get("API_KEY", "change-me-in-production")
headers = {"X-API-Key": key}
client = httpx.Client(base_url=base, timeout=120)
name = "demo_boiler_temperature"

response = client.get("/api/sensors")
response.raise_for_status()
sensor = next((s for s in response.json() if s["name"] == name), None)
if sensor is None:
    response = client.post("/api/sensors", json={
        "name": name, "type": "temperature", "unit": "°C",
        "location": "Котельная", "description": "Демонстрационные показания"
    }, headers=headers)
    response.raise_for_status()
    sensor = response.json()

now = datetime.now(timezone.utc)
# Start at a full UTC day so that a completed 1day rollup exists.
start = (now - timedelta(days=2)).replace(hour=0, minute=0, second=0, microsecond=0)
end = now - timedelta(minutes=2)
readings = []
minute = start
while minute < end:
    elapsed = (minute - start).total_seconds()
    value = 78 + 2.4 * math.sin(elapsed / 3600) + 0.8 * math.sin(elapsed / 200)
    readings.append({"sensor_id": sensor["id"], "ts": minute.isoformat(),
                     "value": round(value, 3)})
    minute += timedelta(minutes=1)

inserted = 0
for offset in range(0, len(readings), 500):
    response = client.post("/api/readings/batch",
                           json={"readings": readings[offset:offset + 500]}, headers=headers)
    response.raise_for_status()
    inserted += response.json()["inserted"]
response = client.post("/api/rollup/run", json={"levels": ["1min", "1hour", "1day"]},
                       headers=headers)
response.raise_for_status()
print(f"Sensor #{sensor['id']}, inserted {inserted} readings; rollup: {response.json()}")
print(f"Open {base}/, {base}/readings and {base}/metrics")
