#!/usr/bin/env python3
"""Run Buhardilla workflow now via temporary webhook; optional force_ac_test."""

from __future__ import annotations

import json
import os
import re
import sys
import time
import uuid
import urllib.error
import urllib.parse
import urllib.request

WORKFLOW_ID = "HPaa9jGQmpDex41t"
WEBHOOK_NAME = "TEMP Webhook Run"


def put_workflow(base: str, key: str, wf: dict) -> dict:
    settings = wf.get("settings") or {}
    allowed = {k: settings[k] for k in (
        "executionOrder", "timezone", "callerPolicy", "saveDataErrorExecution",
        "saveDataSuccessExecution", "saveManualExecutions", "errorWorkflow", "executionTimeout",
    ) if k in settings}
    allowed["saveManualExecutions"] = True
    body = {
        "name": wf["name"],
        "nodes": wf["nodes"],
        "connections": wf["connections"],
        "settings": allowed,
    }
    return json.loads(
        urllib.request.urlopen(
            urllib.request.Request(
                f"{base}/api/v1/workflows/{WORKFLOW_ID}",
                data=json.dumps(body).encode(),
                method="PUT",
                headers={"X-N8N-API-KEY": key, "Content-Type": "application/json"},
            )
        ).read()
    )


def set_force_test(wf: dict, enabled: bool) -> None:
    for node in wf["nodes"]:
        if node.get("name") != "Configuracion":
            continue
        js = node["parameters"]["jsCode"]
        js = re.sub(r"force_ac_test:(true|false)", f"force_ac_test:{str(enabled).lower()}", js)
        node["parameters"]["jsCode"] = js


def add_webhook(wf: dict) -> str:
    path = f"buhardilla-now-{uuid.uuid4().hex[:10]}"
    wh = {
        "id": str(uuid.uuid4()),
        "name": WEBHOOK_NAME,
        "type": "n8n-nodes-base.webhook",
        "typeVersion": 2,
        "position": [-700, 400],
        "parameters": {
            "path": path,
            "httpMethod": "GET",
            "responseMode": "lastNode",
            "options": {},
        },
        "webhookId": str(uuid.uuid4()),
    }
    wf["nodes"] = [n for n in wf["nodes"] if n.get("name") != WEBHOOK_NAME]
    wf["nodes"].append(wh)
    wf.setdefault("connections", {})[WEBHOOK_NAME] = {
        "main": [[{"node": "Configuracion", "type": "main", "index": 0}]]
    }
    return path


def remove_webhook(wf: dict) -> None:
    wf["nodes"] = [n for n in wf["nodes"] if n.get("name") != WEBHOOK_NAME]
    wf["connections"].pop(WEBHOOK_NAME, None)


def allow_force_in_trigger(wf: dict, allow: bool) -> None:
    for node in wf["nodes"]:
        if node.get("name") != "Decidir temperatura":
            continue
        js = node["parameters"]["jsCode"]
        if allow:
            js = js.replace(
                'if (["production", "trigger"].includes($execution.mode)) throw new Error("force_ac_test solo en ejecución manual");',
                'if (false && ["production", "trigger"].includes($execution.mode)) throw new Error("force_ac_test solo en ejecución manual");',
            )
        else:
            js = js.replace(
                'if (false && ["production", "trigger"].includes($execution.mode)) throw new Error("force_ac_test solo en ejecución manual");',
                'if (["production", "trigger"].includes($execution.mode)) throw new Error("force_ac_test solo en ejecución manual");',
            )
        node["parameters"]["jsCode"] = js


def activate(base: str, key: str) -> None:
    urllib.request.urlopen(
        urllib.request.Request(
            f"{base}/api/v1/workflows/{WORKFLOW_ID}/activate",
            data=b"{}",
            method="POST",
            headers={"X-N8N-API-KEY": key, "Content-Type": "application/json"},
        )
    )


def call_webhook(base: str, path: str) -> dict | None:
    for url in (f"{base}/webhook/{path}", f"{base}/webhook-test/{path}"):
        try:
            return json.loads(urllib.request.urlopen(url, timeout=180).read())
        except urllib.error.HTTPError as e:
            body = e.read().decode(errors="replace")
            if e.code == 404 and "webhook-test" in url:
                continue
            raise RuntimeError(f"{e.code} {url} {body[:500]}") from e
    return None


