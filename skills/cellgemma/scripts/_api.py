"""
Shared HTTP helpers for the cellgemma skill (stdlib only).
"""

from __future__ import annotations

import json
import sys
import time
from typing import Any
from urllib.error import HTTPError, URLError
from urllib.request import Request, urlopen

from security_utils import validate_artifact_url, validate_results_payload

WORKFLOW_NAME = "cellgemma_v1"
TERMINAL_WORKFLOW_STATES = {"COMPLETED", "FAILED", "STOPPED"}
RESULTS_URL_TEMPLATE = "https://fastfold.ai/cellgemma/results/{workflow_id}"

MISSING_KEY_MESSAGE = (
    "Error: FASTFOLD_API_KEY is not configured. "
    "Set it in the environment or a workspace .env (see references/.env.example)."
)


def http_json(
    base_url: str,
    method: str,
    path: str,
    *,
    api_key: str,
    body: dict | None = None,
    timeout: float = 120.0,
) -> dict:
    """Call the FastFold API and return the JSON object. Exits non-zero on any failure."""
    headers: dict[str, str] = {
        "Accept": "application/json",
        "X-API-Key": api_key,
        "User-Agent": f"fastfold-skills/{WORKFLOW_NAME}",
    }
    data: bytes | None = None
    if body is not None:
        headers["Content-Type"] = "application/json"
        data = json.dumps(body).encode("utf-8")
    url = f"{base_url.rstrip('/')}{path}"
    request = Request(url=url, method=method, headers=headers, data=data)
    try:
        with urlopen(request, timeout=timeout) as response:
            raw = response.read().decode("utf-8", errors="replace")
            status = response.getcode()
    except HTTPError as error:
        status = error.code
        raw = error.read().decode("utf-8", errors="replace")
    except URLError as error:
        sys.exit(f"Error: Network error while requesting {url}: {error.reason}")

    if status == 401:
        sys.exit("Error: Unauthorized. Check FASTFOLD_API_KEY.")
    try:
        payload = json.loads(raw) if raw else {}
    except json.JSONDecodeError:
        sys.exit(f"Error: API returned invalid JSON from {url} (status {status}).")
    if status not in (200, 201):
        message = payload.get("message") if isinstance(payload, dict) and payload.get("message") else raw
        sys.exit(f"Error: {status} from {method} {url} - {message}")
    return validate_results_payload(payload)


def first_task(workflow: dict) -> dict:
    tasks = workflow.get("tasks")
    if isinstance(tasks, list) and tasks and isinstance(tasks[0], dict):
        return tasks[0]
    return {}


def task_result(workflow: dict) -> dict[str, Any]:
    """The saved CellGemma result, or {} while it is not written yet."""
    raw = first_task(workflow).get("result_raw_json")
    result = raw.get("result") if isinstance(raw, dict) else None
    return result if isinstance(result, dict) else {}


def task_artifacts(workflow: dict) -> list[dict[str, Any]]:
    raw = first_task(workflow).get("result_raw_json")
    artifacts = raw.get("artifacts") if isinstance(raw, dict) else None
    return [item for item in artifacts if isinstance(item, dict)] if isinstance(artifacts, list) else []


def get_workflow(base_url: str, api_key: str, workflow_id: str) -> dict:
    return http_json(base_url, "GET", f"/v1/workflows/{workflow_id}", api_key=api_key)


def wait_for_result(
    base_url: str,
    api_key: str,
    workflow_id: str,
    *,
    timeout: float,
    poll_interval: float,
    results_timeout: float = 90.0,
) -> dict:
    """
    Poll until the run reaches a terminal state and, when COMPLETED, until the
    result is saved. The status can turn COMPLETED a few seconds before the
    result is written, so a COMPLETED run with an empty result is polled again.
    """
    deadline = time.monotonic() + timeout
    while True:
        workflow = get_workflow(base_url, api_key, workflow_id)
        status = str(workflow.get("status") or "").upper()
        print(f"[cellgemma] {workflow_id} status: {status or 'UNKNOWN'}", file=sys.stderr)
        if status in TERMINAL_WORKFLOW_STATES:
            break
        if time.monotonic() >= deadline:
            sys.exit(2)
        time.sleep(poll_interval)

    if status != "COMPLETED":
        return workflow
    results_deadline = time.monotonic() + results_timeout
    while not task_result(workflow) and time.monotonic() < results_deadline:
        time.sleep(3)
        workflow = get_workflow(base_url, api_key, workflow_id)
    return workflow


def download_artifact(url: str, destination: str, *, timeout: float = 120.0) -> int:
    """Download a FastFold-hosted artifact to a local path; returns bytes written."""
    safe_url = validate_artifact_url(url)
    request = Request(url=safe_url, method="GET", headers={"User-Agent": "fastfold-skills"})
    try:
        with urlopen(request, timeout=timeout) as response:
            data = response.read()
    except (HTTPError, URLError) as error:
        sys.exit(f"Error: could not download artifact: {error}")
    with open(destination, "wb") as handle:
        handle.write(data)
    return len(data)
