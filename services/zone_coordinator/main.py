"""
ZoneCoordinator -- Innovation #4: Self-Healing Zone Leadership

Run TWO instances of this service (different ports) representing redundant
edge nodes. Each instance tries to acquire a lease-based leadership lock in
the shared DB. If the current leader stops sending heartbeats (e.g. you
kill -9 it during the demo), the standby instance takes over within a few
seconds and keeps serving zone status -- proving there's no single point
of failure, without needing a real distributed-systems library.

Run:
    uvicorn main:app --port 8002 --env NODE_ID=coord-A
    uvicorn main:app --port 8012 --env NODE_ID=coord-B
(or set NEXUS_NODE_ID env var before each uvicorn launch)
"""
import os
import sys
import time
import asyncio

from fastapi import FastAPI

sys.path.append("../..")
from services.common.db import get_conn, init_db, now

NODE_ID = os.environ.get("NEXUS_NODE_ID", f"coord-{os.getpid()}")
ZONE_GROUP = os.environ.get("NEXUS_ZONE_GROUP", "warehouse_main")
LEASE_TTL = 5.0  # seconds

app = FastAPI(title=f"NEXUS-Edge Zone Coordinator [{NODE_ID}]")


@app.on_event("startup")
async def startup():
    init_db(reset=False)
    asyncio.create_task(leadership_loop())


def _try_acquire_leadership(conn):
    t = now()
    row = conn.execute("SELECT * FROM zone_leader WHERE zone_group=?", (ZONE_GROUP,)).fetchone()
    if row is None:
        conn.execute("INSERT INTO zone_leader (zone_group, leader_id, lease_expires_at) VALUES (?,?,?)",
                     (ZONE_GROUP, NODE_ID, t + LEASE_TTL))
        return True
    if row["lease_expires_at"] < t or row["leader_id"] == NODE_ID:
        conn.execute("UPDATE zone_leader SET leader_id=?, lease_expires_at=? WHERE zone_group=?",
                     (NODE_ID, t + LEASE_TTL, ZONE_GROUP))
        return True
    return False


async def leadership_loop():
    """Runs forever: try to become/stay leader every 2s (lease renewal = heartbeat)."""
    while True:
        conn = get_conn()
        is_leader = _try_acquire_leadership(conn)
        conn.close()
        if is_leader:
            pass  # this instance is (still) the active zone leader
        await asyncio.sleep(2.0)


@app.get("/status")
def status():
    conn = get_conn()
    row = conn.execute("SELECT * FROM zone_leader WHERE zone_group=?", (ZONE_GROUP,)).fetchone()
    conn.close()
    is_leader = row is not None and row["leader_id"] == NODE_ID and row["lease_expires_at"] >= now()
    return {
        "node_id": NODE_ID,
        "zone_group": ZONE_GROUP,
        "is_leader": is_leader,
        "current_leader": row["leader_id"] if row else None,
        "lease_expires_at": row["lease_expires_at"] if row else None,
    }


@app.get("/health")
def health():
    return {"node_id": NODE_ID, "alive": True, "ts": now()}
