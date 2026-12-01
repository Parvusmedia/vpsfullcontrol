#!/usr/bin/env python3
"""List Tuya IR hub children via temporary n8n webhook (read-only)."""
from __future__ import annotations

import copy
import json
import os
import re
import sys
import time
import uuid
import urllib.error
import urllib.request

TEMPLATE_WF = os.environ.get("N8N_TUYA_TEMPLATE_WF", "HPaa9jGQmpDex41t")
CURRENT_RADIATOR = "bf28a40b8154292c49cw1q"
HUB_NAME_HINTS = ("luca", "buhardilla", "smart ir")


def tuya_get(base: str, key: str, path: str) -> dict:
    headers = {"X-N8N-API-KEY": key, "Content-Type": "application/json"}
    src = json.loads(
        urllib.request.urlopen(
            urllib.request.Request(f"{base}/api/v1/workflows/{TEMPLATE_WF}", headers=headers)
        ).read()
    )
    token = copy.deepcopy(next(n for n in src["nodes"] if n["name"] == "Tuya Token"))
    http = copy.deepcopy(next(n for n in src["nodes"] if n["name"] == "Conexion sensor"))
    http["name"] = "Conexion sensor"
    js = (
        'const t=$("Tuya Token").first().json.result.access_token;'
        'if(!t) throw new Error("no token");'
        f'return [{{json:{{access_token:t,tuya_path:{json.dumps(path)}}}}}];'
    )
    prep = {
        "id": str(uuid.uuid4()),
        "name": "Prep",
        "type": "n8n-nodes-base.code",
        "typeVersion": 2,
        "position": [300, 0],
        "parameters": {"jsCode": js},
    }
    token["id"] = str(uuid.uuid4())
    http["id"] = str(uuid.uuid4())
    wh_path = f"ir-list-{uuid.uuid4().hex[:8]}"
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
        "name": "TEMP IR list",
        "nodes": [webhook, token, prep, http, respond],
        "connections": {
            "Webhook": {"main": [[{"node": "Tuya Token", "type": "main", "index": 0}]]},
            "Tuya Token": {"main": [[{"node": "Prep", "type": "main", "index": 0}]]},
            "Prep": {"main": [[{"node": "Conexion sensor", "type": "main", "index": 0}]]},
            "Conexion sensor": {"main": [[{"node": "Respond", "type": "main", "index": 0}]]},
        },
        "settings": {"executionOrder": "v1"},
    }
    try:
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
    except urllib.error.HTTPError as e:
        raise RuntimeError(f"workflow POST {e.code}: {e.read().decode(errors='replace')[:500]}") from e
    wid = (created.get("data") or created)["id"]
    try:
        urllib.request.urlopen(
            urllib.request.Request(f"{base}/api/v1/workflows/{wid}/activate", data=b"{}", method="POST", headers=headers)
        )
        time.sleep(2)
        last_err = "no webhook response"
        for wh_url in (f"{base}/webhook/{wh_path}", f"{base}/webhook-test/{wh_path}"):
            try:
                return json.loads(urllib.request.urlopen(wh_url, timeout=90).read())
            except urllib.error.HTTPError as e:
                body = e.read().decode(errors="replace")
                last_err = f"{e.code} {wh_url} {body[:500]}"
        raise RuntimeError(last_err)
    finally:
        try:
            urllib.request.urlopen(
                urllib.request.Request(
                    f"{base}/api/v1/workflows/{wid}/deactivate", data=b"{}", method="POST", headers=headers
                )
            )
        except Exception:
            pass
        urllib.request.urlopen(urllib.request.Request(f"{base}/api/v1/workflows/{wid}", method="DELETE", headers=headers))


def flatten_devices(payload: dict) -> list[dict]:
    if not payload.get("success"):
        return []
    r = payload.get("result")
    if isinstance(r, list):
        return r
    if isinstance(r, dict) and "devices" in r:
        return r["devices"]
    if isinstance(r, dict) and "list" in r:
        return r["list"]
    return []


