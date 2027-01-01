"""Integration tests require a disposable PostgreSQL database."""
import os
import unittest

from pipeline import build, fixture


@unittest.skipUnless(os.getenv("TEST_DATABASE_URL"), "Set TEST_DATABASE_URL for PostgreSQL")
class PostgresTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        from pgstore import PostgresStore
        cls.store = PostgresStore(os.environ["TEST_DATABASE_URL"])
        cls.store.initialize()

    def setUp(self):
        self.assertEqual(self.store.run("startup")["records"], 240)

    def test_window_parity(self):
        version, data = self.store.snapshot()
        self.assertEqual(version, self.store.status()["version"])
        self.assertEqual(data, build(fixture()))

    def test_failure_lifecycle(self):
        original = self.store.snapshot()
        for _ in range(2):
            self.assertEqual(self.store.run("drill", "duplicate")["error"], "DUPLICATE")
        self.assertEqual(self.store.status()["alerts"][0]["occurrences"], 2)
        self.assertEqual(self.store.run("drill", "gap")["error"], "COVERAGE")
        self.assertEqual(original, self.store.snapshot())
        new = self.store.run("manual")["id"]
        self.assertEqual(self.store.status()["alerts"][0]["resolved_by"], new)

    def test_lock(self):
        from store import Busy
        with self.store.connect() as db:
            db.execute("SELECT pg_advisory_xact_lock(63701904)")
            with self.assertRaises(Busy):
                self.store.run("manual")

    def test_partial_write_rollback(self):
        original = self.store.snapshot()
        with self.store.connect() as db:
            db.execute("""ALTER TABLE market_lab.snapshot ADD CONSTRAINT fail_next
                          CHECK (symbol <> 'B') NOT VALID""")
        try:
            self.assertEqual(self.store.run("manual")["error"], "INTERNAL")
            self.assertEqual(original, self.store.snapshot())
        finally:
            with self.store.connect() as db:
                db.execute("ALTER TABLE market_lab.snapshot DROP CONSTRAINT fail_next")

