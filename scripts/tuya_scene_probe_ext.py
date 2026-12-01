#!/usr/bin/env python3
"""Extra Tuya scene/home probes via n8n (read-only)."""
from __future__ import annotations

import json
import os
import sys

from tuya_list_tap_to_run import tuya_get  # noqa: E402 — same directory on VPS


def main() -> int:
    base = os.environ.get("N8N_BASE_URL", "").rstrip("/")
    key = os.environ.get("N8N_API_KEY", "")
    if not base or not key:
        print("N8N env required", file=sys.stderr)
        return 1
    uid = "eu1698169819562OGqFr"
    home = "169957682"
    paths = [
        f"/v1.0/users/{uid}/homes",
        f"/v1.0/homes/{home}/details",
        f"/v1.0/homes/{home}/rooms",
        f"/v1.0/homes/{home}/groups",
        f"/v1.0/homes/{home}/automations",
        f"/v2.0/cloud/scene/rule/space/{home}/rules?page_size=50",
        f"/v1.0/iot-03/automations?page_no=1&page_size=50",
    ]
    out = {}
    for p in paths:
        try:
            out[p] = tuya_get(base, key, p)
        except Exception as e:
            out[p] = {"error": str(e)}
    print(json.dumps(out, indent=2, ensure_ascii=False))
    matches = []
    blob = json.dumps(out, ensure_ascii=False).lower()
    for kw in ("calefa", "matute", "mateo", "scene", "tap"):
        if kw in blob:
            matches.append(kw)
    print("keywords", matches)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())