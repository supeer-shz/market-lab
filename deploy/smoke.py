"""Black-box checks against the disposable Compose stack."""
import json
from urllib.error import HTTPError
from urllib.request import Request, urlopen


def call(path, fault=None, expected=200):
    body = json.dumps({"fault": fault}).encode() if fault else None
    req = Request("http://127.0.0.1:8000/"+path, data=body,
                  headers={"Content-Type": "application/json"})
    try:
        response = urlopen(req, timeout=15)
    except HTTPError as exc:
        response = exc
    with response:
        assert response.status == expected, (path, response.status)
        return json.load(response)


assert call("ready")["engine"] == "PostgreSQL"
version = call("api/screen")["version"]
assert call("api/runs", "gap")["error"] == "COVERAGE"
call("health", expected=503)
call("ready")
assert version == call("api/screen")["version"]
assert call("api/runs", "none")["records"] == 240
call("health")
assert [r["symbol"] for r in call("api/screen?limit=5")["rows"] if r["matched"]] == ["A","B"]
print("Verified PostgreSQL, degraded health, snapshot retention and recovery")

