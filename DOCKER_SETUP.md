# Docker Compose Setup

This guide runs the Patient, Appointment, and Notification Services together on one machine with Docker Compose v2. Install Docker with Linux container support, start Docker Desktop if applicable, and run the commands from the repository root.

## Images, network, and storage

| Service | Build context | Host port | SQLite volume |
| --- | --- | --- | --- |
| Patient | `./patient-service` | 5001 | `patient_data` |
| Appointment | `./appointment-service` | 5002 | `appointment_data` |
| Notification | `./notification-service` | 5003 | `notification_data` |

Each service has its own Dockerfile. The images use Python 3.12, install the service requirements, and start Flask as a non-root user. The Appointment image also includes the booking templates. Compose mounts the named volumes at `/app/data` and uses the `hospital-network` bridge for internal service discovery. The Appointment Service depends on healthy Patient and Notification Services.

## Start and verify

```powershell
docker compose config --quiet
docker compose up -d --build --wait
docker compose ps
```

Verify the health endpoints return HTTP `200`:

```powershell
curl.exe -fsS http://localhost:5001/health
curl.exe -fsS http://localhost:5002/health
curl.exe -fsS http://localhost:5003/health
```

On Bash, use `curl` in place of `curl.exe`. Open [http://localhost:5002/booking](http://localhost:5002/booking) in the browser. Register a synthetic patient, book an available slot, and refresh the page to check that the slot is no longer listed.

Run `docker compose down` to stop the stack and preserve its data. The `-v` option also removes the database volumes, so reserve it for an intentional reset of disposable test data.

## Environment variables

| Variable | Service | In this Compose setup |
| --- | --- | --- |
| `DATABASE_PATH` | All | Set to the service's SQLite file under `/app/data` |
| `PATIENT_SERVICE_URL` | Appointment | Set to `http://patient-service:5001` |
| `NOTIFICATION_SERVICE_URL` | Appointment | Set to `http://notification-service:5003` |
| `AWS_REGION` | Notification | Set in your shell or a local Compose `.env` file for live SNS |
| `SNS_TOPIC_ARN` | Notification | Set to the full ARN of the topic you can access |
| `AWS_ACCESS_KEY_ID`, `AWS_SECRET_ACCESS_KEY`, `AWS_SESSION_TOKEN` | Notification | Pass through the temporary local override below when using Learner Lab credentials |

## Enable live SNS email delivery

Use a Standard SNS topic that your active credentials can access. Confirm an email subscription in a team-controlled test inbox. The Notification Service needs `sns:ListSubscriptionsByTopic` and `sns:Publish` on the topic. See the [Notification Service guide](notification-service/README.md). Export the AWS variables above into your local shell using the active session. Keep credentials out of Git, Compose files, and screenshots.

The base Compose file passes the SNS region and ARN to Notification Service. Add the following temporary override to pass the Learner Lab credential variables through to the container. The PowerShell block creates an override outside the repository containing variable references.

```powershell
$snsOverride = Join-Path ([System.IO.Path]::GetTempPath()) ("hospital-sns-" + [guid]::NewGuid() + ".yml")
@'
services:
  notification-service:
    environment:
      AWS_ACCESS_KEY_ID: ${AWS_ACCESS_KEY_ID:?Set AWS_ACCESS_KEY_ID}
      AWS_SECRET_ACCESS_KEY: ${AWS_SECRET_ACCESS_KEY:?Set AWS_SECRET_ACCESS_KEY}
      AWS_SESSION_TOKEN: ${AWS_SESSION_TOKEN:?Set AWS_SESSION_TOKEN}
      AWS_REGION: ${AWS_REGION:?Set AWS_REGION}
      SNS_TOPIC_ARN: ${SNS_TOPIC_ARN:?Set SNS_TOPIC_ARN}
'@ | Set-Content -Path $snsOverride -Encoding ascii

docker compose -f docker-compose.yml -f $snsOverride config --quiet
docker compose -f docker-compose.yml -f $snsOverride up -d --build --wait
```

Book a fresh appointment and verify the details in the subscribed test inbox. If Learner Lab credentials expire, refresh all three credential variables and rerun the override-based `up` command with `--force-recreate notification-service`. The [Issue #21 acceptance evidence](evidence/issue-21/README.md) records booking and email delivery checks.

## Cross-service integration tests

The CI workflow uses an isolated Compose project and the test override. Run these commands from a shell with Python and Docker available:

```powershell
python -m pip install pytest requests
docker compose -p hospital-integration-test -f docker-compose.yml -f docker-compose.test.yml up -d --build --wait
python -m pytest tests/test_cross_service.py -v
docker compose -p hospital-integration-test -f docker-compose.yml -f docker-compose.test.yml down
```

Stop another local stack first if it occupies the same test ports. See the [CI workflow](.github/workflows/ci.yml) and [integration results](docs/issue-12-integration-tests.md).

## Troubleshooting

| Symptom | First check |
| --- | --- |
| Host port already allocated | Check `docker ps` for another container and identify any host process using the port |
| Service fails its health check | Run `docker compose ps` and `docker compose logs --tail=100 <service>` |
| Internal service request fails | Verify the target service is healthy and the URL uses its Compose service name and container port |
| Booking confirms but no email arrives | Check that the override was used, credentials are current, the topic ARN and region match, and the subscription is confirmed |
| Records appear missing | Check the Compose project name and the associated database volumes |
