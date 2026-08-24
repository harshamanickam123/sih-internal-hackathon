-- NEXUS-Edge core schema (SQLite for prototype; swap to Postgres+PostGIS for production)

CREATE TABLE IF NOT EXISTS tokens (
    zone_id         TEXT PRIMARY KEY,
    holder_robot_id TEXT,
    issued_at       REAL,
    expires_at      REAL,
    direction       TEXT,
    lease_id        TEXT
);

CREATE TABLE IF NOT EXISTS token_log (
    id              INTEGER PRIMARY KEY AUTOINCREMENT,
    zone_id         TEXT,
    robot_id        TEXT,
    action          TEXT,       -- REQUEST / GRANT / DENY / RELEASE / EXPIRE / REVOKE
    ts              REAL
);

CREATE TABLE IF NOT EXISTS tasks (
    task_id         TEXT PRIMARY KEY,
    pickup          TEXT,
    dropoff         TEXT,
    payload_kg      REAL,
    deadline_ts     REAL,
    priority        INTEGER,
    status          TEXT,       -- PENDING / ASSIGNED / IN_PROGRESS / DONE / FAILED
    assigned_robot  TEXT,
    created_at      REAL,
    assigned_at     REAL,
    completed_at    REAL,
    assignment_reason TEXT
);

CREATE TABLE IF NOT EXISTS robot_state (
    robot_id        TEXT PRIMARY KEY,
    x               REAL,
    y               REAL,
    theta           REAL,
    battery_pct     REAL,
    payload_capacity_kg REAL,
    status          TEXT,       -- IDLE / MOVING / WAITING_TOKEN / CHARGING / TASK_ACTIVE / OFFLINE
    current_task    TEXT,
    current_zone    TEXT,
    last_heartbeat  REAL
);

CREATE TABLE IF NOT EXISTS zone_leader (
    zone_group      TEXT PRIMARY KEY,
    leader_id       TEXT,
    lease_expires_at REAL
);

CREATE TABLE IF NOT EXISTS metrics_log (
    id              INTEGER PRIMARY KEY AUTOINCREMENT,
    run_label       TEXT,        -- 'baseline_fcfs' / 'baseline_nearest' / 'nexus_edge'
    task_id         TEXT,
    completion_time_s REAL,
    idle_time_s     REAL,
    energy_used     REAL,
    conflicts_avoided INTEGER,
    ts              REAL
);
