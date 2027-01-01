import csv
from unittest.mock import patch
import json
import tempfile
import time
import unittest
from pathlib import Path

from fastapi.testclient import TestClient

from pipeline import ROOT, fixture
from server import create_app
from store import Store


class PlatformTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.path = Path(tmp.name) / "test.db"
        self.app = create_app(self.path)
        self.db = self.app.state.store
        self.c = self.enterContext(TestClient(self.app))

    def status(self):
        return self.c.get("/api/status").json()

    def run_batch(self, fault="none"):
        return self.c.post("/api/runs", json={"fault": fault}).json()

    def test_cloud_guard(self):
        with patch.dict("os.environ", {"RENDER_EXTERNAL_HOSTNAME": "demo.onrender.com"}):
            public = create_app(self.path.with_name("public.db"))
        with TestClient(public, base_url="https://demo.onrender.com") as client:
            self.assertEqual(client.get("/ready").status_code, 200)
            for _ in range(20):
                response = client.post("/api/runs", json={"fault": "gap"},
                                       headers={"origin": "https://demo.onrender.com"})
                self.assertEqual(response.status_code, 200)
            self.assertEqual(client.post("/api/runs", json={}).status_code, 429)
            self.assertEqual(client.get("/health").status_code, 503)
            self.assertEqual(client.get("/ready").status_code, 200)

    def test_threshold(self):
        for limit, expected in [(10, "A"), (5, "AB"), (19, "")]:
            rows = self.c.get("/api/screen", params={"limit": limit}).json()["rows"]
            self.assertEqual("".join(r["symbol"] for r in rows if r["matched"]), expected)
        self.assertEqual(self.c.get("/api/screen?day=81").status_code, 422)
        self.assertEqual(self.c.get("/api/screen?limit=-1").status_code, 422)

    def test_repeat_recovery_and_metrics(self):
        self.assertEqual(self.c.get("/health").status_code, 200)
        original = self.db.snapshot()
        for _ in range(2):
            self.assertEqual(self.run_batch("duplicate")["error"], "DUPLICATE")
        self.assertEqual(self.status()["alerts"][0]["occurrences"], 2)
        self.assertEqual(self.run_batch("gap")["error"], "COVERAGE")
        self.assertEqual(self.c.get("/health").status_code, 503)
        self.assertEqual(self.db.snapshot(), original)
        version = self.run_batch()["id"]
        self.assertTrue(all(a["resolved_by"] == version for a in self.status()["alerts"]))
        self.assertEqual(self.c.get("/health").status_code, 200)
        self.assertIn("market_lab_failures_total 3", self.c.get("/metrics").text)
        self.assertEqual(Store(self.path).snapshot(), (version, original[1]))

    def test_rollback_after_delete(self):
        original = self.db.snapshot()
        with self.db.connect() as db:
            db.execute("""CREATE TRIGGER simulate_failure BEFORE INSERT ON snapshot
                WHEN NEW.symbol='B' BEGIN SELECT RAISE(ABORT,'test'); END""")
        self.assertEqual(self.run_batch()["error"], "INTERNAL")
        self.assertEqual(self.db.snapshot(), original)

    def test_overlap(self):
        with self.db.lock:
            self.assertEqual(self.c.post("/api/runs", json={}).status_code, 409)
        self.assertEqual(self.status()["total"], 1)

    def test_bad_request(self):
        self.assertEqual(self.c.post("/api/runs", json={"fault": "unknown"}).status_code, 422)
        self.assertEqual(self.c.post("/api/runs", json={}, headers={"Origin":"https://example.com"}).status_code, 403)
        for name in ["server.py", "var/market.sqlite", ".git/config", ".env"]:
            self.assertEqual(self.c.get("/"+name).status_code, 404)

    def test_scheduler(self):
        app = create_app(self.path.with_name("timer.db"), 0.15)
        with TestClient(app) as client:
            deadline = time.monotonic() + 5
            while time.monotonic() < deadline:
                rows = client.get("/api/status").json()["runs"]
                if any(r["trigger"] == "timer" and r["state"] == "success" for r in rows):
                    break
                time.sleep(0.05)
            else:
                self.fail("Timer did not run")

    def test_freshness(self):
        self.app.state.next_due = time.time()-60
        self.assertTrue(self.status()["overdue"])
        with self.db.connect() as db:
            db.execute("UPDATE runs SET started=1")
        self.assertTrue(self.status()["stale"])

    def test_interruption(self):
        with self.db.connect() as db:
            db.execute("INSERT INTO runs(started,trigger,state) VALUES(1,'manual','running')")
        self.db.initialize()
        self.assertEqual(self.status()["alerts"][0]["code"], "INTERRUPTED")

    def test_csv_recovery(self):
        path = self.path.with_suffix(".csv")
        app = create_app(self.path.with_name("csv.db"), source=path)
        with TestClient(app) as client:
            self.assertEqual(client.get("/api/screen").status_code, 503)
            with path.open("w", newline="") as file:
                writer = csv.writer(file)
                writer.writerow(["symbol", "day", "close", "volume"])
                writer.writerows(fixture())
            self.assertEqual(client.post("/api/runs", json={}).json()["records"], 240)
            self.assertEqual(client.get("/health").status_code, 200)

    def test_public_recording(self):
        frames = json.loads((ROOT/"replay.js").read_text().split("=",1)[1].strip().rstrip(";"))
        self.assertEqual([s["version"] for s in frames], [1,1,3])
        self.assertEqual(frames[1]["alerts"][0]["code"], "DUPLICATE")
        self.assertEqual(frames[2]["alerts"][0]["resolved_by"], 3)
        self.assertIn('data-mode="live"', self.c.get("/ops.html").text)
