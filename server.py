"""Market Lab local API. Run a single worker bound to loopback."""
import hashlib
import json
import logging
import os
import time
from contextlib import asynccontextmanager
from threading import Event, Thread
from typing import Literal
from pathlib import Path

from fastapi import FastAPI, HTTPException, Query, Request
from fastapi.responses import FileResponse, HTMLResponse, JSONResponse, Response
from pydantic import BaseModel, ConfigDict
from starlette.middleware.trustedhost import TrustedHostMiddleware

from pipeline import ROOT
from store import Busy, Store


class Command(BaseModel):
    model_config = ConfigDict(extra="forbid")
    fault: Literal["none", "duplicate", "gap"] = "none"


def create_app(path, interval=300, source=None, url=None):
    if interval <= 0:
        raise ValueError("Interval must be positive")
    if url:
        from pgstore import PostgresStore
        store = PostgresStore(url, source)
    else:
        store = Store(path, source)
    engine = "PostgreSQL" if url else "SQLite"
    hostname = os.getenv("RENDER_EXTERNAL_HOSTNAME") or os.getenv("LAB_HOST")
    stop = Event()

    def schedule():
        while not stop.wait(interval):
            try:
                store.run("timer")
            except Busy:
                logging.getLogger("uvicorn.error").warning("Scheduled tick skipped: busy")
            except Exception:
                logging.getLogger("uvicorn.error").exception("Scheduler error")
            finally:
                api.state.next_due = time.time() + interval

    @asynccontextmanager
    async def lifespan(app):
        store.initialize()
        store.run("startup")
        stop.clear()
        app.state.next_due = time.time() + interval
        worker = Thread(target=schedule, daemon=True)
        worker.start()
        try:
            yield
        finally:
            stop.set()
            worker.join()

    api = FastAPI(title="Market Lab", version="3.0.0", lifespan=lifespan,
                  description="Single-worker data pipeline · Japanese equity samples",
                  redoc_url=None)
    api.state.store = store
    api.add_middleware(TrustedHostMiddleware, allowed_hosts=["localhost", "127.0.0.1", "testserver"] + ([hostname] if hostname else []))

    @api.middleware("http")
    async def guard(request: Request, call_next):
        if request.method == "POST":
            origin = request.headers.get("origin")
            if ((origin and origin not in (str(request.base_url).rstrip("/"), "https://"+hostname if hostname else None)) or
                    request.headers.get("content-type", "").split(";")[0] != "application/json"):
                return JSONResponse({"detail": "Same-origin JSON required"}, 403)
        response = await call_next(request)
        response.headers["Cache-Control"] = "no-store"
        return response

    @api.get("/api/status", tags=["Monitoring"])
    def status():
        data = store.status()
        now = time.time()
        overdue = now > api.state.next_due + 10
        stale = not data["last_success"] or now - data["last_success"] > interval*2 + 10
        degraded = stale or overdue or any(a["resolved_by"] is None for a in data["alerts"])
        return dict(data, engine=engine, interval=interval, next_due=api.state.next_due, overdue=overdue,
                    stale=stale, health="degraded" if degraded else "ok")

    @api.get("/ready", tags=["Monitoring"])
    def ready():
        # A drill must not trigger a container restart.
        data = store.status()
        return JSONResponse({"engine": engine, "ready": bool(data["version"])},
                            200 if data["version"] else 503)

    @api.get("/health", tags=["Monitoring"])
    def health():
        state = status()
        return JSONResponse({"health": state["health"], "version": state["version"],
                             "stale": state["stale"], "overdue": state["overdue"]},
                            200 if state["health"] == "ok" else 503)

    @api.get("/metrics", tags=["Monitoring"])
    def metrics():
        data = status()
        values = {"runs_total": data["total"], "failures_total": data["failures"],
                  "snapshot_rows": data["records"], "last_success_seconds": data["last_success"] or 0,
                  "degraded": int(data["health"] != "ok")}
        return Response("".join(f"market_lab_{k} {v}\n" for k, v in values.items()),
                        media_type="text/plain; version=0.0.4")

    @api.post("/api/runs", tags=["Pipeline"], responses={409: {"description": "Already running"}})
    def run(command: Command):
        """Execute a batch synchronously. Check state for the batch outcome."""
        try:
            return store.run("manual" if command.fault == "none" else "drill", command.fault)
        except Busy:
            raise HTTPException(409, "Batch in progress")

    @api.get("/api/screen", tags=["Screening"])
    def screen(day: int = Query(80, ge=40, le=80), limit: float = Query(10, ge=0, le=30)):
        """Return all candidates with rule outcomes. Unit: 100 million JPY."""
        version, rows = store.snapshot(day)
        if not rows:
            raise HTTPException(503, "No validated snapshot")
        for row in rows:
            row["matched"] = bool(row["crossed"] and row["falling"] and row["below"]
                                  and row["amount"] >= limit)
        return {"version": version, "limit": limit, "rows": rows}

    @api.get("/data.js", include_in_schema=False)
    def data_js():
        version, rows = store.snapshot()
        return Response("const bars = "+json.dumps(rows)+";const batchVersion="+json.dumps(version)
                        +";const csvMode="+json.dumps(bool(source))+";", media_type="text/javascript")

    @api.get("/", include_in_schema=False)
    @api.get("/{filename}", include_in_schema=False)
    def page(filename: str = "index.html"):
        if filename == "ops.html":
            html = (ROOT / filename).read_text(encoding="utf8")
            return HTMLResponse(html.replace("FastAPI + SQLite", "FastAPI + "+engine).replace('data-mode="replay"', 'data-mode="live"'))
        if filename not in {"index.html", "app.js", "style.css", "ops.js", "ops.css", "replay.js"}:
            raise HTTPException(404)
        return FileResponse(ROOT / filename)

    return api


source_path = os.getenv("LAB_CSV") or None
database = "market.sqlite"
if source_path:
    # A failing new file must never serve a previous input's data.
    identity = str(Path(source_path).resolve()).encode("utf-8")
    database = "csv-" + hashlib.sha256(identity).hexdigest()[:24] + ".sqlite"
app = create_app(ROOT / "var" / database, max(5, int(os.getenv("LAB_INTERVAL", "300"))), source_path, os.getenv("DATABASE_URL"))
