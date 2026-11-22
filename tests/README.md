# Cross-Service Integration Tests - Issue #14

## Overview

This suite validates communication between Patient Service,
Appointment Service, and Notification Service.

## Prerequisites

- Docker Desktop
- Python
- pytest and requests

## Start the isolated Docker environment

Run from the repository root:

    docker compose -p hospital-integration-test -f docker-compose.yml -f docker-compose.test.yml up -d --build --wait

## Test environment

| Service | Port |
|---|---|
| Patient Service | 15001 |
| Appointment Service | 15002 |
| Notification Service | 15003 |

## Run integration tests

    python -m pytest tests/test_cross_service.py -v -s

## Test coverage

1. Patient registration and successful appointment booking.
2. Duplicate booking rejection (HTTP 409).
3. Nonexistent patient rejection (HTTP 404).
4. Appointment and notification record integration.
5. Patient Service outage and recovery (HTTP 503).
6. Notification Service outage and recovery (HTTP 201).

## Test data and cleanup

Booking tests cancel their appointments to release slots.
Patient records, cancelled appointments, and notification records
remain in the isolated test databases.

Do not run tests concurrently against the same test environment.

## Service failure recovery

Outage tests use try/finally to restart affected services.
Health endpoints are checked after restarting containers.

If a test is interrupted, verify all three containers are healthy.

## AWS SNS

Local tests validate notification records and failure handling.
Successful SNS email delivery is not required.

## Validation results

November 22, 2026:

6 tests passed in 39.25 seconds.


## Final Integration Test Execution Report

### Test Environment

- Test framework: pytest 9.2.0
- Python version: 3.14.5
- Platform: Windows
- Environment: Docker Compose
- Docker project: hospital-integration-test
- Services: Patient, Appointment and Notification

### Test Scenarios and Results

| Test Scenario | Result |
|---|---|
| Patient registration and appointment booking | PASSED |
| Duplicate appointment booking prevention | PASSED |
| Nonexistent patient booking rejection | PASSED |
| Appointment and Notification Service integration | PASSED |
| Patient Service outage and recovery | PASSED |
| Notification Service outage and data consistency | PASSED |

### Execution Results

First verification run:
- Tests executed: 6
- Passed: 6
- Failed: 0
- Duration: 40.73 seconds

Second verification run:
- Tests executed: 6
- Passed: 6
- Failed: 0
- Duration: 34.39 seconds

### Repeatability Verification

The integration test suite was executed twice consecutively
without resetting the Docker Compose environment.

All six tests passed in both executions.

The duplicate-booking test creates its own patient and appointment,
verifies that a second booking for the same slot is rejected,
and cancels the original appointment during cleanup.

### Defects and Observations

No test failures or confirmed application defects were identified
during the final verification runs.

The local Docker environment may report failed AWS SNS publication
because valid AWS credentials are not configured in that environment.
This is an environment limitation, not a confirmed application defect.

The notification failure scenarios verify that appointments remain
confirmed even when notification delivery is unsuccessful.

Outstanding confirmed defects: None identified during these test runs.

### Acceptance Criteria Verification

- Primary booking workflow: PASSED
- Positive and negative scenarios: PASSED
- Duplicate-booking prevention: PASSED
- Cross-service communication: PASSED
- Service outage and failure handling: PASSED
- Docker Compose test execution: PASSED
- Test results and defect documentation: COMPLETE
- Pull request review: PENDING
