import json
import sqlite3
import unittest

from pipeline import ROOT, build, fixture


class PipelineTests(unittest.TestCase):
    def setUp(self):
        self.rows = list(fixture())
        self.data = build(self.rows)

    def test_duplicate(self):
        with self.assertRaises(sqlite3.IntegrityError):
            build(self.rows + self.rows[:1])

    def test_gap(self):
        with self.assertRaises(ValueError):
            build(self.rows[1:])

    def test_invalid_price(self):
        with self.assertRaises(sqlite3.IntegrityError):
            build([('X', 1, 0, 500)])

    def test_windows_and_partitions(self):
        for start in (0, 80, 160):
            for window, field in [(10, 'fast'), (25, 'slow')]:
                self.assertIsNone(self.data[start+window-2][field])
                expected = sum(r[2] for r in self.rows[start:start+window])/window
                self.assertEqual(self.data[start+window-1][field], expected)

    def test_no_future_leakage(self):
        partial = build(row for row in self.rows if row[1] <= 63)
        self.assertEqual(partial, [r for r in self.data if r['day'] <= 63])

    def test_screen(self):
        def matches(limit):
            return [r['symbol'] for r in self.data if r['day'] == 80
                    and r['crossed'] and r['falling'] and r['below'] and r['amount'] >= limit]
        self.assertEqual(matches(10), ['A'])
        self.assertEqual(matches(6.0207), ['A', 'B'])
        self.assertEqual(matches(19), [])

    def test_static_data_current(self):
        script = (ROOT/'data.js').read_text(encoding='utf8')
        self.assertEqual(script, 'const bars = '+json.dumps(self.data)+';\n')
