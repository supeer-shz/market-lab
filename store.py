"""One writer per process. Only complete, validated batches replace the snapshot."""
import csv
import json
import logging
import sqlite3
import time
from contextlib import closing, contextmanager
from pathlib import Path
from threading import Lock

from pipeline import build, fixture

log = logging.getLogger("uvicorn.error")
SCHEMA = """
CREATE TABLE IF NOT EXISTS runs(
    id INTEGER PRIMARY KEY, started REAL NOT NULL, trigger TEXT NOT NULL,
    duration_ms REAL, state TEXT NOT NULL, error TEXT, records INTEGER DEFAULT 0
);
CREATE TABLE IF NOT EXISTS snapshot(
    symbol TEXT, day INTEGER, payload TEXT NOT NULL,
    run_id INTEGER NOT NULL REFERENCES runs(id), PRIMARY KEY(symbol,day)
);
CREATE TABLE IF NOT EXISTS alerts(
    id INTEGER PRIMARY KEY, code TEXT NOT NULL,
    first_run INTEGER NOT NULL REFERENCES runs(id), last_run INTEGER NOT NULL REFERENCES runs(id),
    occurrences INTEGER NOT NULL DEFAULT 1, resolved_by INTEGER REFERENCES runs(id)
);
CREATE UNIQUE INDEX IF NOT EXISTS active_error ON alerts(code) WHERE resolved_by IS NULL;
"""


class Busy(Exception):
    pass


class InvalidBatch(Exception):
    pass


def read_csv(path):
    with open(path, encoding="utf-8-sig", newline="") as file:
        reader = csv.reader(file)
        if next(reader, []) != ["symbol", "day", "close", "volume"]:
            raise InvalidBatch("FORMAT")
        for symbol, day, price, volume in reader:
            if reader.line_num > 242:
                raise InvalidBatch("COVERAGE")
            yield symbol, int(day), int(price), int(volume)


class Store:
    def __init__(self, path, source=None):
        self.path = Path(path)
        self.source = source
        self.lock = Lock()

    @contextmanager
    def connect(self):
        with closing(sqlite3.connect(self.path, timeout=5)) as db:
            db.row_factory = sqlite3.Row
            db.execute("PRAGMA foreign_keys=ON")
            with db:
                yield db

    def initialize(self):
        self.path.parent.mkdir(parents=True, exist_ok=True)
        with self.connect() as db:
            db.executescript("PRAGMA journal_mode=WAL;" + SCHEMA)
            for row in db.execute("SELECT id FROM runs WHERE state='running'").fetchall():
                self.fail(db, row["id"], "INTERRUPTED", None)

    def prepare(self, fault):
        rows = list(read_csv(self.source) if self.source else fixture())
        if fault == "duplicate" and rows:
            rows.append(rows[0])
        if fault == "gap" and rows:
            rows.pop(0)
        keys = {(s, d) for s, d, _, _ in rows}
        if len(rows) != len(keys):
            raise InvalidBatch("DUPLICATE")
        if keys != {(s, d) for s in "ABC" for d in range(1, 81)}:
            raise InvalidBatch("COVERAGE")
        if any(not (0 < p <= 10**8 and 0 <= v <= 10**10) for _, _, p, v in rows):
            raise InvalidBatch("RANGE")
        return build(rows)

    @staticmethod
    def fail(db, run_id, code, elapsed):
        db.execute("UPDATE runs SET state='failed',error=?,duration_ms=? WHERE id=?",
                   (code, elapsed, run_id))
        db.execute("""INSERT INTO alerts(code,first_run,last_run) VALUES(?,?,?)
            ON CONFLICT(code) WHERE resolved_by IS NULL DO UPDATE
            SET last_run=excluded.last_run, occurrences=occurrences+1""", (code, run_id, run_id))
        log.warning("run=%s state=failed code=%s", run_id, code)

    def run(self, trigger, fault=None):
        if not self.lock.acquire(blocking=False):
            raise Busy()
        try:
            return self._run(trigger, fault)
        finally:
            self.lock.release()

    def _run(self, trigger, fault):
        start = time.perf_counter()

        def elapsed():
            return round((time.perf_counter() - start) * 1000, 2)

        with self.connect() as db:
            run_id = db.execute(
                "INSERT INTO runs(started,trigger,state) VALUES(?,?,'running')",
                (time.time(), trigger)).lastrowid
        try:
            rows = self.prepare(fault)
            with self.connect() as db:
                db.execute("DELETE FROM snapshot")
                db.executemany("INSERT INTO snapshot VALUES(?,?,?,?)",
                               ((r["symbol"], r["day"], json.dumps(r), run_id) for r in rows))
                db.execute("UPDATE runs SET state='success',duration_ms=?,records=? WHERE id=?",
                           (elapsed(), len(rows), run_id))
                db.execute("UPDATE alerts SET resolved_by=? WHERE resolved_by IS NULL", (run_id,))
            log.info("run=%s trigger=%s state=success rows=%s", run_id, trigger, len(rows))
        except Exception as exc:
            if isinstance(exc, InvalidBatch):
                code = str(exc)
            elif isinstance(exc, (OSError, ValueError, csv.Error)):
                code = "INPUT"
            else:
                code = "INTERNAL"
                log.exception("Batch failed")
            with self.connect() as db:
                self.fail(db, run_id, code, elapsed())
        with self.connect() as db:
            return dict(db.execute("SELECT * FROM runs WHERE id=?", (run_id,)).fetchone())

    def snapshot(self, day=None):
        sql = "SELECT run_id,payload FROM snapshot"
        if day is not None:
            sql += " WHERE day=?"
        with self.connect() as db:
            rows = db.execute(sql+" ORDER BY symbol,day", () if day is None else (day,)).fetchall()
        return (rows[0][0] if rows else None), [json.loads(r[1]) for r in rows]

    def status(self):
        with self.connect() as db:
            db.execute("BEGIN")
            totals = db.execute("""SELECT count(*) AS total,
                count(*) FILTER(WHERE state='failed') AS failures,
                max(started) FILTER(WHERE state='success') AS last_success FROM runs""").fetchone()
            batch = db.execute("SELECT max(run_id) AS version,count(*) AS records FROM snapshot").fetchone()
            runs = db.execute("SELECT * FROM runs ORDER BY id DESC LIMIT 12")
            alerts = db.execute("""SELECT * FROM alerts ORDER BY resolved_by IS NULL DESC,id DESC
                                 LIMIT 8""")
            return {**totals, **batch, "runs": [dict(r) for r in runs],
                    "alerts": [dict(r) for r in alerts], "source": "csv" if self.source else "fixture"}
