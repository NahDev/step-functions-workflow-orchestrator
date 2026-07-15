"""CLI entrypoint for local demo and AWS workflow triggers."""

from __future__ import annotations

import argparse
import json
import logging
import os
import sys
import uuid
from pathlib import Path

logging.basicConfig(level=logging.INFO, format="%(levelname)s %(message)s")
logger = logging.getLogger("orchestrator")

ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT / "src"))


def start() -> None:
    parser = argparse.ArgumentParser(description="Registration workflow orchestrator")
    subparsers = parser.add_subparsers(dest="command", required=True)

    local_parser = subparsers.add_parser("local", help="Run the workflow locally (no AWS)")
    local_parser.add_argument(
        "--event",
        default=str(ROOT / "events" / "valid_registration.json"),
        help="Path to input JSON",
    )
    local_parser.add_argument(
        "--failure-rate",
        type=float,
        default=float(os.environ.get("MOCK_API_FAILURE_RATE", "0.5")),
    )
    local_parser.add_argument(
        "--output-dir",
        default=str(ROOT / "output"),
        help="Local folder used instead of S3",
    )

    start_parser = subparsers.add_parser("start-execution", help="Start AWS Step Functions execution")
    start_parser.add_argument(
        "--event",
        default=str(ROOT / "events" / "valid_registration.json"),
        help="Path to input JSON",
    )
    start_parser.add_argument(
        "--state-machine-arn",
        default=os.environ.get("STATE_MACHINE_ARN"),
        help="State machine ARN (or set STATE_MACHINE_ARN)",
    )

    args = parser.parse_args()

    if args.command == "local":
        _run_local(Path(args.event), args.failure_rate, Path(args.output_dir))
    elif args.command == "start-execution":
        _start_execution(Path(args.event), args.state_machine_arn)


def _load_event(event_path: Path) -> dict:
    payload = json.loads(event_path.read_text(encoding="utf-8"))
    payload.setdefault("registration_id", str(uuid.uuid4()))
    return payload


def _run_local(event_path: Path, failure_rate: float, output_dir: Path) -> None:
    os.environ["MOCK_API_FAILURE_RATE"] = str(failure_rate)
    os.environ["OUTPUT_BUCKET_NAME"] = "local-output"
    output_dir.mkdir(parents=True, exist_ok=True)

    from validate.app import ValidationError, start as validate_start
    from mock_api.app import start as mock_api_start
    from consolidate.app import _decision

    payload = _load_event(event_path)
    logger.info("Starting local workflow for %s", payload["registration_id"])

    try:
        validated = validate_start(payload)
    except ValidationError as error:
        logger.error("Validation failed: %s", error)
        sys.exit(1)

    max_attempts = 4
    enrichment = None
    last_error = None
    for attempt in range(1, max_attempts + 1):
        mock_response = mock_api_start({"document_number": validated["document_number"]})
        if mock_response["statusCode"] == 200:
            enrichment = json.loads(mock_response["body"])
            logger.info("External API succeeded on attempt %s", attempt)
            break
        last_error = json.loads(mock_response["body"])
        logger.warning("External API failed on attempt %s: %s", attempt, last_error.get("error"))

    if enrichment is None:
        failure_path = output_dir / "failures" / f"{validated['registration_id']}.json"
        failure_path.parent.mkdir(parents=True, exist_ok=True)
        failure_path.write_text(
            json.dumps(
                {
                    "registration_id": validated["registration_id"],
                    "status": "FAILED_AFTER_RETRIES",
                    "error": last_error,
                },
                indent=2,
            ),
            encoding="utf-8",
        )
        logger.error("Retries exhausted. Failure report: %s", failure_path)
        sys.exit(2)

    report = {
        **validated,
        "enrichment": enrichment,
        "enrichment_status": "SUCCESS",
        "decision": _decision(enrichment),
    }
    success_path = output_dir / "registrations" / f"{validated['registration_id']}.json"
    success_path.parent.mkdir(parents=True, exist_ok=True)
    success_path.write_text(json.dumps(report, indent=2), encoding="utf-8")
    logger.info("Workflow completed. Report: %s", success_path)
    print(json.dumps({"decision": report["decision"], "output": str(success_path)}, indent=2))


def _start_execution(event_path: Path, state_machine_arn: str | None) -> None:
    if not state_machine_arn:
        logger.error("STATE_MACHINE_ARN is required")
        sys.exit(1)

    import boto3

    payload = _load_event(event_path)
    client = boto3.client("stepfunctions")
    response = client.start_execution(
        stateMachineArn=state_machine_arn,
        name=f"reg-{payload['registration_id']}"[:80],
        input=json.dumps(payload),
    )
    print(
        json.dumps(
            {
                "registration_id": payload["registration_id"],
                "execution_arn": response["executionArn"],
            },
            indent=2,
        )
    )


if __name__ == "__main__":
    start()
