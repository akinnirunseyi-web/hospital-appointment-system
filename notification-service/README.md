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

## Planned Amazon SNS Integration

Amazon SNS is the external notification delivery service.

Required environment variables:

- AWS_REGION
- SNS_TOPIC_ARN

AWS credentials must be supplied securely through the
AWS credential provider chain or an appropriate IAM role.

The service requires sns:Publish permission for the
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

Run from the project root:

python -m pytest notification-service/tests/test_app.py -v

The initial test suite covers:
- Health endpoint
- Notification listing
- Unknown notification handling
- Missing required fields
- Mock SNS success
- Mock SNS failure and persistence
- Sequential duplicate prevention

Seven tests passed during local verification.

Mock SNS tests do not require an AWS account.

## Integration Notes

The Appointment Service sends an HTTP POST request to
the Notification Service after a booking is committed.

The Notification Service uses its own database and does
not modify the Appointment Service database.

Within Kubernetes, the service will be reachable through
the internal DNS name notification-service.

Real SNS delivery, Docker integration and Kubernetes
deployment will be verified in later project stages.
