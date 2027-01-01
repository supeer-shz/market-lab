const frames = [
  {
    "total": 1,
    "failures": 0,
    "last_success": 1798798491.3954322,
    "version": 1,
    "records": 240,
    "runs": [
      {
        "id": 1,
        "started": 1798798491.3954322,
        "trigger": "startup",
        "duration_ms": 28.5,
        "state": "success",
        "error": null,
        "records": 240
      }
    ],
    "alerts": [],
    "source": "fixture",
    "health": "ok"
  },
  {
    "total": 2,
    "failures": 1,
    "last_success": 1798798491.3954322,
    "version": 1,
    "records": 240,
    "runs": [
      {
        "id": 2,
        "started": 1798798491.4498954,
        "trigger": "drill",
        "duration_ms": 16.58,
        "state": "failed",
        "error": "DUPLICATE",
        "records": 0
      },
      {
        "id": 1,
        "started": 1798798491.3954322,
        "trigger": "startup",
        "duration_ms": 28.5,
        "state": "success",
        "error": null,
        "records": 240
      }
    ],
    "alerts": [
      {
        "id": 1,
        "code": "DUPLICATE",
        "first_run": 2,
        "last_run": 2,
        "occurrences": 1,
        "resolved_by": null
      }
    ],
    "source": "fixture",
    "health": "degraded"
  },
  {
    "total": 3,
    "failures": 1,
    "last_success": 1798798491.4915292,
    "version": 3,
    "records": 240,
    "runs": [
      {
        "id": 3,
        "started": 1798798491.4915292,
        "trigger": "manual",
        "duration_ms": 26.01,
        "state": "success",
        "error": null,
        "records": 240
      },
      {
        "id": 2,
        "started": 1798798491.4498954,
        "trigger": "drill",
        "duration_ms": 16.58,
        "state": "failed",
        "error": "DUPLICATE",
        "records": 0
      },
      {
        "id": 1,
        "started": 1798798491.3954322,
        "trigger": "startup",
        "duration_ms": 28.5,
        "state": "success",
        "error": null,
        "records": 240
      }
    ],
    "alerts": [
      {
        "id": 1,
        "code": "DUPLICATE",
        "first_run": 2,
        "last_run": 2,
        "occurrences": 1,
        "resolved_by": 3
      }
    ],
    "source": "fixture",
    "health": "ok"
  }
];
