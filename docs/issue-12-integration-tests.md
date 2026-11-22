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
