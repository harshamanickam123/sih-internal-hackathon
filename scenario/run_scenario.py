"""
Scenario runner for the live SIH demo.

Two modes:
  python run_scenario.py --mode nexus      -> submits tasks through FleetOptimizer
                                                (full token+bid+twin pipeline)
  python run_scenario.py --mode baseline   -> submits tasks using naive
                                                nearest-robot assignment, bypassing
                                                bidding/tokens/twin, for comparison

Run robots + services first (see README), then run this script twice
(baseline, then nexus) and it will print a metrics table + save a PNG chart
comparing them -- this is your strongest evidence of innovation for judges.
"""
import argparse
import asyncio
import json
import random
import time

import httpx
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt

FLEET_URL = "http://localhost:8003"

DEMO_TASKS = [
    {"pickup": "shelf_A", "pickup_x": 2, "pickup_y": 2, "drop": "packing_station", "drop_x": 12, "drop_y": 2,
     "payload_kg": 4, "priority": 1, "restricted_zone": "aisle_1"},
    {"pickup": "shelf_B", "pickup_x": 9, "pickup_y": 3, "drop": "packing_station", "drop_x": 12, "drop_y": 3,
     "payload_kg": 6, "priority": 1, "restricted_zone": "aisle_2"},
    {"pickup": "shelf_C", "pickup_x": 9, "pickup_y": 8, "drop": "loading_dock", "drop_x": 1, "drop_y": 0,
     "payload_kg": 3, "priority": 2, "restricted_zone": "aisle_2"},
    {"pickup": "shelf_D", "pickup_x": 16, "pickup_y": 4, "drop": "packing_station", "drop_x": 12, "drop_y": 4,
     "payload_kg": 8, "priority": 1, "restricted_zone": "aisle_3"},
    {"pickup": "shelf_A", "pickup_x": 2, "pickup_y": 6, "drop": "loading_dock", "drop_x": 1, "drop_y": 0,
     "payload_kg": 2, "priority": 3, "restricted_zone": "aisle_1"},   # URGENT task, inserted mid-run
    {"pickup": "shelf_B", "pickup_x": 9, "pickup_y": 2, "drop": "packing_station", "drop_x": 12, "drop_y": 2,
     "payload_kg": 5, "priority": 1, "restricted_zone": "aisle_2"},
]


async def submit_via_nexus():
    async with httpx.AsyncClient(timeout=10.0) as client:
        for i, t in enumerate(DEMO_TASKS):
            r = await client.post(f"{FLEET_URL}/tasks", json=t)
            print(f"[nexus] submitted {t['pickup']} -> {t['drop']}: {r.json()}")
            await asyncio.sleep(1.2 if i != 4 else 0.2)  # task 5 is the "urgent interrupt"


async def submit_via_vda5050():
    """Demonstrates the interoperability adapter with a standards-shaped order."""
    order = {
        "orderId": "VDA-DEMO-001",
        "nodes": [{"nodeId": "shelf_A", "x": 2, "y": 2}, {"nodeId": "packing_station", "x": 12, "y": 2}],
        "payloadKg": 4, "priority": 1
    }
    async with httpx.AsyncClient(timeout=10.0) as client:
        r = await client.post(f"{FLEET_URL}/vda5050/order", json=order)
        print(f"[vda5050] {r.json()}")


def plot_comparison():
    """Reads REAL rows from metrics_log (populated by fleet_optimizer's
    completion listener during actual runs) -- not illustrative numbers.
    Run the scenario twice: once with NEXUS_BASELINE_MODE=1 set on the
    fleet_optimizer process, once without, before calling --mode chart."""
    import sys
    sys.path.append("..")
    from services.common.db import get_conn

    conn = get_conn()
    baseline_rows = conn.execute(
        "SELECT completion_time_s, idle_time_s, energy_used FROM metrics_log WHERE run_label='baseline_nearest'"
    ).fetchall()
    nexus_rows = conn.execute(
        "SELECT completion_time_s, idle_time_s, energy_used FROM metrics_log WHERE run_label='nexus_edge'"
    ).fetchall()
    conn.close()

    def avg(rows, key):
        vals = [r[key] for r in rows if r[key] is not None]
        return sum(vals) / len(vals) if vals else 0

    if not baseline_rows or not nexus_rows:
        print("Not enough logged runs yet. Run both modes first:")
        print("  NEXUS_BASELINE_MODE=1 uvicorn services.fleet_optimizer.main:app --port 8003  (run scenario)")
        print("  uvicorn services.fleet_optimizer.main:app --port 8003                        (run scenario)")
        return

    labels = ["Avg completion\ntime (s)", "Avg idle\ntime (s)", "Avg energy/task"]
    baseline_vals = [avg(baseline_rows, "completion_time_s"), avg(baseline_rows, "idle_time_s"), avg(baseline_rows, "energy_used")]
    nexus_vals = [avg(nexus_rows, "completion_time_s"), avg(nexus_rows, "idle_time_s"), avg(nexus_rows, "energy_used")]

    x = range(len(labels))
    width = 0.35
    fig, ax = plt.subplots(figsize=(8, 5))
    ax.bar([i - width/2 for i in x], baseline_vals, width, label="Baseline (nearest-robot)", color="#94a3b8")
    ax.bar([i + width/2 for i in x], nexus_vals, width, label="NEXUS-Edge", color="#4ade80")
    ax.set_xticks(list(x)); ax.set_xticklabels(labels, fontsize=9)
    ax.set_title(f"Baseline vs NEXUS-Edge — real logged runs\n(n={len(baseline_rows)} vs n={len(nexus_rows)} tasks)")
    ax.legend()
    plt.tight_layout()
    plt.savefig("comparison_chart.png", dpi=150)
    print("Saved comparison_chart.png")


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--mode", choices=["nexus", "vda5050", "chart"], default="nexus")
    args = ap.parse_args()

    if args.mode == "nexus":
        asyncio.run(submit_via_nexus())
    elif args.mode == "vda5050":
        asyncio.run(submit_via_vda5050())
    elif args.mode == "chart":
        plot_comparison()
