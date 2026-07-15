# Registration Workflow Orchestrator

AWS Step Functions project that orchestrates a **registration validation workflow** with real Retry/Catch behavior against a flaky external API, then stores the consolidated report in Amazon S3.

Built specifically to demonstrate production-minded Step Functions skills: visual orchestration, exponential backoff, jitter, failure paths, and durable execution.

## Why this project

Hiring teams rarely see candidates who go beyond calling Lambda from Step Functions. This repository shows:

- A Standard Workflow state machine with clear business states
- Targeted retries only on `ExternalApiError`
- Catch path that persists failures after retries are exhausted
- Partitioned S3 output ready for analytics tools
- Local execution mode so reviewers can run the flow without an AWS account
- Infrastructure as Code with AWS SAM

## Architecture

```mermaid
flowchart LR
  Client[HTTP Client] --> Api[API Gateway HTTP API]
  Api --> StartFn[StartExecution Lambda]
  StartFn --> Sfn[Step Functions]
  Sfn --> Validate[Validate Lambda]
  Validate --> Enrich[Enrich Lambda]
  Enrich --> MockApi[Mock Credit Bureau API]
  Enrich -->|success| Consolidate[Consolidate Lambda]
  Enrich -->|retries exhausted| Failure[Failure Handler Lambda]
  Consolidate --> S3[(Amazon S3)]
  Failure --> S3
```

### State machine flow

| State | Responsibility |
| --- | --- |
| `ValidateInput` | Validates required fields, email and document format |
| `EnrichFromExternalApi` | Calls external API; Retry 3x with backoff + FULL jitter |
| `ConsolidateAndStore` | Builds decision report and writes to S3 |
| `HandleApiFailure` | Persists failure payload after retries are exhausted |
| `ValidationFailed` | Terminal Fail state for invalid input |

Retry policy on the external API task:

- Error: `ExternalApiError`
- Interval: 2 seconds
- Max attempts: 3
- Backoff rate: 2.0
- Jitter: `FULL`

## Project structure

```text
.
├── template.yaml                         # SAM infrastructure
├── statemachine/registration_workflow.asl.json
├── src/
│   ├── validate/                         # State 1
│   ├── enrich/                           # State 2 (calls external API)
│   ├── consolidate/                      # State 3 (S3 success output)
│   ├── failure_handler/                  # Catch path
│   ├── mock_api/                         # Flaky external API (50% failures)
│   └── start_execution/                  # HTTP entrypoint
├── events/                               # Sample payloads
├── tests/
└── start.py                              # Local CLI
```

## Prerequisites

- Python 3.12+
- [uv](https://github.com/astral-sh/uv)
- AWS CLI configured
- [AWS SAM CLI](https://docs.aws.amazon.com/serverless-application-model/latest/developerguide/install-sam-cli.html)

## Quick start (local, no AWS)

```bash
uv sync --group dev
uv run pytest
uv run python start.py local --event events/valid_registration.json --failure-rate 0.5
```

Force success or failure of the mock API:

```bash
uv run python start.py local --failure-rate 0
uv run python start.py local --failure-rate 1
```

## Deploy to AWS

```bash
cp samconfig.toml.example samconfig.toml
sam build
sam deploy --guided
```

Useful outputs after deploy:

- `ApiEndpoint` — `POST` to start a workflow
- `StateMachineArn` — open in AWS Console to inspect retries visually
- `OutputBucketName` — success reports under `registrations/` and failures under `failures/`
- `MockApiUrl` — independently callable mock bureau API

### Start an execution

```bash
curl -X POST "$API_ENDPOINT" \
  -H "Content-Type: application/json" \
  -d @events/valid_registration.json
```

Or via CLI:

```bash
export STATE_MACHINE_ARN="arn:aws:states:..."
uv run python start.py start-execution --event events/valid_registration.json
```

### Inspect results

1. Open the state machine in the AWS Step Functions console
2. Watch `EnrichFromExternalApi` retry on simulated 503 responses
3. Check S3:
   - `registrations/year=YYYY/month=MM/day=DD/{id}.json`
   - `failures/year=YYYY/month=MM/day=DD/{id}.json`

## Sample input

```json
{
  "registration_id": "reg-1001",
  "full_name": "Ana Silva",
  "email": "ana.silva@example.com",
  "document_number": "52998224725",
  "source": "web-form"
}
```

Sample success output decision:

- `APPROVED` — low risk
- `MANUAL_REVIEW` — medium risk
- `REJECTED` — high risk

## Scalability notes

| Concern | Approach in this project |
| --- | --- |
| Throughput | Standard Workflow for durable multi-step work; Express Workflow can replace it for very high volume |
| Retries | Exponential backoff + full jitter avoids thundering herd against the bureau |
| Storage | Date-partitioned S3 keys support Athena/Glue without redesign |
| Observability | X-Ray tracing enabled on the state machine; CloudWatch Logs for failures |
| Isolation | Dedicated failure prefix keeps poison messages out of the success dataset |
| Entry point | Async HTTP `202` start keeps API latency independent of workflow duration |

## Interview talking points

1. Why Retry belongs in Step Functions instead of inside the Lambda code
2. Difference between retryable `ExternalApiError` and non-retryable `ValidationError`
3. How Catch creates an explicit compensation/failure path instead of silent drops
4. When to choose Standard vs Express workflows
5. How S3 partitioning and lifecycle rules keep the design analytics-ready and cost-aware

## Cleanup

```bash
sam delete --stack-name registration-workflow
```
