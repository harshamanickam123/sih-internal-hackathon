"""
TokenManager -- Innovation #1: Digital Right-of-Way Tokens

Robots must hold a token before entering a restricted shared resource
(narrow aisle, intersection, charging bay). This prevents conflicts
BEFORE motion begins, instead of only reacting once robots are already
moving toward each other.

Run: uvicorn main:app --port 8001
"""
import sys
import time
import uuid

from fastapi import FastAPI
from pydantic import BaseModel

sys.path.append("../..")
from services.common.db import get_conn, init_db, now

app = FastAPI(title="NEXUS-Edge Token Manager")


class TokenRequest(BaseModel):
    zone_id: str
    robot_id: str
    direction: str = "N-S"
    ttl: float = 8.0


class TokenRelease(BaseModel):
    zone_id: str
    robot_id: str


@app.on_event("startup")
def startup():
    init_db(reset=False)


def _expire_stale_tokens(conn):
    t = now()
    stale = conn.execute("SELECT * FROM tokens WHERE expires_at IS NOT NULL AND expires_at < ?", (t,)).fetchall()
    for row in stale:
        conn.execute("UPDATE tokens SET holder_robot_id=NULL, issued_at=NULL, expires_at=NULL, lease_id=NULL WHERE zone_id=?",
                     (row["zone_id"],))
        conn.execute("INSERT INTO token_log (zone_id, robot_id, action, ts) VALUES (?,?,?,?)",
                     (row["zone_id"], row["holder_robot_id"], "EXPIRE", t))


@app.post("/tokens/request")
def request_token(req: TokenRequest):
    conn = get_conn()
    _expire_stale_tokens(conn)
    conn.execute("INSERT INTO token_log (zone_id, robot_id, action, ts) VALUES (?,?,?,?)",
                 (req.zone_id, req.robot_id, "REQUEST", now()))

    row = conn.execute("SELECT * FROM tokens WHERE zone_id=?", (req.zone_id,)).fetchone()
    if row is None:
        conn.execute("INSERT INTO tokens (zone_id, holder_robot_id, issued_at, expires_at, direction, lease_id) VALUES (?,?,?,?,?,?)",
                     (req.zone_id, None, None, None, None, None))
        row = conn.execute("SELECT * FROM tokens WHERE zone_id=?", (req.zone_id,)).fetchone()

    if row["holder_robot_id"] is None or row["holder_robot_id"] == req.robot_id:
        lease_id = str(uuid.uuid4())[:8]
        t = now()
        conn.execute("""UPDATE tokens SET holder_robot_id=?, issued_at=?, expires_at=?, direction=?, lease_id=?
                         WHERE zone_id=?""",
                     (req.robot_id, t, t + req.ttl, req.direction, lease_id, req.zone_id))
        conn.execute("INSERT INTO token_log (zone_id, robot_id, action, ts) VALUES (?,?,?,?)",
                     (req.zone_id, req.robot_id, "GRANT", t))
        conn.close()
        return {"granted": True, "zone_id": req.zone_id, "expires_at": t + req.ttl, "lease_id": lease_id}
    else:
        conn.execute("INSERT INTO token_log (zone_id, robot_id, action, ts) VALUES (?,?,?,?)",
                     (req.zone_id, req.robot_id, "DENY", now()))
        conn.close()
        return {"granted": False, "reason": "held_by_other_robot", "holder": row["holder_robot_id"],
                "expires_at": row["expires_at"]}


@app.post("/tokens/release")
def release_token(req: TokenRelease):
    conn = get_conn()
    row = conn.execute("SELECT * FROM tokens WHERE zone_id=?", (req.zone_id,)).fetchone()
    if row and row["holder_robot_id"] == req.robot_id:
        conn.execute("UPDATE tokens SET holder_robot_id=NULL, issued_at=NULL, expires_at=NULL, lease_id=NULL WHERE zone_id=?",
                     (req.zone_id,))
        conn.execute("INSERT INTO token_log (zone_id, robot_id, action, ts) VALUES (?,?,?,?)",
                     (req.zone_id, req.robot_id, "RELEASE", now()))
        conn.close()
        return {"released": True}
    conn.close()
    return {"released": False, "reason": "not_holder"}


@app.post("/tokens/revoke")
def emergency_revoke(zone_id: str):
    """Emergency override: forcibly clears a token (e.g., safety incident)."""
    conn = get_conn()
    conn.execute("UPDATE tokens SET holder_robot_id=NULL, issued_at=NULL, expires_at=NULL, lease_id=NULL WHERE zone_id=?",
                 (zone_id,))
    conn.execute("INSERT INTO token_log (zone_id, robot_id, action, ts) VALUES (?,?,?,?)",
                 (zone_id, "SYSTEM", "REVOKE", now()))
    conn.close()
    return {"revoked": True}


@app.get("/tokens")
def list_tokens():
    conn = get_conn()
    rows = conn.execute("SELECT * FROM tokens").fetchall()
    conn.close()
    return [dict(r) for r in rows]


@app.get("/tokens/log")
def token_log(limit: int = 50):
    conn = get_conn()
    rows = conn.execute("SELECT * FROM token_log ORDER BY id DESC LIMIT ?", (limit,)).fetchall()
    conn.close()
    return [dict(r) for r in rows]
