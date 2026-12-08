# Notification Service

## Overview
The Notification Service is an independent Flask microservice
responsible for recording hospital appointment notifications
and publishing confirmation messages through Amazon SNS.

- Framework: Python Flask
- Port: 5003
- Database: SQLite (notifications.db)
- AWS integration: boto3 with Amazon SNS

## REST API Endpoints

| Method | Endpoint | Description |
|--------|----------|-------------|
| POST | /notifications | Create and publish a notification |
| GET | /notifications | List notification records |
| GET | /notifications/{id} | Retrieve a notification by ID |
| GET | /health | Check service health |

## Create Notification

POST /notifications

Example request:

{
  "appointment_id": 501,
  "patient_id": 1,
  "message": "Your appointment has been confirmed."
}

Successful SNS publication returns HTTP 201 with:

{
  "notification_id": 1,
  "appointment_id": 501,
  "status": "published",
  "sns_message_id": "example-message-id"
}

If SNS publication fails, the service records the failure
and returns HTTP 503.

A repeated request with the same appointment_id returns
the existing notification with HTTP 200 without republishing.

Invalid requests return HTTP 400.
Unknown notification IDs return HTTP 404.

## Database

The service uses its own SQLite database.

The notifications table stores:
- notification_id
- appointment_id (unique)
- patient_id
- message
- status (published or failed)
- sns_message_id
- error_description
- created_at

Database files are excluded from Git.

## Amazon SNS Integration

Amazon SNS is the external notification delivery service.

Required environment variables:

- AWS_REGION
- SNS_TOPIC_ARN

AWS credentials must be supplied securely through the
AWS credential provider chain or an appropriate IAM role.

The service requires sns:Publish and sns:ListSubscriptionsByTopic permissions for the
designated SNS topic.

For the final demonstration:
1. Agree on one team-designated AWS account.
2. Create an SNS Standard topic.
3. Subscribe a team-controlled test email address.
4. Confirm the email subscription.
5. Configure the topic ARN, region and AWS authentication.
6. Publish a notification and verify the test inbox.

SNS acceptance does not guarantee email delivery.
Only confirmed topic subscribers receive SNS emails.

Do not commit AWS credentials or .env files to Git.

## Local Setup

Install dependencies:

pip install -r notification-service/requirements.txt

Start the service from the project root:

python notification-service/app.py

The service listens on port 5003.


## Automated Testing

The Notification Service uses pytest for automated API testing.

### Testing Conventions

- Tests are located in `notification-service/tests/test_app.py`.
- Test functions use the `test_` naming convention.
- Flask's test client is used to validate API endpoints.
- Each test uses an isolated temporary SQLite database.
- The database schema is initialized using the service's database module.
- AWS SNS publishing is mocked to prevent calls to live AWS resources.
- Tests use synthetic appointment IDs, patient IDs, and messages.
- Tests must not depend on production data or AWS credentials.

### Running Tests Locally

From the project root:

```bash
python -m pytest notification-service/tests/test_app.py -v
```

Alternatively, from the `notification-service` directory:

```bash
python -m pytest tests/test_app.py -v
```

Install the dependencies before running the tests.

### Test Coverage

The automated test suite covers:

- Health endpoint availability.
- Empty and populated notification listings.
- Successful notification creation and SQLite persistence.
- Successful retrieval of an existing notification by ID.
- HTTP 404 for nonexistent notifications.
- HTTP 400 for missing required fields.
- HTTP 400 for invalid appointment IDs, patient IDs, and messages.
- Successful SNS publishing using a mock.
- SNS publishing failures and database persistence.
- Duplicate notification handling without repeated SNS publishing.

### Local Test Results

Verification date: November 17, 2026.

- Total tests: 13
- Passed: 13
- Failed: 0
- Execution time: 1.19 seconds

All tests passed locally using isolated SQLite databases and mocked SNS dependencies.

No production data, live AWS resources, or AWS credentials were required.


## Integration Notes

The Appointment Service sends an HTTP POST request to
the Notification Service after a booking is committed.

The Notification Service uses its own database and does
not modify the Appointment Service database.

Within Kubernetes, the service will be reachable through
the internal DNS name notification-service.

Real SNS delivery, Docker integration
and Kubernetes deployment have been verified.

### Real Amazon SNS Integration Test — November 20, 2026

Real Amazon SNS integration was successfully tested using an AWS Academy Learner Lab account.

- Created the SNS Standard topic `hospital-appointment-notifications` in `us-east-1`.
- Configured and confirmed an email subscription.
- Successfully published notifications using AWS CLI and the Python `boto3` SNS client.
- Tested the Flask `POST /notifications` endpoint using synthetic appointment and patient IDs.
- Flask returned HTTP `201 Created`, notification status `published`, and an SNS Message ID.
- Confirmed receipt of the notification email in Gmail.
- All 17 automated tests passed using mocked SNS dependencies.
- AWS credentials were kept outside the Git repository.

**Result:** Real SNS publishing and email delivery were verified successfully.

## Final Deployment and Configuration Update

Verification date: December 1, 2026.

### Environment Variables

| Variable | Purpose |
|---|---|
| DATABASE_PATH | SQLite database file location |
| AWS_REGION | AWS region containing the SNS topic |
| SNS_TOPIC_ARN | ARN of the designated SNS topic |

The default database location is notifications.db
inside the notification-service directory.

AWS authentication uses the boto3 credential provider
chain. Temporary session credentials must include the
AWS session token.

### Amazon SNS Requirements

Amazon SNS integration is implemented.

Required IAM permissions on the designated topic:

- sns:Publish
- sns:ListSubscriptionsByTopic

At least one confirmed email subscription is required
before the service attempts to publish a notification.

Never commit AWS credentials or Kubernetes Secret values
to the repository.

### Notification Retry Behaviour

- New successful notification: HTTP 201.
- Previously published notification: HTTP 200 without republishing.
- Successful retry of a failed notification: HTTP 200.
- SNS publication failure: HTTP 503.
- Invalid request: HTTP 400.
- Unknown notification ID: HTTP 404.

Failed notifications retain their database record and
can be retried using the same appointment_id.
Retries use the originally stored message.

### Latest Automated Test Results

Command executed on Windows:

    py -m pytest notification-service/tests/test_app.py -v

Results:

- Python version: 3.14.0
- pytest version: 9.2.0
- Total tests: 14
- Passed: 14
- Failed: 0
- Execution time: 0.57 seconds

These results supersede earlier test counts for the
current documentation branch.

### Deployment Status

- Real Amazon SNS publishing and email delivery previously verified.
- Docker-based end-to-end integration previously verified.
- Kubernetes deployment and service health checks previously verified.
- Kubernetes database integrity and write transaction tests passed.
- Issue #21 verified SNS email delivery in Docker Compose and Minikube. See the [acceptance test evidence](../evidence/issue-21/README.md).

See ../docs/issue-12-integration-tests.md for integration details,
../k8s/README.md for Kubernetes deployment, and
../k8s/security/README.md for security verification.

Live SNS authentication within Kubernetes was not verified
during Issue #17 security testing.

### Troubleshooting

| Problem | Recommended action |
|---|---|
| HTTP 503 | Check SNS configuration, credentials and permissions |
| Missing SNS configuration | Verify AWS_REGION and SNS_TOPIC_ARN |
| No confirmed email subscriber | Confirm the SNS email subscription |
| Expired AWS credentials | Obtain fresh authorized credentials |
| SQLite access error | Check DATABASE_PATH and directory permissions |
| Python command unavailable on Windows | Try the py launcher |

Use synthetic patient and appointment identifiers during testing.
