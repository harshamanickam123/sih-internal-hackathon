"""
NEXUS-Edge Robot Agent.

This process stands in for a physical AMR. It is NOT a game sprite:
- Pose is updated using real differential-drive kinematics integration.
- Battery drains using a real energy model (base draw + motion + payload).
- The robot independently decides whether to accept a task bid, whether it
  has enough reserved energy, and must REQUEST a token from TokenManager
  before entering a restricted zone -- exactly like it would need to call
  a real TokenManager microservice on a physical deployment.
- Safety layer (max speed, min battery, emergency stop) is deterministic
  and cannot be overridden by the higher-level task/route logic.

Run multiple copies, one per robot:
    python agent.py --id R1 --x 0 --y 0 --battery 95 --payload_cap 5
    python agent.py --id R2 --x 1 --y 0 --battery 60 --payload_cap 8
"""
import argparse
import asyncio
import json
import math
import random
import sys
import time
import httpx

sys.path.append("..")
from common.bus import Bus

TOKEN_MANAGER_URL = "http://localhost:8001"
FLEET_OPTIMIZER_URL = "http://localhost:8003"

TICK_HZ = 5
MAX_SPEED = 0.6          # m/s (simulated units/s)
EMERGENCY_MIN_BATTERY = 8.0   # % - hard safety floor, AI cannot override
BASE_DRAIN_PER_TICK = 0.015
MOVE_DRAIN_PER_UNIT = 0.08
PAYLOAD_DRAIN_MULT = 0.02


