#!/usr/bin/env bash
# Stops all NEXUS-Edge services. Works in Git Bash on Windows (uses taskkill)
# and in native Linux/Mac bash (uses pkill).
if command -v pkill >/dev/null 2>&1; then
    pkill -f uvicorn 2>/dev/null
    pkill -f agent.py 2>/dev/null
    echo "Stopped all services (pkill)."
elif command -v taskkill >/dev/null 2>&1; then
    taskkill //F //IM python.exe //T 2>/dev/null
    echo "Stopped all Python processes (taskkill). Note: this stops ALL python.exe processes on your machine, not just NEXUS-Edge."
else
    echo "Could not find pkill or taskkill. Stop the processes manually via Task Manager (Windows) or 'kill <pid>'."
fi
