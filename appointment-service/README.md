# Appointment Service

## Overview

The Appointment Service is an independent Flask-based microservice responsible for managing appointment availability, bookings, cancellations, and appointment records.

It uses its own SQLite database and communicates with the Patient Service and Notification Service through HTTP APIs.

**Service port:** `5002`

## Features

- Retrieve available appointment slots.
- Create appointments after validating patients through the Patient Service.
- Retrieve all appointments, including confirmed and cancelled records.
- Cancel appointments and release their associated slots.
- Prevent duplicate bookings using atomic database transactions and a unique database index.
- Send booking notifications through the Notification Service.
- Provide a health check endpoint.
- Validate incoming data and handle service and database errors.

## Project Structure

```text
appointment-service/
├── app.py
├── database.py
├── appointments.db
├── requirements.txt
├── README.md
└── tests/
    └── test_app.py
```

`appointments.db` is generated locally when the service initializes. It should not be committed to Git.

## Requirements

- Python 3.10 or later
- pip
- Git
- Patient Service running on port `5001` for real patient validation
- Notification Service running on port `5003` for real notification delivery

## Installation

From the `appointment-service` directory:

```bash
python -m venv venv
```

Activate the virtual environment.

**Windows Git Bash:**

```bash
source venv/Scripts/activate
```

**Linux/macOS:**

```bash
source venv/bin/activate
```

Install dependencies:

```bash
pip install -r requirements.txt
```

## Configuration

The service supports the following environment variables:

| Variable | Default value | Description |
|---|---|---|
| `PATIENT_SERVICE_URL` | `http://localhost:5001` | Patient Service base URL |
| `NOTIFICATION_SERVICE_URL` | `http://localhost:5003` | Notification Service base URL |

For local development, the default values can be used when the other services are running locally.

For containerized environments, configure the service URLs using the appropriate service hostnames:

```text
PATIENT_SERVICE_URL=http://patient-service:5001
NOTIFICATION_SERVICE_URL=http://notification-service:5003
```

These variables can be configured in the shell before starting the application.

## Running the Service

Start the application:

```bash
python app.py
```

The service will be available at:

```text
http://localhost:5002
```

The SQLite database is initialized automatically when the application starts.

## API Endpoints

### 1. Health Check

**GET `/health`**

Checks whether the Appointment Service is running.

Example:

```bash
curl http://localhost:5002/health
```

Successful response:

```json
{
  "status": "healthy"
}
```

HTTP status: `200 OK`

### 2. Get Available Slots

**GET `/slots`**

Returns all appointment slots currently available for booking.

Example:

```bash
curl http://localhost:5002/slots
```

Each slot contains:

- `slot_id`
- `doctor_id`
- `starts_at`
- `status`

Only slots with status `available` are returned.

HTTP status: `200 OK`

### 3. Create an Appointment

**POST `/appointments`**

Creates a new appointment after validating the patient through the Patient Service.

Example:

```bash
curl -X POST http://localhost:5002/appointments \
  -H "Content-Type: application/json" \
  -d '{"patient_id": 1, "slot_id": 101}'
```

Successful response:

```json
{
  "appointment_id": 1,
  "patient_id": 1,
  "slot_id": 101,
  "doctor_id": 10,
  "status": "confirmed",
  "notification_status": "published"
}
```

Possible HTTP responses:

| Status | Description |
|---|---|
| `201 Created` | Appointment successfully created |
| `400 Bad Request` | Invalid JSON or input data |
| `404 Not Found` | Patient or appointment slot does not exist |
| `409 Conflict` | Appointment slot is already booked |
| `503 Service Unavailable` | Patient Service unavailable or invalid response |
| `500 Internal Server Error` | Database error |

Notification delivery is attempted after the appointment is committed. A notification failure does not cancel the confirmed appointment. The response reports `notification_status` as `failed` in that case.

### 4. Get All Appointments

**GET `/appointments`**

Returns all appointment records, including confirmed and cancelled appointments.

Example:

```bash
curl http://localhost:5002/appointments
```

Each appointment contains:

- `appointment_id`
- `patient_id`
- `slot_id`
- `doctor_id`
- `status`
- `created_at`

HTTP status: `200 OK`

### 5. Cancel an Appointment

**PATCH `/appointments/{appointment_id}/cancel`**

Cancels an existing appointment and makes its associated slot available again.

