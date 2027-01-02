"""
Bharat Stock Intelligence — Worker Service & Engine Server (FastAPI).

Provides low-latency microservice endpoints for ML inference, MCP tool dispatch,
and ingestion health monitoring.
"""

import ctypes
import logging
from typing import Any, Dict, List, Optional
from fastapi import FastAPI, HTTPException
from pydantic import BaseModel
import uvicorn
import sys
import os

logger = logging.getLogger("worker_service")

sys.path.insert(0, os.path.dirname(__file__))
from mcp.market_intelligence_mcp import (
    analyze_stock_risk,
    get_top_conviction_picks,
    handle_mcp_request,
    handle_read_only_mcp_request,
)
from db_compat import connect, query_one

app = FastAPI(
    title="Bharat Stock Intelligence Engine Worker",
    version="1.0.0",
    description="High-performance async engine for inference, scoring, and MCP tools",
)


class MCPRequest(BaseModel):
    tool_name: str
    arguments: Optional[Dict[str, Any]] = None


class RiskAnalysisRequest(BaseModel):
    symbol: str


def decode_power_status(ac_line: int, flag: int, percent: int) -> Optional[Dict[str, Any]]:
    """Windows' SYSTEM_POWER_STATUS bytes as {plugged, percent}; None without a battery or a known state."""
    if ac_line not in (0, 1) or flag == 255 or flag & 128:
        return None
    return {"plugged": ac_line == 1, "percent": percent if percent <= 100 else None}


def laptop_power() -> Optional[Dict[str, Any]]:
    """Battery state, or None away from Windows. A direct call, because Windows could start no new program
    while the site was frozen on 2026-12-31. Read by n8n's laptop power alerts (n8n/logic.mjs)."""
    if sys.platform != "win32":
        return None
    status = (ctypes.c_ubyte * 12)()
    if not ctypes.windll.kernel32.GetSystemPowerStatus(ctypes.byref(status)):
        return None
    return decode_power_status(status[0], status[1], status[2])


@app.get("/health")
def health_check():
    """Health check probing PostgreSQL connection, with the laptop's battery state."""
    try:
        conn = connect()
        try:
            row = conn.execute("SELECT 1").fetchone()
            db_status = "ok" if row else "degraded"
        finally:
            conn.close()
    except Exception as exc:
        db_status = f"error: {exc}"

    return {
        "status": "online",
        "service": "engine_worker",
        "pid": os.getpid(),
        "db": db_status,
        "power": laptop_power(),
    }


@app.post("/mcp/tools")
def dispatch_mcp_tool(req: MCPRequest):
    """Executes Model Context Protocol (MCP) tool requests."""
    res = handle_mcp_request(req.tool_name, req.arguments or {})
    if "error" in res:
        raise HTTPException(status_code=400, detail=res["error"])
    return res


@app.post("/mcp/decision-tools")
def dispatch_read_only_mcp_tool(req: MCPRequest):
    """Read-only decision-agent surface; operational tools are rejected."""
    res = handle_read_only_mcp_request(req.tool_name, req.arguments or {})
    if "error" in res:
        raise HTTPException(status_code=400, detail=res["error"])
    return res


@app.post("/signals/risk-summary")
def get_risk_summary(req: RiskAnalysisRequest):
    """Returns risk indicators and scoring metrics for a target stock symbol."""
    return analyze_stock_risk(req.symbol)


if __name__ == "__main__":
    # Without this block the module only DEFINES `app` and exits 0 immediately -- which
    # under ecosystem.config.cjs's `common` (autorestart, min_uptime 10s, max_restarts 10)
    # looks like a healthy launch, restarts ten times, then parks at `errored` with
    # nothing ever bound to the port. Mirrors python_api.py's entrypoint exactly.
    port = int(os.environ.get("ENGINE_WORKER_PORT", 8005))
    logger.info("Starting Engine Worker on port %d...", port)
    try:
        from port_guard import wait_for_port_free  # on PYTHONPATH under pm2 (ecosystem pyService)
    except ImportError:  # `npm start` runs without it: no restart loop to guard against there
        wait_for_port_free = None
    if wait_for_port_free:
        wait_for_port_free("127.0.0.1", port, expected_service="engine_worker")
    uvicorn.run("worker_service:app", host="127.0.0.1", port=port, reload=False)
