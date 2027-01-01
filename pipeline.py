"""Build a static demo from deterministic synthetic daily bars."""
import json
import random
import sqlite3
from pathlib import Path

ROOT = Path(__file__).parent


def fixture():
    for symbol, seed, volume in [('A', 134, 1200000), ('B', 202, 470000), ('C', 17, 2000000)]:
        rng = random.Random(seed)
        price = 1260
        for day in range(1, 81):
            drift = 6 if day < 35 else -6 if day < 52 else 10 if day < 69 else -15
            price += drift + rng.randint(-24, 24)
            yield symbol, day, price, volume if day == 80 else rng.randint(30, 180)*10000


def build(rows):
    db = sqlite3.connect(':memory:')
    try:
        db.execute("""CREATE TABLE bars(
            symbol TEXT NOT NULL, day INTEGER NOT NULL CHECK(day>0),
            close INTEGER NOT NULL CHECK(close>0), volume INTEGER NOT NULL CHECK(volume>=0),
            PRIMARY KEY(symbol, day)) STRICT""")
        db.executemany('INSERT INTO bars VALUES(?,?,?,?)', rows)
        if db.execute('SELECT symbol FROM bars GROUP BY symbol HAVING max(day)<>count(*)').fetchone():
            raise ValueError('Missing observation')
        db.row_factory = sqlite3.Row
        return [dict(row) for row in db.execute((ROOT/'screen.sql').read_text())]
    finally:
        db.close()


if __name__ == '__main__':
    data = build(fixture())
    (ROOT/'data.js').write_text('const bars = '+json.dumps(data)+';\n', encoding='utf8')