class RobotAgent:
    def __init__(self, robot_id, x, y, battery, payload_cap):
        self.id = robot_id
        self.x, self.y, self.theta = x, y, 0.0
        self.battery = battery
        self.payload_cap = payload_cap
        self.status = "IDLE"
        self.current_task = None
        self.current_zone = None
        self.route = []          # list of (x,y) waypoints
        self.held_token_zone = None
        self.online = True
        self.bus = Bus(f"robot-{robot_id}")

    # ---------------- Safety layer (deterministic, non-AI) ----------------
    def safety_ok_to_move(self):
        if self.battery <= EMERGENCY_MIN_BATTERY:
            return False
        if not self.online:
            return False
        return True

    # ---------------- Energy model ----------------
    def energy_reserve_check(self, distance_estimate):
        """Battery reservation: mission + return + emergency reserve."""
        mission_energy = distance_estimate * MOVE_DRAIN_PER_UNIT * (1 + PAYLOAD_DRAIN_MULT * self._payload_now())
        return_energy = distance_estimate * MOVE_DRAIN_PER_UNIT * 0.6   # approx return trip
        emergency_reserve = EMERGENCY_MIN_BATTERY
        required = mission_energy + return_energy + emergency_reserve
        return (self.battery - required), required

    def _payload_now(self):
        return self.payload_cap if self.current_task else 0

    # ---------------- Kinematics ----------------
    def step_motion(self, dt):
        if not self.route or not self.safety_ok_to_move():
            self.status = "IDLE" if not self.route else self.status
            return
        target = self.route[0]
        dx, dy = target[0] - self.x, target[1] - self.y
        dist = math.hypot(dx, dy)
        if dist < 0.05:
            self.route.pop(0)
            return
        self.theta = math.atan2(dy, dx)
        step = min(MAX_SPEED * dt, dist)
        self.x += math.cos(self.theta) * step
        self.y += math.sin(self.theta) * step
        drained = BASE_DRAIN_PER_TICK + step * MOVE_DRAIN_PER_UNIT * (1 + PAYLOAD_DRAIN_MULT * self._payload_now())
        self.battery = max(0.0, self.battery - drained)
        self.status = "MOVING"

    # ---------------- Token protocol ----------------
    async def request_zone_token(self, zone_id, direction="N-S"):
        async with httpx.AsyncClient(timeout=3.0) as client:
            try:
                r = await client.post(f"{TOKEN_MANAGER_URL}/tokens/request", json={
                    "zone_id": zone_id, "robot_id": self.id, "direction": direction, "ttl": 8
                })
                return r.json()
            except Exception as e:
                return {"granted": False, "reason": f"token_manager_unreachable: {e}"}

    async def release_zone_token(self, zone_id):
        async with httpx.AsyncClient(timeout=3.0) as client:
            try:
                await client.post(f"{TOKEN_MANAGER_URL}/tokens/release", json={
                    "zone_id": zone_id, "robot_id": self.id
                })
            except Exception:
                pass

    async def enter_restricted_zone(self, zone_id):
        self.status = "WAITING_TOKEN"
        for attempt in range(20):
            resp = await self.request_zone_token(zone_id)
            if resp.get("granted"):
                self.held_token_zone = zone_id
                self.current_zone = zone_id
                self.status = "MOVING"
                return True
            await asyncio.sleep(0.5)
        self.status = "BLOCKED"
        return False

    # ---------------- Task lifecycle ----------------
    async def try_accept_task(self, task):
        dist = math.hypot(task["pickup_x"] - self.x, task["pickup_y"] - self.y) + \
               math.hypot(task["drop_x"] - task["pickup_x"], task["drop_y"] - task["pickup_y"])
        if task["payload_kg"] > self.payload_cap:
            return None
        remaining, required = self.energy_reserve_check(dist)
        if remaining < 0:
            return None  # battery reservation rule blocks this bid
        eta = dist / MAX_SPEED
        bid_cost = (
            0.4 * dist +
            0.3 * eta +
            0.2 * required +          # energy risk
            0.1 * (0 if remaining > 20 else (20 - remaining))  # low-battery penalty
        )
        return {"robot_id": self.id, "cost": bid_cost, "distance": dist, "eta": eta,
                "battery_after_est": remaining}

    async def execute_task(self, task):
        self.status = "TASK_ACTIVE"
        self.current_task = task["task_id"]
        self.route = [(task["pickup_x"], task["pickup_y"]), (task["drop_x"], task["drop_y"])]

        # request tokens for any restricted zone on the route (simplified: one zone tag on task)
        zone = task.get("restricted_zone")
        if zone:
            ok = await self.enter_restricted_zone(zone)
            if not ok:
                self.status = "BLOCKED"
                self.current_task = None
                return False

        while self.route:
            self.step_motion(1.0 / TICK_HZ)
            await asyncio.sleep(1.0 / TICK_HZ)
            if not self.safety_ok_to_move():
                self.status = "EMERGENCY_STOP"
                break

        if zone:
            await self.release_zone_token(zone)
            self.held_token_zone = None
            self.current_zone = None

        self.status = "IDLE"
        completed_task_id = task["task_id"]
        self.current_task = None
        await self.bus.publish("fleet/task_complete", {
            "task_id": completed_task_id, "robot_id": self.id, "battery_pct": self.battery
        })
        return True

    # ---------------- Main loop ----------------
    async def heartbeat_loop(self):
        while True:
            try:
                await self.bus.publish(f"robot/{self.id}/state", {
                    "robot_id": self.id, "x": round(self.x, 2), "y": round(self.y, 2),
                    "theta": round(self.theta, 2), "battery_pct": round(self.battery, 1),
                    "status": self.status, "current_task": self.current_task,
                    "current_zone": self.current_zone, "online": self.online
                })
            except Exception as e:
                print(f"[{self.id}] heartbeat error (non-fatal): {e}", flush=True)
            await asyncio.sleep(0.5)

    async def bid_listener_loop(self):
        """Subscribes to fleet/task_announce and submits bids to FleetOptimizer."""
        q = await self.bus.subscribe("fleet/task_announce")
        while True:
            try:
                topic, payload = await q.get()
                task = payload.get("task")
                if not task:
                    continue
                bid = await self.try_accept_task(task)
                if bid:
                    async with httpx.AsyncClient(timeout=3.0) as client:
                        try:
                            await client.post(f"{FLEET_OPTIMIZER_URL}/tasks/{task['task_id']}/bid", json=bid)
                        except Exception as e:
                            print(f"[{self.id}] could not reach FleetOptimizer to bid (non-fatal): {e}", flush=True)
            except Exception as e:
                print(f"[{self.id}] bid_listener error (non-fatal, continuing): {e}", flush=True)

    async def assignment_listener_loop(self):
        q = await self.bus.subscribe(f"robot/{self.id}/assign")
        while True:
            try:
                topic, payload = await q.get()
                task = payload.get("task")
                if task:
                    await self.execute_task(task)
            except Exception as e:
                print(f"[{self.id}] assignment_listener error (non-fatal, continuing): {e}", flush=True)
                self.status = "IDLE"
                self.current_task = None

    async def run(self):
        await self.bus.connect()
        # return_exceptions=True is critical: without it, ANY unhandled error in
        # one loop (heartbeat/bidding/task execution) kills asyncio.gather and
        # silently terminates the whole robot process -- which is why the fleet
        # would "go quiet" after one run. Now a single bad task can't kill the robot.
        await asyncio.gather(
            self.heartbeat_loop(),
            self.bid_listener_loop(),
            self.assignment_listener_loop(),
            return_exceptions=True,
        )


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--id", required=True)
    ap.add_argument("--x", type=float, default=random.uniform(0, 5))
    ap.add_argument("--y", type=float, default=random.uniform(0, 5))
    ap.add_argument("--battery", type=float, default=random.uniform(50, 95))
    ap.add_argument("--payload_cap", type=float, default=10.0)
    args = ap.parse_args()

    agent = RobotAgent(args.id, args.x, args.y, args.battery, args.payload_cap)
    asyncio.run(agent.run())


if __name__ == "__main__":
    main()