Example:

```bash
curl -X PATCH http://localhost:5002/appointments/1/cancel
```

Successful response:

```json
{
  "appointment_id": 1,
  "status": "cancelled",
  "slot_id": 101
}
```

Possible HTTP responses:

| Status | Description |
|---|---|
| `200 OK` | Appointment successfully cancelled |
| `404 Not Found` | Appointment does not exist |
| `409 Conflict` | Appointment already cancelled |
| `500 Internal Server Error` | Database error |

## Database Design

The service uses a dedicated SQLite database named `appointments.db`.

### Slots table

Stores appointment availability information:

- `slot_id` — Primary key
- `doctor_id` — Doctor identifier
- `starts_at` — Appointment date and time in UTC
- `status` — `available` or `booked`

### Appointments table

Stores appointment records:

- `appointment_id` — Primary key
- `patient_id` — Patient identifier validated through the Patient Service
- `slot_id` — Associated slot
- `doctor_id` — Doctor identifier
- `status` — `confirmed` or `cancelled`
- `created_at` — Creation timestamp in UTC

A foreign key links appointments to slots. A partial unique index prevents multiple confirmed appointments from using the same slot.

Booking and cancellation operations use SQLite transactions to maintain data consistency.


## Running Automated Tests

The Appointment Service uses **pytest** and Flask's test client for automated testing. The test suite contains 17 tests covering appointment availability, booking, cancellation, patient validation, notification handling, and error scenarios.

### Test Setup

Tests are located in `tests/test_app.py`.

The testing framework uses:

- **pytest** for test execution and assertions.
- **Flask test client** to test API endpoints without starting a separate web server.
- **Temporary SQLite databases** to isolate test data and prevent changes to the development database.
- **Mocked HTTP requests** to simulate Patient Service and Notification Service responses without requiring those services to be running.
- **Synthetic test data** for all testing scenarios.

### Running the Tests

From the `appointment-service` directory, install dependencies if required:

```bash
pip install -r requirements.txt
```

Run the complete Appointment Service test suite:

```bash
python -m pytest tests/ -v
```

To execute an individual test:

```bash
python -m pytest tests/test_app.py::test_invalid_patient_service_response -v
```

### Test Coverage

The 17 automated tests cover:

**Service Health and Retrieval**
- Health check endpoint.
- Retrieval of available appointment slots.
- Retrieval of an empty appointment list.

**Appointment Booking**
- Successful appointment creation.
- Rejection of invalid appointment payloads.
- Rejection of nonexistent patients.
- Prevention of duplicate bookings.
- Rejection of nonexistent appointment slots.
- Prevention of different patients booking the same slot.
- Removal of booked slots from the available slots list.

**Appointment Cancellation**
- Successful cancellation and release of the booked slot.
- Rejection of repeated cancellation attempts.
- Rejection of cancellation requests for nonexistent appointments.

**Service Communication and Failure Handling**
- Rejection of bookings when Patient Service is unavailable.
- Rejection of invalid patient information returned by Patient Service.
- Preservation of confirmed bookings when Notification Service connection fails.
- Preservation of confirmed bookings when Notification Service returns HTTP 503.

### Test Execution Results

The complete Appointment Service test suite was executed locally on November 16, 2026.

| Metric | Result |
|---|---|
| Total tests | 17 |
| Passed | 17 |
| Failed | 0 |
| Execution time | 0.84 seconds |
| Testing framework | pytest |
| Test environment | Local, isolated SQLite database |
| External dependencies | Mocked |

**Result: All 17 automated tests passed successfully.**

These tests verify the Appointment Service independently. End-to-end integration testing with the actual Patient Service and Notification Service is outside the scope of this isolated test run.


## Dependencies

See `requirements.txt` for the Python dependencies:

- Flask
- Requests
- Pytest

## Integration

The Appointment Service communicates with:

- **Patient Service:** validates patient identifiers through `GET /patients/{patient_id}`.
- **Notification Service:** sends booking notifications through `POST /notifications`.

It does not access the Patient Service database directly.

## Development Notes

- The service runs on port `5002`.
- The database is initialized automatically.
- Patient validation takes place before booking.
- Appointment creation is atomic.
- Notification delivery happens after the database commit.
- Cancelled appointments remain stored for historical records.
- Local database files and Python cache files should not be committed to Git.