def main() -> int:
    base = os.environ.get("N8N_BASE_URL", "").rstrip("/")
    key = os.environ.get("N8N_API_KEY", "")
    if not base or not key:
        print("N8N_BASE_URL and N8N_API_KEY required", file=sys.stderr)
        return 1

    cur = tuya_get(base, key, f"/v1.0/devices/{CURRENT_RADIATOR}")
    hub_id = None
    hub_name = None
    if cur.get("success"):
        r = cur.get("result") or {}
        hub_id = r.get("pid") or r.get("parent_id") or r.get("gateway_id")
        # infrared sub-device often has owner gateway in uuid/bind space
        for path_try in (
            f"/v1.0/devices/{CURRENT_RADIATOR}",
        ):
            pass
    # Scan home devices for Smart IR Luca
    for path in (
        "/v1.0/users/eu1698169819562OGqFr/devices",
        "/v1.0/homes/169957682/devices",
    ):
        batch = flatten_devices(tuya_get(base, key, path))
        for d in batch:
            name = str(d.get("name", "")).lower()
            cat = str(d.get("category", ""))
            did = d.get("id", "")
            if any(h in name for h in HUB_NAME_HINTS) and cat in ("wnykq", "infrared", "qt", "wg2") and d.get("sub") is not True:
                hub_id = hub_id or did
                hub_name = d.get("name")
        if not hub_id:
            for d in batch:
                name = str(d.get("name", "")).lower()
                if any(h in name for h in HUB_NAME_HINTS):
                    hub_id = hub_id or d.get("id")
                    hub_name = d.get("name")

    out = {"hub_id": hub_id, "hub_name": hub_name, "current_radiator_id": CURRENT_RADIATOR, "children": [], "errors": []}

    if not hub_id:
        out["errors"].append("hub_not_found_by_name_scan")
        # still list infrared/virtual containing current id's parent
    # Infrared sub-devices: /v1.0/infrareds/{hub_id}/remotes?page_no=1&page_size=50
    if hub_id:
        for sub_path in (
            f"/v1.0/infrareds/{hub_id}/remotes?page_no=1&page_size=50",
            f"/v1.0/devices/{hub_id}/sub-devices?page_no=1&page_size=50",
        ):
            resp = tuya_get(base, key, sub_path)
            if resp.get("success"):
                result = resp.get("result") or {}
                items = result if isinstance(result, list) else result.get("list") or result.get("remotes") or []
                for item in items:
                    rid = item.get("remote_id") or item.get("device_id") or item.get("id")
                    rname = item.get("remote_name") or item.get("name") or item.get("category_name")
                    cat = item.get("category") or item.get("remote_type") or item.get("dev_type_id")
                    online = item.get("online")
                    if rid:
                        detail = tuya_get(base, key, f"/v1.0/devices/{rid}")
                        if detail.get("success"):
                            r = detail["result"]
                            online = r.get("online", online)
                            cat = r.get("category", cat)
                            rname = r.get("name", rname)
                        out["children"].append(
                            {
                                "name": rname,
                                "device_id": rid,
                                "category": cat,
                                "online": online,
                                "in_workflow_now": rid == CURRENT_RADIATOR,
                            }
                        )
                if out["children"]:
                    break
            else:
                out["errors"].append(f"{sub_path}: {resp.get('code')} {resp.get('msg')}")

    # Fallback: scan all home devices for infrared_ac / virtual under same naming
    if not out["children"]:
        batch = flatten_devices(tuya_get(base, key, "/v1.0/users/eu1698169819562OGqFr/devices"))
        for d in batch:
            cat = str(d.get("category", ""))
            name = str(d.get("name", ""))
            if cat in ("infrared_ac", "infrared_tv", "infrared", "kt", "qn") or "air" in name.lower() or "radiator" in name.lower() or "luca" in name.lower():
                did = d.get("id", "")
                out["children"].append(
                    {
                        "name": name,
                        "device_id": did,
                        "category": cat,
                        "online": d.get("online"),
                        "in_workflow_now": did == CURRENT_RADIATOR,
                    }
                )

    print(json.dumps(out, indent=2, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())