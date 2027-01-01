"""PostgreSQL adapter. Share the calculation and recovery SQL with the web demo."""
import csv
import logging
from contextlib import contextmanager

import psycopg
from psycopg.types.json import Jsonb

from pipeline import ROOT, fixture
from store import Busy, InvalidBatch, read_csv


class PostgresStore:
    def __init__(self, url, source=None):
        self.url = url
        self.source = source

    @contextmanager
    def connect(self):
        with psycopg.connect(self.url, connect_timeout=10) as db:
            db.execute("SET LOCAL statement_timeout = '15s'")
            yield db

    def initialize(self):
        sql = (ROOT / "postgres.sql").read_text(encoding="utf8")
        screen = (ROOT / "screen.sql").read_text(encoding="utf8").strip().rstrip(";")
        with self.connect() as db:
            db.execute(sql.replace("/* SCREEN_QUERY */", screen))

    def run(self, trigger, fault=None):
        error = None
        data = []
        try:
            rows = read_csv(self.source) if self.source else fixture()
            data = [dict(symbol=s, day=d, close=p, volume=v) for s, d, p, v in rows]
        except InvalidBatch as exc:
            error = str(exc)
        except (OSError, ValueError, csv.Error):
            error = "INPUT"
        if fault == "duplicate" and data:
            data.append(data[0])
        if fault == "gap" and data:
            data.pop(0)
        try:
            with self.connect() as db:
                result = db.execute("SELECT market_lab.process_batch(%s,%s,%s)",
                                    (trigger, Jsonb(data), error)).fetchone()[0]
        except psycopg.errors.LockNotAvailable as exc:
            raise Busy() from exc
        logging.getLogger("uvicorn.error").info("batch=%s state=%s error=%s",
                                                result["id"], result["state"], result["error"])
        return result

    def status(self):
        with self.connect() as db:
            result = db.execute("SELECT status FROM market_lab.dashboard").fetchone()[0]
        return dict(result, source="csv" if self.source else "fixture")

    def snapshot(self, day=None):
        sql = "SELECT run_id,payload FROM market_lab.snapshot"
        if day is not None:
            sql += " WHERE day=%s"
        with self.connect() as db:
            rows = db.execute(sql+" ORDER BY symbol,day", () if day is None else (day,)).fetchall()
        return (rows[0][0] if rows else None), [r[1] for r in rows]

