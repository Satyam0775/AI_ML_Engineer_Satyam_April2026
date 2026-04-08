import csv
import json
import random
import os
from datetime import date, timedelta

SEED = 42
random.seed(SEED)

def generate_metrics():
    start_date = date(2026, 3, 25)
    rows = []

    for i in range(14):
        day = start_date + timedelta(days=i)

        rows.append({
            "date": day.isoformat(),
            "signup_conversion": round(0.32 - 0.005*i + random.uniform(-0.01,0.01),4),
            "dau_wau": round(0.48 - 0.004*i + random.uniform(-0.02,0.02),4),
            "d1_retention": round(0.62 - 0.01*i + random.uniform(-0.02,0.02),4),
            "d7_retention": round(0.28 + 0.005*i,4),
            "crash_rate": round(0.005 + 0.003*i,5),
            "api_latency_p95_ms": round(220 + 30*i,1),
            "payment_success_rate": round(0.978 - 0.006*i,4),
            "support_tickets": int(45 + 15*i),
            "feature_adoption": round(0.4 - 0.01*i,4),
            "churn_rate": round(0.018 + 0.003*i,4)
        })

    return rows

def generate_feedback():
    return [
        {"text": "App crashing frequently", "sentiment": "negative"},
        {"text": "Feature is good but slow", "sentiment": "neutral"},
        {"text": "Payment failed twice", "sentiment": "negative"},
        {"text": "Nice UI update", "sentiment": "positive"},
    ] * 10

def write_files():
    base = os.path.dirname(__file__)

    os.makedirs(base, exist_ok=True)

    metrics = generate_metrics()
    with open(os.path.join(base, "metrics.csv"), "w", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=metrics[0].keys())
        writer.writeheader()
        writer.writerows(metrics)

    with open(os.path.join(base, "feedback.json"), "w") as f:
        json.dump(generate_feedback(), f, indent=2)

    release_notes = "New dashboard feature launched with known risks in latency and crash."

    with open(os.path.join(base, "release_notes.txt"), "w") as f:
        f.write(release_notes)

if __name__ == "__main__":
    write_files()