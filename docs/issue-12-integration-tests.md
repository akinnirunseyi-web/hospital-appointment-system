# Issue #12 — End-to-End Appointment Booking Integration

**Verification date:** 19 November 2026
**Branch:** feature/issue-12-appointment-booking-integration
**Environment:** Windows 11, Git Bash, Docker Desktop, Docker Compose

## 1. Objective

This document records the implementation and verification evidence for the end-to-end appointment booking workflow across the Patient, Appointment, and Notification microservices.

Each service owns its own SQLite database. Services communicate through REST APIs and do not directly access another service's database.

## 2. Integration workflow

1. A client registers or selects a synthetic patient.
2. The client submits a booking through POST /appointments.
3. Appointment Service validates the patient using GET /patients/{id} on Patient Service.
4. Appointment Service atomically reserves the available slot and commits the appointment.
5. Appointment Service requests a confirmation through POST /notifications.
6. Notification Service records the notification and attempts to publish it through Amazon SNS.
7. The notification publishing outcome is reported separately from the appointment booking outcome.

## 3. Implementation and safeguards

### Patient validation
- Appointment Service checks that the patient exists before booking.
- An unknown patient is rejected with HTTP 404.
- Failed patient validation does not reserve the requested slot.

### Appointment booking
- Appointment Service reserves slots transactionally.
- An already-booked slot is rejected with HTTP 409.
- The appointment is committed before notification delivery is attempted.
- A notification failure does not silently cancel a confirmed appointment.

### Notification handling
- Notification Service stores notification outcomes.
- Failed notifications can be explicitly retried.
- A previously published notification is not published again on a repeated request.
- A failed notification is retried using its existing record, avoiding creation of a duplicate notification record.
- Appointment Service checks the notification response body before reporting the notification status as published.

## 4. Automated unit test results

The three service test suites were executed locally.

| Service | Tests passed |
|---|---:|
| Patient Service | 12 |
| Appointment Service | 18 |
| Notification Service | 14 |
| **Total** | **44** |

All 44 tests passed.

## 5. Docker Compose integration verification

The services were rebuilt and started using:

    docker compose up -d --build appointment-service notification-service

The three containers reported Up (healthy).

| Service | Local port | Health endpoint |
|---|---:|---|
| Patient Service | 5001 | GET /health |
| Appointment Service | 5002 | GET /health |
| Notification Service | 5003 | GET /health |

All three health endpoints returned HTTP 200 with a healthy status.

### 5.1 Successful appointment creation

A synthetic patient was registered:

- Patient ID: 2
- Name: Issue 12 Integration Test
- Email: issue12.integration.test@example.com

A booking was submitted for slot 101.

Observed response: HTTP 201 Created.

    {
      "appointment_id": 1,
      "doctor_id": 10,
      "notification_status": "failed",
      "patient_id": 2,
      "slot_id": 101,
      "status": "confirmed"
    }

The appointment was successfully committed and remained confirmed.

### 5.2 Double-booking protection

A second booking attempt was submitted for the already-booked slot 101.

Observed result: HTTP 409 Conflict.

    {
      "error": "Appointment slot is already booked"
    }

The existing appointment remained unchanged.

### 5.3 Unknown patient validation

A booking was attempted using nonexistent patient ID 999 and available slot 102.

Observed result: HTTP 404 Not Found.

    {
      "error": "Patient not found"
    }

Slot 102 remained available, and no additional appointment was created.

### 5.4 Notification failure and appointment consistency

The Notification Service attempted to publish the confirmation through SNS.

The request returned HTTP 503 Service Unavailable because valid AWS SNS publishing configuration and credentials were not available in the test environment.

The appointment remained confirmed. The notification record showed:

- Notification ID: 1
- Appointment ID: 1
- Status: failed
- SNS message ID: null

This confirms that notification failure did not corrupt or undo the committed appointment.

### 5.5 Failed notification retry

An explicit retry was submitted for notification ID 1.

Observed result: HTTP 503 Service Unavailable, because SNS remained unavailable.

The notification retained the same ID and remained in failed status. No duplicate notification record was created.

## 6. AWS SNS configuration and outstanding verification

The Docker Compose services can start and pass health checks without AWS SNS configuration.

Actual SNS publishing requires:

- AWS_REGION
- SNS_TOPIC_ARN
- Valid AWS credentials or an appropriate IAM role
- Permission to publish to the configured SNS topic
- A confirmed email subscription to the SNS topic

The following acceptance checks remain outstanding:

1. Configure and verify AWS credentials and the SNS topic.
2. Confirm that Notification Service can successfully publish to SNS.
3. Verify that the confirmed test email subscriber receives the message.
4. Verify the successful notification response and stored SNS message ID.

SNS publishing acceptance and actual email delivery must be verified separately.

AWS credentials, access keys, and secrets must never be committed to Git.

## 7. Reproduction and verification commands

Start or rebuild the services:

    docker compose up -d --build

Check container health:

    docker compose ps

Check service health:

    curl -i http://localhost:5001/health
    curl -i http://localhost:5002/health
    curl -i http://localhost:5003/health

Inspect integration data:

    curl -s http://localhost:5001/patients
    curl -s http://localhost:5002/slots
    curl -s http://localhost:5002/appointments
    curl -s http://localhost:5003/notifications

Inspect service logs:

    docker compose logs --tail=50 patient-service
    docker compose logs --tail=50 appointment-service
    docker compose logs --tail=50 notification-service

Run the unit test suites:

    cd patient-service && python -m pytest -v
    cd ../appointment-service && python -m pytest -v
    cd ../notification-service && python -m pytest -v

## 8. Current verification status

