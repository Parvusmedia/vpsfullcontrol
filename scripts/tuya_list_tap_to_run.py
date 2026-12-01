#!/usr/bin/env python3
"""List tap-to-run scenes via temp n8n webhook (read-only)."""
from __future__ import annotations

import copy
import json
import os
import sys
import uuid
import urllib.error
import urllib.request

TEMPLATE = os.environ.get("N8N_TUYA_TEMPLATE_WF", "DYJV0r0Z86pQIHH8")
HOME_ID = os.environ.get("TUYA_HOME_ID", "169957682")


def tuya_get(base: str, key: str, path: str) -> dict:
    import time

    headers = {"X-N8N-API-KEY": key, "Content-Type": "application/json"}
    src = json.loads(
        urllib.request.urlopen(
            urllib.request.Request(f"{base}/api/v1/workflows/{TEMPLATE}", headers=headers)
        ).read()
    )
    token = copy.deepcopy(next(n for n in src["nodes"] if n["name"] == "Tuya Token"))
    http = copy.deepcopy(next(n for n in src["nodes"] if n["name"] == "Conexion sensor"))
    http["name"] = "HTTP"
    token["id"] = str(uuid.uuid4())
    http["id"] = str(uuid.uuid4())
    js = (
        'const t=$("Tuya Token").first().json.result.access_token;'
        'if(!t) throw new Error("no token");'
        f"return [{{json:{{access_token:t,tuya_path:{json.dumps(path)}}}}}];"
    )
    prep = {
        "id": str(uuid.uuid4()),
        "name": "Prep",
        "type": "n8n-nodes-base.code",
        "typeVersion": 2,
        "position": [300, 0],
        "parameters": {"jsCode": js},
    }
    wh_path = f"scenes-{uuid.uuid4().hex[:8]}"
    webhook = {
        "id": str(uuid.uuid4()),
        "name": "Webhook",
        "type": "n8n-nodes-base.webhook",
        "typeVersion": 2,
        "position": [0, 0],
        "parameters": {"path": wh_path, "httpMethod": "GET", "responseMode": "lastNode", "options": {}},
        "webhookId": str(uuid.uuid4()),
    }
    twf = {
        "name": "TEMP scenes",
        "nodes": [webhook, token, prep, http],
        "connections": {
            "Webhook": {"main": [[{"node": "Tuya Token", "type": "main", "index": 0}]]},
            "Tuya Token": {"main": [[{"node": "Prep", "type": "main", "index": 0}]]},
            "Prep": {"main": [[{"node": "HTTP", "type": "main", "index": 0}]]},
        },
        "settings": {"executionOrder": "v1"},
    }
    created = json.loads(
        urllib.request.urlopen(
            urllib.request.Request(
                f"{base}/api/v1/workflows",
                data=json.dumps(twf).encode(),
                method="POST",
                headers=headers,
            )
        ).read()
    )
    wid = (created.get("data") or created)["id"]
    urllib.request.urlopen(
        urllib.request.Request(f"{base}/api/v1/workflows/{wid}/activate", data=b"{}", method="POST", headers=headers)
    )
    time.sleep(1.5)
    try:
        for url in (f"{base}/webhook/{wh_path}", f"{base}/webhook-test/{wh_path}"):
            try:
                return json.loads(urllib.request.urlopen(url, timeout=90).read())
            except urllib.error.HTTPError as e:
                err = e.read().decode(errors="replace")
                last = f"{e.code} {err[:300]}"
    finally:
        try:
            urllib.request.urlopen(
                urllib.request.Request(f"{base}/api/v1/workflows/{wid}/deactivate", data=b"{}", method="POST", headers=headers)
            )
        except Exception:
            pass
        urllib.request.urlopen(urllib.request.Request(f"{base}/api/v1/workflows/{wid}", method="DELETE", headers=headers))
    raise RuntimeError(last)


def main() -> int:
    base = os.environ.get("N8N_BASE_URL", "").rstrip("/")
    key = os.environ.get("N8N_API_KEY", "")
    if not base or not key:
        print("N8N_BASE_URL and N8N_API_KEY required", file=sys.stderr)
        return 1
    paths = [
        f"/v1.0/homes/{HOME_ID}/scenes",
        f"/v1.0/homes/{HOME_ID}/scene?page_no=1&page_size=50",
        f"/v1.0/iot-03/scenes?page_no=1&page_size=50",
        f"/v2.0/iot-03/scenes?page_no=1&page_size=50",
        f"/v2.0/iot-03/scene/rule?page_no=1&page_size=50",
        f"/v2.0/cloud/scene/rule?space_id={HOME_ID}&page_size=50",
    ]
    out = {}
    for p in paths:
        try:
            out[p] = tuya_get(base, key, p)
        except Exception as e:
            out[p] = {"error": str(e)}
    print(json.dumps(out, indent=2, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())