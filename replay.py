"""Capture a reproducible public walkthrough from an isolated sample database."""
import json
from pathlib import Path
from tempfile import TemporaryDirectory

from pipeline import ROOT
from store import Store


def capture():
    frames = []
    with TemporaryDirectory() as tmp:
        db = Store(Path(tmp) / "demo.db")
        db.initialize()
        for trigger, fault in [("startup", None), ("drill", "duplicate"), ("manual", None)]:
            db.run(trigger, fault)
            state = db.status()
            state["health"] = "degraded" if state["runs"][0]["error"] else "ok"
            frames.append(state)
    return frames


if __name__ == "__main__":
    (ROOT / "replay.js").write_text("const frames = "+json.dumps(capture(), indent=2)+";\n",
                                    encoding="utf8")