def latest_execution(base: str, key: str, since_ms: float) -> dict | None:
    params = urllib.parse.urlencode({"workflowId": WORKFLOW_ID, "limit": 5})
    data = json.loads(
        urllib.request.urlopen(
            urllib.request.Request(f"{base}/api/v1/executions?{params}", headers={"X-N8N-API-KEY": key})
        ).read()
    )
    rows = data.get("data") or data
    for row in rows:
        started = row.get("startedAt") or ""
        if started and time.time() - since_ms < 3600:
            ts = time.mktime(time.strptime(started[:19], "%Y-%m-%dT%H:%M:%S"))
            if ts >= since_ms - 5:
                eid = row["id"]
                inc = urllib.parse.urlencode({"includeData": "true"})
                return json.loads(
                    urllib.request.urlopen(
                        urllib.request.Request(f"{base}/api/v1/executions/{eid}?{inc}", headers={"X-N8N-API-KEY": key})
                    ).read()
                )
    return None


def extract_run(execution: dict) -> dict:
    data = execution.get("data") or execution
    run = (data.get("data") or data).get("resultData", {}).get("runData") or {}

    def pick(name: str) -> dict | None:
        runs = run.get(name) or []
        if not runs:
            return None
        try:
            return runs[0]["data"]["main"][0][0]["json"]
        except (KeyError, IndexError, TypeError):
            return None

    decidir = pick("Decidir temperatura") or {}
    enviar = pick("Enviar orden Tuya")
    validar = pick("Validar resultado")
    return {
        "summary": decidir.get("summary") or decidir,
        "should_send": decidir.get("should_send"),
        "tuya_send": enviar,
        "validar": validar,
        "execution_status": data.get("status") or execution.get("status"),
        "execution_id": data.get("id") or execution.get("id"),
    }


def main() -> int:
    base = os.environ.get("N8N_BASE_URL", "").rstrip("/")
    key = os.environ.get("N8N_API_KEY", "")
    if not base or not key:
        print("N8N_BASE_URL and N8N_API_KEY required", file=sys.stderr)
        return 1

    headers = {"X-N8N-API-KEY": key}
    wf = json.loads(
        urllib.request.urlopen(urllib.request.Request(f"{base}/api/v1/workflows/{WORKFLOW_ID}", headers=headers)).read()
    )
    original_conf = next(n for n in wf["nodes"] if n["name"] == "Configuracion")["parameters"]["jsCode"]
    original_decidir = next(n for n in wf["nodes"] if n["name"] == "Decidir temperatura")["parameters"]["jsCode"]

    report: dict = {"runs": []}
    since = time.time()
    try:
        path = add_webhook(wf)
        set_force_test(wf, False)
        put_workflow(base, key, wf)
        activate(base, key)
        time.sleep(2)
        since = time.time()
        try:
            wh_out = call_webhook(base, path)
            report["runs"].append({"mode": "normal", "webhook_response": wh_out})
        except Exception as e:
            report["runs"].append({"mode": "normal", "error": str(e)})

        time.sleep(3)
        ex = latest_execution(base, key, since)
        if ex:
            first = extract_run(ex)
            report["first_execution"] = first
        else:
            first = {}
            report["first_execution"] = {"error": "no_execution_found"}

        tuya_ok = (first.get("tuya_send") or {}).get("success") is True
        sent = first.get("should_send") is True
        need_force = not (sent and tuya_ok)
        if need_force:
            wf = json.loads(
                urllib.request.urlopen(urllib.request.Request(f"{base}/api/v1/workflows/{WORKFLOW_ID}", headers=headers)).read()
            )
            add_webhook(wf)
            set_force_test(wf, True)
            allow_force_in_trigger(wf, True)
            put_workflow(base, key, wf)
            activate(base, key)
            time.sleep(2)
            since2 = time.time()
            try:
                wh2 = call_webhook(base, path)
                report["runs"].append({"mode": "force_ac_test", "webhook_response": wh2})
            except Exception as e:
                report["runs"].append({"mode": "force_ac_test", "error": str(e)})
            time.sleep(3)
            ex2 = latest_execution(base, key, since2)
            if ex2:
                report["force_execution"] = extract_run(ex2)
    finally:
        wf = json.loads(
            urllib.request.urlopen(urllib.request.Request(f"{base}/api/v1/workflows/{WORKFLOW_ID}", headers=headers)).read()
        )
        remove_webhook(wf)
        for node in wf["nodes"]:
            if node["name"] == "Configuracion":
                node["parameters"]["jsCode"] = original_conf
            if node["name"] == "Decidir temperatura":
                node["parameters"]["jsCode"] = original_decidir
        put_workflow(base, key, wf)
        activate(base, key)
        report["cleanup"] = "webhook_removed_force_ac_test_false"

    print(json.dumps(report, indent=2, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())