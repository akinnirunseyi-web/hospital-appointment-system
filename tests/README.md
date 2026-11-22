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
