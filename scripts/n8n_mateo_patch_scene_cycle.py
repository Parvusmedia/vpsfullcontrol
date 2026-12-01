#!/usr/bin/env python3
"""Mateo: <21C triggers tap-to-run scene API or 30min scene emulation (Calefa HabMatute)."""

from __future__ import annotations

import json
import os
import re
import sys
import urllib.request
from pathlib import Path

WORKFLOW_ID = "DYJV0r0Z86pQIHH8"
ROOT = Path(__file__).resolve().parent
MARKER = "store.mateo_sensor_offline_stopped = false;"
CONFIG_PATCH = """return [{json:{
  room:"Mateo",
  sensor_id:"bf7634a37dd4e94e17r4pg",
  fallback_sensor_id:"bf710b6a414e209e74ez9o",
  fallback_room:"Habitacion principal",
  radiator_id:"bfa6454e40fd2820fdwlra",
  ir_hub_id:"bf89c842ee56fd3393t695",
  temperature_code:"temp_current",
  scale:1,
  min_c:21,
  target_c:21,
  target_mode:"heat",
  target_fan:"auto",
  use_scene_cycle:true,
  scene_name:"Calefa HabMatute 30min",
  scene_cycle_minutes:30,
  scene_target_c:22,
  tap_to_run_home_id:169957682,
  tap_to_run_scene_id:"",
  max_age_minutes:30,
  auto_off_minutes:30,
  auto_off_above_c:22,
  smartlife_uid:"eu1698169819562OGqFr",
  push_biz_type:18,
  push_template_id:"PUSH_7146108284",
  push_template_use_params:true,
  notify_on_heat:true,
  dry_run:false,
  manual_commands:true,
  force_ac_test:false
}}];"""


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
    tail = (ROOT / "n8n_mateo_scene_cycle_tail.js").read_text(encoding="utf-8").strip()
    decidir = next(n for n in wf["nodes"] if n["name"] == "Decidir temperatura")
    code = decidir["parameters"]["jsCode"]
    if MARKER not in code:
        print("Marker not found in Decidir temperatura", file=sys.stderr)
        return 1
    head = code.split(MARKER, 1)[0]
    new_code = head + MARKER + "\n" + tail
    decidir["parameters"]["jsCode"] = new_code

    conf = next(n for n in wf["nodes"] if n["name"] == "Configuracion")
    conf["parameters"]["jsCode"] = CONFIG_PATCH

    validar = next(n for n in wf["nodes"] if n["name"] == "Validar resultado")
    vjs = validar["parameters"]["jsCode"]
    if "scene_trigger" not in vjs:
        vjs = vjs.replace(
            "if (r.success !== true) throw new Error(",
            'const sceneOk = ["scene_trigger", "scene_emulation_start", "scene_cycle_off"].includes(s.reason);\n'
            "if (!sceneOk && r.success !== true) throw new Error(",
        )
        validar["parameters"]["jsCode"] = vjs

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
    allowed["saveManualExecutions"] = True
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
                "updatedAt": updated.get("updatedAt"),
                "use_scene_cycle": True,
                "scene_cycle_minutes": 30,
                "tap_to_run_scene_id": "",
                "note": "Emulación activa hasta tap_to_run_scene_id + API Scene suscrita",
            },
            indent=2,
            ensure_ascii=False,
        )
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())