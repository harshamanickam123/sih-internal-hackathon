# 🤖 NEXUS-Edge
### Edge-AI Based Distributed Fleet Coordination for Autonomous Mobile Robots (AMRs) in Smart Warehouses

**Smart India Hackathon 2026 — Problem Statement SIH26123**

**TEAM: cipherYantra**

[![Status](https://img.shields.io/badge/status-in--development-yellow)]()
[![SIH](https://img.shields.io/badge/SIH-2026-orange)]()
[![License](https://img.shields.io/badge/license-MIT-blue)]()

---

## 📌 Table of Contents

1. [Problem Statement](#-problem-statement)
2. [The Existing Approach — And Why It Falls Short](#-the-existing-approach--and-why-it-falls-short)
3. [Our Solution — NEXUS-Edge](#-our-solution--nexus-edge)
4. [What Makes It Innovative](#-what-makes-it-innovative)
5. [System Architecture](#-system-architecture)
6. [Simulating Hardware in Software](#-simulating-hardware-in-software)
7. [Tech Stack](#-tech-stack)
8. [Workflow](#-workflow)
9. [Project Phases & Current Progress](#-project-phases--current-progress)
10. [Repository Structure](#-repository-structure)
11. [Getting Started](#-getting-started)
12. [Demo Scenario](#-demo-scenario)
13. [Impact & Feasibility](#-impact--feasibility)
14. [Team cipherYantra](#-team-cipheryantra)

---

## 🧩 Problem Statement

**SIH26123** calls for a system that solves multi-robot traffic and task coordination inside a shared warehouse/industrial floor — where a fleet of Autonomous Mobile Robots (AMRs) must:

- Avoid collisions and deadlocks at shared aisles/junctions
- Allocate incoming tasks efficiently across the fleet
- Keep operating even when individual robots or coordination nodes fail
- Do all of this in real time, at scale, without a human dispatcher in the loop

---

## ⚙️ The Existing Approach — And Why It Falls Short

Most current AMR fleet managers (commercial and academic) rely on:

| Existing Approach | Limitation |
|---|---|
| **Centralized fleet manager** (single master server assigns every task/route) | Single point of failure — if the server goes down, the entire fleet stalls |
| **Static traffic rules** (fixed priority robot, fixed one-way aisles) | Cannot adapt to real-time congestion; creates bottlenecks during peak load |
| **Nearest-robot task assignment** | Ignores battery state, downstream congestion, and future consequences of the assignment — locally optimal, globally wasteful |
| **Reactive collision avoidance only** | Robots resolve conflicts *after* they meet at a junction, causing stop-and-wait delays instead of preventing the conflict |
| **No graceful degradation** | A crashed coordinator or lost robot typically halts the whole cell rather than failing over |

These systems work in simple, low-density layouts but degrade sharply as robot count and aisle contention grow — which is exactly the scenario SIH26123 is targeting.

---

## 🚀 Our Solution — NEXUS-Edge

**NEXUS-Edge** is a decentralized, self-healing fleet coordination layer that sits between the warehouse management system and the robots. Instead of one master brain, it uses:

- **Right-of-way tokens** for shared zones (aisles/junctions) instead of static rules — prevents conflicts *before* they happen rather than resolving them after
- **Congestion-aware bidding** — every robot bids for a task using a cost function that factors in distance, battery, and *real-time predicted congestion*, not just proximity
- **A counterfactual digital twin** — before committing a task to a robot, the system fast-forwards 2–3 candidate futures in a shadow simulation and picks the one with the best predicted outcome, discarding the rest
- **Redundant, self-electing zone coordinators** — if a coordinator node dies mid-operation, a standby takes leadership within seconds with zero manual intervention
- **Battery-aware reservation logic** — robots refuse tasks that would strand them below a safe return-to-charge threshold
- **A VDA5050-compliant interoperability layer** — so the system isn't locked to one robot vendor

---

## 💡 What Makes It Innovative

| Existing Solutions Do | NEXUS-Edge Does Instead |
|---|---|
| Centralized single point of control | Fully decentralized, leader-elected coordination — no single point of failure |
| Assign tasks by nearest-robot / greedy cost | Assign tasks by **simulated future outcome** via a live digital twin, not just current state |
| Static or manually configured aisle priority | **Dynamic tokens** issued and expired in real time based on live occupancy |
| Detect and resolve collisions reactively | **Prevent** conflicts proactively through token-gated zone entry |
| Assume infrastructure never fails | **Deliberately tested self-healing** — coordinator failover is a first-class, demonstrable feature |
| Vendor-locked robot protocols | Open **VDA5050** adapter for multi-vendor interoperability |

The differentiator judges should notice: this is not a smarter path-planner bolted onto an existing architecture — it changes *how the fleet makes decisions*, using prediction and redundancy as core primitives rather than afterthoughts.

---

## 🏗 System Architecture

```
                     ┌────────────────────┐
                     │   Live Dashboard     │  (WebSocket, real-time)
                     └─────────▲───────────┘
                               │
        ┌──────────────────────────────────────────┐
        │        FleetOptimizer (FastAPI)            │
        │  - congestion-aware bidding                │
        │  - counterfactual digital twin scoring      │
        │  - VDA5050 order translation                │
        └───────┬───────────────────────┬────────────┘
                │                       │
     ┌──────────▼─────────┐   ┌─────────▼──────────┐
     │  ZoneCoordinator A   │   │  ZoneCoordinator B   │  ← leader-elected pair
     │  (active leader)     │   │  (hot standby)        │
     └──────────┬──────────┘   └─────────┬───────────┘
                │        MQTT topics                  │
   ┌────────────┼────────────┬────────────┼───────────┐
   ▼             ▼            ▼            ▼           ▼
 Robot-1      Robot-2      Robot-3      Robot-4    DigitalTwin
 (process)    (process)    (process)    (process)  (shadow copy,
                                                     N sec ahead)
```

Every arrow in this diagram is a **real network call** (MQTT publish/subscribe or HTTP) — nothing here is scripted or pre-recorded. Traffic can be inspected live with MQTT Explorer or Wireshark during a demo.

---

## 🔧 Simulating Hardware in Software

Because physical AMR hardware wasn't available for the prototype phase, we did **not** fake the hardware layer with a game engine or scripted animation. Instead, each simulated robot is a genuine independent software agent that behaves exactly like a real AMR would, at the protocol level:

- Each robot runs as its **own OS process**, with its own internal state machine — not a sprite or object inside a single game loop
- **Real differential-drive kinematics**: position (x, y, θ) is updated every tick through actual odometry-integration math, the same equations used on real robot firmware
- **Real battery-drain modeling**: battery level decreases as a function of speed and load, and robots genuinely refuse tasks once a safety threshold is crossed
- **Real protocol traffic**: robots publish/subscribe over MQTT (the same class of protocol used on physical AMR fleets), so the coordination logic never knows or cares whether it's talking to physical wheels or a simulated motor loop
- **Real persistence**: right-of-way tokens, task history, and leadership state are stored in an actual database — verifiable live with a direct query, not asserted in a slide

In short: **the only thing simulated is the physical motion of the wheels.** The coordination intelligence — tokens, bidding, the digital twin, failover — is 100% the same code that would run against real hardware, which means this prototype is a direct precursor to a hardware deployment, not a disconnected demo.

---

## 🧰 Tech Stack

| Layer | Technology | Purpose |
|---|---|---|
| Robot agent | Python + asyncio | Independent per-robot process, real kinematics + battery model |
| Messaging backbone | MQTT (Mosquitto) | Real-time pub/sub between robots and coordinators |
| Coordination services | FastAPI (Python) | TokenManager, ZoneCoordinator, FleetOptimizer microservices |
| Data persistence | SQLite / PostgreSQL | Token ledger, task history, leadership state |
| Digital twin | Python (in-process shadow simulation) | Fast-forwards candidate futures to score task assignments |
| Predictive congestion model | Weighted moving average / lightweight regression | Forecasts zone congestion for bidding |
| Dashboard | HTML/JS + WebSocket + Canvas/SVG | Live visualization driven purely by backend state |
| Interoperability | VDA5050 REST adapter | Vendor-agnostic order translation |
| Metrics (optional) | Prometheus + Grafana | Live throughput/latency/conflict-avoidance stats |

---

## 🔄 Workflow

1. **Task ingestion** — A new task (e.g., "move pallet from Zone A to Zone D") arrives at the FleetOptimizer.
2. **Bidding** — Every idle/eligible robot computes a cost score using distance, battery, and live congestion, and submits a bid.
3. **Digital twin evaluation** — FleetOptimizer fast-forwards the top candidate assignments in a shadow simulation and picks the option with the best predicted outcome.
4. **Task assignment** — The winning robot is assigned the task; the decision (and rejected alternatives) is logged for transparency.
5. **Token-gated movement** — As the robot approaches a shared zone/aisle, it requests a right-of-way token from ZoneCoordinator. Entry is only granted if the zone is free.
6. **Live congestion feedback** — Zone occupancy is continuously pushed back into the congestion model, influencing future bids.
7. **Failure handling** — If the active ZoneCoordinator goes down, the standby detects the missed heartbeat and takes over leadership within seconds, with zero task loss.
8. **Dashboard reflection** — All of the above is streamed to the live dashboard in real time via WebSocket.

---

## 📊 Project Phases & Current Progress

| Phase | Description | Status |
|---|---|---|
| **Phase 1 — Research & Ideation** | Problem analysis, literature/market review of existing fleet managers, solution design | ✅ Completed |
| **Phase 2 — Architecture & Tech Stack Finalization** | Service boundaries, protocol choices, data model design | ✅ Completed |
| **Phase 3 — Core Prototype Build** | Robot agent, TokenManager, ZoneCoordinator, FleetOptimizer, basic dashboard | ✅ Completed  |
| **Phase 4 — Digital Twin & Self-Healing** | Counterfactual scoring engine, leader election, live failover | 🔄 In Progress |
| **Phase 5 — Interoperability & Metrics** | VDA5050 adapter, Prometheus/Grafana integration, baseline-vs-NEXUS comparison | 🔄 In Progress |
| **Phase 6 — Demo Hardening & Presentation** | End-to-end scenario scripting, rehearsal, pitch deck | 🔄 In Progress |
---

## 📁 Repository Structure

```
nexus-edge/
├── services/
│   ├── robot_agent/         # Per-robot process: kinematics, battery, safety layer
│   ├── token_manager/       # Right-of-way token grant/deny/expire logic
│   ├── zone_coordinator/    # Leader-elected coordination, heartbeat-based failover
│   └── fleet_optimizer/     # Bidding, digital twin scoring, VDA5050 adapter
├── dashboard/                # Live WebSocket-fed visualization
├── scenario/
│   └── run_scenario.py       # Scripted demo run + baseline comparison chart
├── run_all.sh                 # One-command startup for all services
├── requirements.txt
└── README.md
```

---

## ▶️ Getting Started

```bash
# 1. Clone the repository
git clone https://github.com/<your-username>/nexus-edge.git
cd nexus-edge

# 2. Install dependencies
pip install -r requirements.txt --break-system-packages

# 3. Start Mosquitto (MQTT broker) in its own terminal
mosquitto -v

# 4. Start all NEXUS-Edge services
./run_all.sh

# 5. Open the live dashboard
http://localhost:8080
```

---

## 🎬 Demo Scenario

The scripted demo (`scenario/run_scenario.py`) walks through:

1. Four robots operating normally, bidding for tasks
2. A deliberately blocked aisle, showing token-gated wait behavior
3. A robot approaching low battery, refusing a task it can't safely complete
4. **A live `kill -9` of the active ZoneCoordinator** — the standby takes over within seconds, dashboard reflects the leadership change automatically
5. An urgent task injected mid-run, showing real-time digital-twin re-evaluation
6. A generated **baseline vs. NEXUS-Edge** comparison chart (throughput, average wait time, conflicts avoided) built from logged metrics — not assumed numbers

---

## 📈 Impact & Feasibility

- **Feasibility**: Built entirely on open protocols (MQTT, VDA5050) and open-source components — no proprietary hardware or paid infrastructure required to prototype or pilot.
- **Scalability**: Decentralized coordination means adding robots doesn't create a bottleneck at a single master server.
- **Real-world transferability**: Because the coordination logic is protocol-driven rather than hardcoded to a simulation, the exact same services can be pointed at physical AMRs with no architectural change — only the robot agent's kinematics layer would be replaced by real motor drivers.
- **Resilience**: Demonstrated self-healing (coordinator failover) directly addresses the uptime concerns that make warehouses hesitant to adopt decentralized systems.

---

## 👥 Team cipherYantra

| Name | Role |
|---|---|
| *HARSHAVARDHINI N* | Team Lead |
| *DHAARANI S* | Backend / Coordination Services |
| *ARAVIND SREESANTH S* | Robot Agent & Simulation |
| *DHEENADHAYALAN S* | Dashboard & Visualization |
| *JASHWANTH K* | Digital Twin & Predictive Modeling |
| *LINGESHWAR A* | Documentation & Presentation |

---

## 📄 License

This project is submitted for **Smart India Hackathon 2026** under Problem Statement **SIH26123**.

