"""
Naive baseline: classic centralized "assign to nearest available robot"
fleet manager, with NO tokens, NO bidding, NO congestion awareness, NO
digital twin. This is what most existing systems do. Run this against the
same DEMO_TASKS and the same robot_agent processes (restarted with fresh
battery/position) to get a genuinely-measured comparison instead of an
assumed one.

Run: python baseline_allocator.py
(point robots' assignment listener at this script instead of FleetOptimizer,
 or run it standalone against a mocked robot list for a quick metrics diff)
"""
import asyncio
import math
import sys
import time

import httpx

sys.path.append("..")
from services.common.db import get_conn, now

TOKEN_MANAGER_URL = "http://localhost:8001"


async def get_robot_states():
    conn = get_conn()
    conn.close()
    # In this simplified baseline we read live state via the dashboard's
    # in-memory cache would be ideal; for a standalone metrics run, robots
    # publish their state over MQTT which this script can also subscribe to.
    # Kept intentionally simple: swap in your real robot registry here.
    return []


async def nearest_robot_assign(task, robots):
    """No congestion awareness, no battery reservation margin, no bidding -- 
    just literal straight-line nearest robot, exactly like a conventional
    fleet manager. No token is requested before entering an aisle either,
    which is why baseline runs will show token conflicts / stalls."""
    best = min(robots, key=lambda r: math.hypot(r["x"] - task["pickup_x"], r["y"] - task["pickup_y"]))
    return best


def log_metric(run_label, task_id, completion_time_s, idle_time_s, energy_used, conflicts_avoided):
    conn = get_conn()
    conn.execute("""INSERT INTO metrics_log (run_label, task_id, completion_time_s, idle_time_s,
                     energy_used, conflicts_avoided, ts) VALUES (?,?,?,?,?,?,?)""",
                 (run_label, task_id, completion_time_s, idle_time_s, energy_used, conflicts_avoided, now()))
    conn.close()


if __name__ == "__main__":
    print("This script is a template for the naive baseline used in your comparison chart.")
    print("For the hackathon demo, the fastest honest approach is:")
    print("  1) Run the full stack, execute run_scenario.py --mode nexus, record metrics_log rows.")
    print("  2) Restart robots fresh, temporarily bypass TokenManager/bidding in fleet_optimizer")
    print("     (set a BASELINE_MODE=1 env flag) so tasks go straight to nearest-robot with no")
    print("     token check, run the same DEMO_TASKS, and record those metrics_log rows too.")
    print("  3) Feed both sets into run_scenario.py --mode chart for a chart built on real numbers.")
