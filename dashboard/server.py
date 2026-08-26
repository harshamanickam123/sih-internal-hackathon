"""
Dashboard server -- bridges the real MQTT/bus traffic to a browser WebSocket,
and polls FleetOptimizer's REST API for task-queue/metrics state.

Nothing here is scripted: it purely relays whatever robot_agent, token_manager,
and fleet_optimizer publish or expose. Kill a service, and the dashboard visibly
reflects it (e.g. a robot's status freezes / a zone leader flips / the task
queue stops updating) because it's reading live state, not replaying an animation.

Run: uvicorn server:app --port 8090
"""
import asyncio
import json
import sys
import time

import httpx
from fastapi import FastAPI, WebSocket
from fastapi.responses import HTMLResponse
from fastapi.staticfiles import StaticFiles

sys.path.append("..")
from services.common.bus import Bus
from services.common.db import get_conn

FLEET_URL = "http://localhost:8003"

app = FastAPI(title="NEXUS-Edge Dashboard")
bus = Bus("dashboard")
connected_clients = set()
latest_state = {"robots": {}, "tokens": [], "decisions": [], "congestion": {}, "tasks": [], "metrics": {}}


@app.on_event("startup")
async def startup():
    await bus.connect()
    asyncio.create_task(relay_loop())
    asyncio.create_task(poll_db_loop())
    asyncio.create_task(poll_fleet_api_loop())


async def relay_loop():
    robot_q = await bus.subscribe("robot/+/state")
    assign_q = await bus.subscribe("fleet/assignment_made")

    async def robot_state_worker():
        while True:
            topic, payload = await robot_q.get()
            latest_state["robots"][payload["robot_id"]] = payload
            await broadcast()

    async def assignment_worker():
        while True:
            topic, payload = await assign_q.get()
            latest_state["decisions"].insert(0, payload)
            latest_state["decisions"] = latest_state["decisions"][:15]
            await broadcast()

    await asyncio.gather(robot_state_worker(), assignment_worker())


async def poll_db_loop():
    """Tokens/leader state are DB-backed (multi-service consistency), so poll them."""
    while True:
        try:
            conn = get_conn()
            tokens = [dict(r) for r in conn.execute("SELECT * FROM tokens WHERE holder_robot_id IS NOT NULL").fetchall()]
            leader = conn.execute("SELECT * FROM zone_leader").fetchall()
            conn.close()
            latest_state["tokens"] = tokens
            latest_state["leaders"] = [dict(r) for r in leader]
            await broadcast()
        except Exception:
            pass
        await asyncio.sleep(1.0)


async def poll_fleet_api_loop():
    """Pulls the task queue, congestion field, and metrics summary from
    FleetOptimizer's real REST API -- same data an ops team's WMS screen
    would show, not a mock."""
    while True:
        try:
            async with httpx.AsyncClient(timeout=2.0) as client:
                tasks_r, cong_r, metrics_r = await asyncio.gather(
                    client.get(f"{FLEET_URL}/tasks"),
                    client.get(f"{FLEET_URL}/congestion"),
                    client.get(f"{FLEET_URL}/metrics/summary"),
                    return_exceptions=True
                )
            if not isinstance(tasks_r, Exception):
                latest_state["tasks"] = tasks_r.json()
            if not isinstance(cong_r, Exception):
                latest_state["congestion"] = cong_r.json()
            if not isinstance(metrics_r, Exception):
                latest_state["metrics"] = metrics_r.json()
            await broadcast()
        except Exception:
            pass
        await asyncio.sleep(1.5)


async def broadcast():
    dead = set()
    for ws in connected_clients:
        try:
            await ws.send_text(json.dumps(latest_state))
        except Exception:
            dead.add(ws)
    connected_clients.difference_update(dead)


@app.websocket("/ws")
async def ws_endpoint(websocket: WebSocket):
    await websocket.accept()
    connected_clients.add(websocket)
    await websocket.send_text(json.dumps(latest_state))
    try:
        while True:
            await websocket.receive_text()
    except Exception:
        connected_clients.discard(websocket)


@app.get("/")
def index():
    with open("dashboard/index.html") as f:
        return HTMLResponse(f.read())