| Area | Status |
|---|---|
| Patient validation integration | Verified |
| Appointment creation | Verified |
| Double-booking protection | Verified |
| Appointment consistency after notification failure | Verified |
| Failed notification retry without duplicate record | Verified |
| Docker Compose service startup and health checks | Verified |
| Automated unit tests (44) | Passed |
| Successful AWS SNS publishing | Pending AWS configuration |
| Confirmed subscriber email delivery | Pending verification |

## 9. Conclusion

The local three-service booking workflow has been implemented and tested through Docker Compose. The automated unit tests and the documented integration checks passed.

The AWS SNS publishing and email-delivery acceptance checks remain outstanding and must be completed before Issue #12 can be declared fully complete.

## 10. Additional integration verification - 22 November 2026

**Branch:** review/issue-12-combined
**Environment:** Windows, PowerShell, Docker Desktop, Docker Compose

### 10.1 Automated test results

All three microservice test suites passed:

| Service | Passed |
|---|---:|
| Patient Service | 12 |
| Appointment Service | 18 |
| Notification Service | 18 |
| **Total** | **48** |

The earlier 44-test result in Section 4 represents the original
19 November verification. The updated total is 48 passing tests.

### 10.2 Docker Compose verification

All three services were running and healthy:

- Patient Service: port 5001
- Appointment Service: port 5002
- Notification Service: port 5003

### 10.3 Appointment booking verification

A synthetic patient was registered successfully:

- Patient ID: 1
- Name: Integration Test Patient
- Email: integration.test@example.com

An appointment was booked successfully:

- Appointment ID: 1
- Patient ID: 1
- Doctor ID: 10
- Slot ID: 101
- Appointment status: confirmed
- Notification status: failed

The booking remained confirmed despite notification failure.

### 10.4 Duplicate-booking verification

After booking Slot 101, the available-slot count decreased
from five to four.

A second booking attempt for Slot 101 returned HTTP 409:

    {"error":"Appointment slot is already booked"}

The duplicate booking was rejected.

### 10.5 Notification failure and retry verification

The Notification Service received the booking notification,
but returned HTTP 503 because SNS publishing was unavailable.

The stored notification contained:

- Notification ID: 1
- Appointment ID: 1
- Status: failed
- SNS Message ID: null

An explicit retry returned HTTP 503 and reused Notification ID 1.

A subsequent GET /notifications confirmed that only one
notification record existed. No duplicate record was created.

### 10.6 AWS SNS configuration and outstanding work

The local Docker environment did not have AWS_REGION,
SNS_TOPIC_ARN, or AWS credentials configured.

AWS SNS publishing and actual email delivery could not be
verified in this environment.

Alahi has access to the AWS environment used for SNS testing.
The remaining acceptance checks require coordinated testing
using appropriately authorized AWS access:

1. Configure the Notification Service for the existing SNS topic.
2. Successfully publish an appointment confirmation.
3. Verify that a confirmed subscriber receives the email.
4. Record the successful SNS Message ID and test evidence.

Credentials and secrets must not be committed to Git.

### 10.7 Verification conclusion

The local appointment booking workflow, patient validation,
duplicate-booking prevention, notification failure handling,
and notification retry behaviour were verified successfully.

All 48 automated tests passed.

Issue #12 remains pending successful SNS publishing, email
delivery verification, and final pull request review.

## 11. Successful AWS SNS end-to-end verification - 22 November 2026

**Environment:** AWS EC2, Docker Compose, AWS Academy LabRole
**Tester:** Alahi
**Branch under review:** feature/issue-12-final-integration

### 11.1 Environment and service verification

All three microservices were deployed using Docker Compose on AWS EC2:

- Patient Service
- Appointment Service
- Notification Service

All three containers were reported healthy.

### 11.2 Successful appointment booking

A synthetic patient was registered successfully.

A booking was submitted through Appointment Service using
patient ID 1 and slot ID 102.

Observed appointment response:

    {
      "appointment_id": 2,
      "doctor_id": 10,
      "notification_status": "published",
      "patient_id": 1,
      "slot_id": 102,
      "status": "confirmed"
    }

This confirms successful appointment creation and a published
notification status reported by Appointment Service.

### 11.3 AWS SNS publishing and email delivery

Notification Service successfully published a test message
to Amazon SNS.

Observed SNS Message ID from the direct publish test:

    4f777fbf-69c3-5c29-a956-1cc225afc2b3

The confirmed Gmail subscriber also received an appointment
confirmation email for Appointment ID 2.

The email confirmed the appointment scheduled for
2026-12-01T15:00:00Z.

The SNS Message ID associated specifically with Appointment ID 2
has not yet been captured in the provided evidence.

### 11.4 AWS permissions resolution

Earlier local integration testing could not publish to SNS.

An AWS Academy environment also reported explicit IAM
permission denials for SNS operations.

The successful verification was performed on AWS EC2 using
Docker Compose and an authorized LabRole.

No AWS credentials or secrets are included in this document.

### 11.5 Final verification status

| Acceptance check | Result |
|---|---|
| Patient registration | Passed |
| Appointment creation | Passed |
| Docker Compose deployment | Passed |
| Appointment-to-Notification integration | Passed |
| Successful SNS publishing | Passed |
| Actual confirmation email delivery | Passed |
| Automated service tests (48) | Passed |
| Final pull request review | Pending |

### 11.6 Conclusion

The complete appointment booking workflow was successfully
verified using AWS EC2, Docker Compose and Amazon SNS.

The earlier SNS configuration limitation has been resolved
for the tested EC2 environment.

Issue #12 technical integration acceptance checks are
satisfied based on the available test evidence.

Final pull request review and approval remain outstanding.
