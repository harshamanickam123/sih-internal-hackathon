#!/usr/bin/env bash
# Launches the full NEXUS-Edge stack for a live demo.
# Usage: ./run_all.sh          (normal NEXUS-Edge mode)
#        BASELINE=1 ./run_all.sh   (naive baseline mode, for the comparison run)
set -e
mkdir -p logs
cd "$(dirname "$0")"

export NEXUS_BUS_MODE=${NEXUS_BUS_MODE:-mqtt}
export NEXUS_BASELINE_MODE=${BASELINE:-0}

echo "Starting Mosquitto broker (docker compose)..."
docker compose up -d mosquitto 2>/dev/null || echo "  (docker not available -- falling back to in-process bus)"

python services/common/db.py

echo "Starting TokenManager (:8001)..."
(cd services/token_manager && uvicorn main:app --port 8001 > ../../logs/token_manager.log 2>&1 &)

echo "Starting ZoneCoordinator leader (:8002)..."
(cd services/zone_coordinator && NEXUS_NODE_ID=coord-A uvicorn main:app --port 8002 > ../../logs/coord_a.log 2>&1 &)

echo "Starting ZoneCoordinator standby (:8012)..."
(cd services/zone_coordinator && NEXUS_NODE_ID=coord-B uvicorn main:app --port 8012 > ../../logs/coord_b.log 2>&1 &)

echo "Starting FleetOptimizer (:8003) [BASELINE_MODE=$NEXUS_BASELINE_MODE]..."
(cd services/fleet_optimizer && uvicorn main:app --port 8003 > ../../logs/fleet_optimizer.log 2>&1 &)

sleep 2

echo "Starting 4 robot agents..."
(cd services/robot_agent && python agent.py --id R1 --x 1 --y 1 --battery 90 --payload_cap 6  > ../../logs/robot_R1.log 2>&1 &)
(cd services/robot_agent && python agent.py --id R2 --x 9 --y 1 --battery 65 --payload_cap 10 > ../../logs/robot_R2.log 2>&1 &)
(cd services/robot_agent && python agent.py --id R3 --x 16 --y 5 --battery 40 --payload_cap 8 > ../../logs/robot_R3.log 2>&1 &)
(cd services/robot_agent && python agent.py --id R4 --x 2 --y 9 --battery 85 --payload_cap 5  > ../../logs/robot_R4.log 2>&1 &)

sleep 1
echo "Starting Dashboard (:8090)..."
(cd dashboard && uvicorn server:app --port 8090 > ../logs/dashboard.log 2>&1 &)

echo ""
echo "All services launched. Open http://localhost:8090 for the live dashboard."
echo "Logs are in ./logs/. Run './stop_all.sh' (or taskkill /F /IM python.exe /T on Windows) to stop everything."
echo ""
echo "To run the demo scenario:  python scenario/run_scenario.py --mode nexus"
echo "To test failover: find coord-A's PID (ps aux | grep coord-A) and 'kill -9' it, watch the dashboard's leader panel flip to coord-B."
