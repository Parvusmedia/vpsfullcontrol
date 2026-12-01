#!/usr/bin/env python3
"""Set Mateo workflow schedule to once per hour (minute 0) in heating hours."""

from __future__ import annotations

import json
import os
import sys
import urllib.request

WORKFLOW_ID = "DYJV0r0Z86pQIHH8"
WEEKDAY = "0 18-23,0-7 * * 1-5"
WEEKEND = "0 18-23,0-10 * * 0,6"


def main() -> int:
    base = os.environ.get("N8N_BASE_URL", "").rstrip("/")
    key = os.environ.get("N8N_API_KEY", "")
    if not base or not key:
        print("N8N_BASE_URL and N8N_API_KEY required", file=sys.stderr)
        return 1

    headers = {"X-N8N-API-KEY": key, "Content-Type": "application/json"}
    wf = json.loads(
        urllib.request.urlopen(
            urllib.request.Request(f"{base}/api/v1/workflows/{WORKFLOW_ID}", headers=headers)
        ).read()
    )
    sched = next(n for n in wf["nodes"] if n.get("type") == "n8n-nodes-base.scheduleTrigger")
    sched["parameters"] = {
        "rule": {
            "interval": [
                {"field": "cronExpression", "expression": WEEKDAY},
                {"field": "cronExpression", "expression": WEEKEND},
            ]
        }
    }
    settings = wf.get("settings") or {}
    allowed = {
        k: settings[k]
        for k in (
            "executionOrder",
            "timezone",
            "callerPolicy",
            "saveDataErrorExecution",
            "saveDataSuccessExecution",
            "saveManualExecutions",
            "errorWorkflow",
            "executionTimeout",
        )
        if k in settings
    }
    allowed.setdefault("saveManualExecutions", True)
    body = {
        "name": wf["name"],
        "nodes": wf["nodes"],
        "connections": wf["connections"],
        "settings": allowed,
    }
    updated = json.loads(
        urllib.request.urlopen(
            urllib.request.Request(
                f"{base}/api/v1/workflows/{WORKFLOW_ID}",
                data=json.dumps(body).encode(),
                method="PUT",
                headers=headers,
            )
        ).read()
    )
    print(
        json.dumps(
            {
                "ok": True,
                "id": WORKFLOW_ID,
                "weekday_cron": WEEKDAY,
                "weekend_cron": WEEKEND,
                "updatedAt": updated.get("updatedAt"),
            },
            indent=2,
        )
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())