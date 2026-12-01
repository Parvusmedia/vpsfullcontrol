#!/usr/bin/env python3
"""One-shot Tuya device scan via n8n temp webhook (read-only)."""
from __future__ import annotations

import copy
import json
import os
import sys
import time
import uuid
import urllib.error
import urllib.request

TEMPLATE = os.environ.get("N8N_TUYA_TEMPLATE_WF", "HPaa9jGQmpDex41t")


def tuya_get(base: str, key: str, path: str) -> dict:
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
    wh_path = f"scan-{uuid.uuid4().hex[:8]}"
    webhook = {
        "id": str(uuid.uuid4()),
        "name": "Webhook",
        "type": "n8n-nodes-base.webhook",
        "typeVersion": 2,
        "position": [0, 0],
        "parameters": {
            "path": wh_path,
            "httpMethod": "GET",
            "responseMode": "responseNode",
            "options": {},
        },
        "webhookId": str(uuid.uuid4()),
    }
    respond = {
        "id": str(uuid.uuid4()),
        "name": "Respond",
        "type": "n8n-nodes-base.respondToWebhook",
        "typeVersion": 1.1,
        "position": [700, 0],
        "parameters": {"respondWith": "json", "responseBody": "={{ $json }}"},
    }
    twf = {
        "name": "TEMP scan",
        "nodes": [webhook, token, prep, http, respond],
        "connections": {
            "Webhook": {"main": [[{"node": "Tuya Token", "type": "main", "index": 0}]]},
            "Tuya Token": {"main": [[{"node": "Prep", "type": "main", "index": 0}]]},
            "Prep": {"main": [[{"node": "HTTP", "type": "main", "index": 0}]]},
            "HTTP": {"main": [[{"node": "Respond", "type": "main", "index": 0}]]},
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
    try:
        urllib.request.urlopen(
            urllib.request.Request(f"{base}/api/v1/workflows/{wid}/activate", data=b"{}", method="POST", headers=headers)
        )
        time.sleep(1.5)
        for wh_url in (f"{base}/webhook/{wh_path}", f"{base}/webhook-test/{wh_path}"):
            try:
                return json.loads(urllib.request.urlopen(wh_url, timeout=90).read())
            except urllib.error.HTTPError:
                continue
        raise RuntimeError("webhook failed")
    finally:
        try:
            urllib.request.urlopen(
                urllib.request.Request(f"{base}/api/v1/workflows/{wid}/deactivate", data=b"{}", method="POST", headers=headers)
            )
        except Exception:
            pass
        urllib.request.urlopen(urllib.request.Request(f"{base}/api/v1/workflows/{wid}", method="DELETE", headers=headers))


def main() -> int:
    base = os.environ.get("N8N_BASE_URL", "").rstrip("/")
    key = os.environ.get("N8N_API_KEY", "")
    if not base or not key:
        print("N8N_BASE_URL and N8N_API_KEY required", file=sys.stderr)
        return 1
    path = sys.argv[1] if len(sys.argv) > 1 else "/v1.0/users/eu1698169819562OGqFr/devices"
    print(json.dumps(tuya_get(base, key, path), indent=2, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())