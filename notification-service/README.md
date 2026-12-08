# Notification Service

The Notification Service is a Flask microservice on port `5003`. It stores appointment notification records in SQLite and publishes confirmation messages through Amazon SNS using boto3. The Appointment Service calls it after committing a booking. If publishing fails, the appointment remains confirmed and the failed notification is recorded separately.

## REST API

| Method | Endpoint | Purpose |
| --- | --- | --- |
| GET | `/health` | Check service health |
| GET | `/notifications` | List notification records |
| GET | `/notifications/{id}` | Retrieve a notification by ID |
| POST | `/notifications` | Record and publish a notification or retry a failed attempt |

### Create or retry a notification

Send `POST /notifications` with a JSON body. The IDs must be positive integers and the message must be a nonempty string.

```json
{
  "appointment_id": 501,
  "patient_id": 1,
  "message": "Your appointment has been confirmed."
}
```

A new successful publish returns HTTP `201 Created`.

```json
{
  "notification_id": 1,
  "appointment_id": 501,
  "status": "published",
  "sns_message_id": "example-message-id"
}
```

| Scenario | HTTP status | Behavior |
| --- | --- | --- |
| New notification publishes successfully | 201 | Stores the notification as published and returns the SNS message ID |
| Request repeats an already published appointment | 200 | Returns the existing record without publishing again |
| Retry of a failed notification succeeds | 200 | Publishes the originally stored message and updates the same record |
| SNS publication fails | 503 | Keeps the record with status `failed` |
| POST body or required fields are invalid | 400 | Rejects the request |
| GET requests an unknown notification ID | 404 | Returns an error |

To retry a failed notification, send a valid POST with the same `appointment_id`. The service uses the message already stored for that appointment.

## Database

The service owns its SQLite database, `notifications.db`. The `notifications` table stores `notification_id`, `appointment_id` (unique), `patient_id`, `message`, `status` (`published` or `failed`), `sns_message_id`, `error_description`, and `created_at`. Database files are excluded from Git.

## Configuration

| Variable | Purpose |
| --- | --- |
| `DATABASE_PATH` | Overrides the path to the SQLite database |
| `AWS_REGION` | AWS region of the SNS topic |
| `SNS_TOPIC_ARN` | Full ARN of the SNS Standard topic |

AWS authentication uses the boto3 credential provider chain. When supplying temporary Learner Lab credentials as environment variables, include the access key ID, secret access key, and session token. Refresh the credentials when the lab session expires. Keep credentials, `.env` files, and Kubernetes Secret values out of Git and screenshots.

The service needs `sns:Publish` and `sns:ListSubscriptionsByTopic` permissions on the designated topic. It checks for at least one confirmed email subscription before publishing.

### Verify email delivery

1. Use an SNS Standard topic in the team-designated AWS environment.
2. Subscribe a team-controlled test inbox and confirm the subscription from its email.
3. Configure the topic's region and full ARN, and provide credentials authorized for that topic.
4. Create a synthetic booking and check the notification result and the test inbox. The SNS message ID records publication. Receipt in the inbox verifies email delivery.

## Run locally

From the project root:

```bash
python -m pip install -r notification-service/requirements.txt
python notification-service/app.py
```

Verify the health endpoint at `http://localhost:5003/health`. Use the [Docker Compose guide](../DOCKER_SETUP.md) to run all three services together. On Kubernetes, the Notification Service is reachable within the application namespace at `http://notification-service:5003`. Follow the [Kubernetes deployment guide](../k8s/README.md) to configure the SNS topic, create or refresh the credentials Secret, and restart the deployment after configuration changes.

## Automated testing

Run the tests from the repository root after installing dependencies:

```bash
python -m pytest notification-service/tests/test_app.py -v
```

Tests use Flask's test client, isolated temporary SQLite databases, mocked SNS publishing, and synthetic records. They cover health, lists and lookups, request validation, successful publishing, persistence after publish failure, duplicate requests, and retries. They require no live AWS credentials.

The December 1, 2026 local verification recorded **14 passed**. See the [CI workflow](../.github/workflows/ci.yml) for automated checks on pull requests and pushes to `main`.

## Integration evidence

- The November 20, 2026 Learner Lab test verified direct SNS publishing and a Flask POST using synthetic data. The API returned HTTP `201`, status `published`, and an SNS message ID. The test email was received.
- Issue #21 verified SNS email delivery as part of the end-to-end booking workflow in both Docker Compose and Minikube. [Acceptance test evidence](../evidence/issue-21/README.md)
- See the [cross-service integration results](../docs/issue-12-integration-tests.md) and [Kubernetes security verification](../k8s/security/README.md) for related evidence.

## Troubleshooting

| Symptom | What to check |
| --- | --- |
| HTTP 503 when publishing | Check `AWS_REGION`, the full `SNS_TOPIC_ARN`, and credentials and permissions on that topic |
| No confirmed email subscriber | Confirm the subscription from the test inbox and verify its status in SNS |
| Expired Learner Lab credentials | Refresh all temporary credential values. On Kubernetes, update the Secret and restart the Notification Service |
| SNS returned a message ID but no email arrived | Verify the subscription, check the test inbox and spam folder, and allow for delivery delay |
| SQLite access error | Check `DATABASE_PATH`, directory permissions, and the volume mount if applicable |
