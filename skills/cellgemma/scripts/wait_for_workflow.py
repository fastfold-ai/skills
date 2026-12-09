#!/usr/bin/env python3
"""
Wait for a CellGemma run to finish and for its result to be saved.

stdout: one JSON object (workflow_id, status, results_url, result_ready).
Exit codes: 0 COMPLETED with a result, 1 FAILED/STOPPED, 2 timeout,
3 COMPLETED but the result never appeared.
"""

from __future__ import annotations

import argparse
import json
import sys

from _api import MISSING_KEY_MESSAGE, RESULTS_URL_TEMPLATE, task_result, wait_for_result
from load_env import resolve_fastfold_api_key
from security_utils import validate_base_url, validate_workflow_id


def main() -> None:
    parser = argparse.ArgumentParser(description="Wait for a CellGemma run.")
    parser.add_argument("workflow_id", help="Workflow ID (UUID).")
    parser.add_argument("--timeout", type=float, default=1800.0, help="Seconds to wait for a terminal status.")
    parser.add_argument("--poll-interval", type=float, default=8.0, help="Seconds between status checks.")
    parser.add_argument("--base-url", default="https://api.fastfold.ai", help="API base URL.")
    args = parser.parse_args()

    api_key = resolve_fastfold_api_key()
    if not api_key:
        sys.exit(MISSING_KEY_MESSAGE)
    base_url = validate_base_url(args.base_url)
    workflow_id = validate_workflow_id(args.workflow_id)

    workflow = wait_for_result(base_url, api_key, workflow_id, timeout=args.timeout, poll_interval=args.poll_interval)
    status = str(workflow.get("status") or "").upper()
    ready = bool(task_result(workflow))
    print(
        json.dumps(
            {
                "workflow_id": workflow_id,
                "status": status,
                "result_ready": ready,
                "results_url": RESULTS_URL_TEMPLATE.format(workflow_id=workflow_id),
            },
            indent=2,
        )
    )
    if status != "COMPLETED":
        sys.exit(1)
    if not ready:
        sys.exit(3)


if __name__ == "__main__":
    main()
