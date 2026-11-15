# Hospital Appointment Booking System — Shared API Contract

**Version:** 1.1 — Patient Service implementation alignment (14 November 2026)  
**Prepared by:** Seyi — Technical Lead / Patient Service Owner  
**Implementers:** Justin (Appointment Service), Alahi (Notification Service / Amazon SNS)  
**Status:** I have established this API contract as the implementation baseline for our team. It documents agreed design targets, not a claim that all endpoints are implemented. Justin and Alahi should flag any blockers or proposed interface changes to me before implementation.

## 1. Purpose and scope

I have documented how the Patient, Appointment, and Notification REST microservices will exchange information in our four-week Hospital Appointment Booking System project. Each service has its **own database**. Services communicate over HTTP using JSON; no service directly reads or writes another service's database. Only the Notification Service publishes to Amazon SNS, which sends emails to **confirmed test subscribers**.

The application uses fictional patient data and predefined appointment slots. No real medical records, patient information, credentials, or secrets should be committed to GitHub.

### Service responsibilities

| Service | Lead | Primary responsibilities |
|---|---|---|
| Patient | Seyi | Register, list, retrieve, update patients; validate patient existence |
| Appointment | Justin | List slots, book/list/cancel appointments; reject double bookings; coordinate service calls |
| Notification | Alahi | Record/retrieve notifications; publish confirmation via SNS; report publishing outcome |

## 2. System flow

1. Client registers a fictional patient using `POST /patients`.
2. Client lists predefined slots using `GET /slots`.
3. Client submits `POST /appointments` with a patient and slot identifier.
4. Appointment Service calls Patient Service `GET /patients/{id}` to validate the patient.
5. Appointment Service checks and atomically reserves the available slot in **its own** database.
6. Appointment Service calls Notification Service `POST /notifications` with the confirmed booking summary.
7. Notification Service records the notification and attempts SNS publication; it records the publication outcome.
8. Amazon SNS sends to confirmed email subscribers; acceptance by SNS is not proof of delivery.

**Failure principle:** A failure to publish a notification must not silently undo an already committed appointment. The booking response must clearly indicate its outcome and notification status; failed notifications must be recorded for investigation or retry.

## 3. Common API conventions

| Topic | Required convention | Notes |
|---|---|---|
| Transport | HTTP REST; JSON request and response bodies | Required |
| JSON header | `Content-Type: application/json` for JSON requests | Required |
| Identifiers | Integer IDs. Patient API uses `id`; cross-service booking requests use `patient_id`. | Required; no silent renaming |
| Timestamps | ISO 8601 UTC, e.g. `2026-12-01T14:00:00Z` | Required |
| Successful creation | HTTP `201 Created` | Required |
| Successful retrieval/update | HTTP `200 OK` | Required |
| Bad input | HTTP `400 Bad Request` with `error` message | Required |
| Missing record | HTTP `404 Not Found` | Required |
| Conflict | HTTP `409 Conflict` for duplicate email/occupied slot | Required |
| Downstream unavailable | HTTP `503 Service Unavailable` with `error` | Required for pre-booking patient-validation failure |
| Health checks | `GET /health` for each service | Required |
| Timeouts | 5-second timeout for outbound HTTP calls | Required initial default |
| Retries | No automatic retries for booking or notification creation; log failures for explicit recovery | Initial safe baseline |
| Secrets | Environment variables / local secrets / Kubernetes Secrets; never in Git | Required |

**Implementation note:** I have set these interface standards for our project. They do not imply that unbuilt endpoints already conform. Each service owner must implement and test against this baseline.

## 4. Patient Service — Seyi

**Existing development port:** `5001`. Docker Compose internal port target: `5001`.  
**Data fields:** `id`, `name`, `email`, `phone` in the tested patient response.  
**Current evidence:** Local terminal/browser screenshots demonstrate successful registration, patient retrieval, patient listing, patient update, and health check, as well as `400` validation, `404` unknown patient, and `409` duplicate-email responses. These are manual checks; automated test coverage is not established by the screenshots.

### 4.1 `POST /patients` — register patient (implemented/tested locally)

Request example:

```http
POST /patients
Content-Type: application/json
```

```json
{
  "name": "Sarah Johnson",
  "email": "sarah@example.com",
  "phone": "1234567890"
}
```

**Observed response structure:** The successful local registration returned `message` and `patient` fields (as shown in the terminal). The precise message string and full nested object should be copied from the latest application response when documenting an exact fixture. The following is an **illustrative shape**, not a verbatim test capture:

```json
{
  "message": "Patient registered successfully",
  "patient": {
    "id": 2,
    "name": "Test Patient",
    "email": "second.patient@example.com",
    "phone": "555-0199"
  }
}
```

The patient ID and example values vary with database contents.

- Success: `201 Created` (observed in local test).
- Duplicate email: `409 Conflict` (implemented).
- Missing/blank required fields: `400 Bad Request` with `{"error": "Name, email and phone are required"}` (observed).
- Duplicate email response: `{"error": "A patient with this email already exists"}` (observed).

### 4.2 `GET /patients/{id}` — retrieve patient (implemented/tested locally)

```http
GET /patients/1
```

Example success response (**includes the implemented `patient` wrapper**):

```json
{
  "patient": {
    "id": 1,
    "name": "Sarah Johnson",
    "email": "sarah@example.com",
    "phone": "555-0101"
  }
}
```

- Success: `200 OK`.
- Unknown ID: `404 Not Found`:

```json
{"error": "Patient not found"}
```

**Integration dependency:** Justin's Appointment Service should use this endpoint to validate patient existence. It must not query the Patient database directly.

### 4.3 `GET /patients` — list patients (implemented/tested locally)

Required response shape:

```json
[
  {
    "id": 1,
    "name": "Sarah Johnson",
    "email": "sarah@example.com",
    "phone": "1234567890"
  }
]
```

- Required success: `200 OK`, empty list `[]` if none.

### 4.4 `PUT /patients/{id}` — update contact details (implemented/tested locally)

Required full replacement request:

```json
{
  "name": "Sarah Johnson",
  "email": "sarah.new@example.com",
  "phone": "1234567890"
}
```

- Observed success: `200 OK` with a `message` and a nested `patient` object. Example response shape:

```json
{
  "message": "Patient updated successfully",
  "patient": {
    "id": 1,
    "name": "Sarah Johnson",
    "email": "sarah.new@example.com",
    "phone": "555-0199"
  }
}
```

  The example values are illustrative; local tests showed an updated email and subsequent successful retrieval.
- Observed errors: `400` missing required field (`"Name, email and phone are required"`); `404` unknown patient (`"Patient not found"`); `409` duplicate email (`"A patient with this email already exists"`).
- **Decision:** `PUT` requires all three fields (`name`, `email`, `phone`); partial updates are not supported by this endpoint.

### 4.5 `GET /health` — health check (implemented/tested locally)

- Success: `200 OK` with a service-health response. Confirm exact JSON format from implementation.

## 5. Appointment Service — Justin (required contract)

**Status:** Contract specified; implementation and test evidence not yet provided.  
**Database ownership:** Appointment Service owns slots and appointments.  
**Assigned port:** `5002` for local development and Docker internal networking.

### 5.1 `GET /slots` — list predefined available slots

Required success response:

```json
[
  {
    "slot_id": 101,
    "doctor_id": 10,
    "starts_at": "2026-12-01T14:00:00Z",
    "status": "available"
  }
]
```

- Required success: `200 OK`.
- **Decision:** Return only available slots; each slot includes `slot_id`, `doctor_id`, `starts_at` (UTC), and `status`.

### 5.2 `POST /appointments` — book slot

Required request:

```json
{
  "patient_id": 1,
  "slot_id": 101
}
```

Required success response:

```json
{
  "appointment_id": 501,
  "patient_id": 1,
  "slot_id": 101,
  "doctor_id": 10,
  "status": "confirmed",
  "notification_status": "published"
}
```

- Required success: `201 Created`.
- Unknown patient: reject booking; proposed `404 Not Found` with a clear error.
- Occupied slot: `409 Conflict`; prevent double booking **atomically** in Appointment database.
- Invalid payload: `400`; unknown slot: `404`.
- Patient Service unavailable: no booking should be committed without successful validation; return clear failure.
- **Decision:** Save booking first, then synchronously request a notification with a 5-second timeout. Return `notification_status` as `published` or `failed`; `pending` is reserved for future asynchronous processing. A notification failure does not cancel a confirmed booking.

### 5.3 `GET /appointments` — list bookings

Required success response:

```json
[
  {
    "appointment_id": 501,
    "patient_id": 1,
    "slot_id": 101,
    "doctor_id": 10,
    "status": "confirmed",
    "created_at": "2026-12-01T12:00:00Z"
  }
]
```

- Required success: `200 OK`.
- **Decision:** Include both confirmed and cancelled appointments in the list; no filtering required for the initial release.

### 5.4 `PATCH /appointments/{id}/cancel` — cancel booking

```http
PATCH /appointments/501/cancel
```

Required success response:

```json
{
  "appointment_id": 501,
  "status": "cancelled",
  "slot_id": 101
}
```

- Required success: `200 OK`; slot becomes available again.
- Required errors: `404` unknown appointment; `409` already cancelled.

### 5.5 `GET /health`

- Proposed success: `200 OK`; exact JSON format to confirm.

## 6. Notification Service — Alahi (required contract)

**Status:** Contract specified; implementation and test evidence not yet provided.  
**Database ownership:** Notification Service owns notification records and SNS publishing results.  
**Assigned port:** `5003` for local development and Docker internal networking.

### 6.1 `POST /notifications` — record confirmation and attempt SNS publish

Proposed request (synthetic data only):

```json
{
  "appointment_id": 501,
  "patient_id": 1,
  "message": "Your appointment has been confirmed for 2026-12-01 at 14:00 UTC."
}
```

Required success response:

```json
{
  "notification_id": 9001,
  "appointment_id": 501,
  "status": "published",
  "sns_message_id": "example-message-id"
}
```

- Required creation success: `201 Created` after recording the notification and receiving an SNS publish response.
- If SNS publish fails: store a record with `status: "failed"` and a safe error description; report failure to Appointment Service.
- If request is duplicated: use `appointment_id` as the unique confirmation key. Return the existing record without republishing the same confirmation.
- **Decision:** Required fields are `appointment_id`, `patient_id`, and `message`. Do not require patient email; SNS delivers to preconfirmed topic subscribers. Status values are `published` or `failed`. On SNS failure, persist `failed` and return `503` with a safe error and the notification ID. Recovery is explicit/manual for this prototype.

**SNS constraint:** A successful `Publish` response means SNS accepted the message, not that an email was delivered. The final demo must verify delivery to a **confirmed test subscriber**. Do not promise arbitrary per-patient email delivery via a basic SNS topic.

### 6.2 `GET /notifications` — list records

Proposed response:

```json
[
  {
    "notification_id": 9001,
    "appointment_id": 501,
    "status": "published",
    "sns_message_id": "example-message-id"
  }
]
```

- Required success: `200 OK`.

### 6.3 `GET /notifications/{id}` — retrieve record

- Proposed success: `200 OK` with one notification record.
- Proposed unknown ID: `404 Not Found`.

### 6.4 `GET /health`

- Proposed success: `200 OK`; exact JSON format to confirm.

## 7. Service discovery and configuration

| Service | Local development address | Docker Compose internal URL | Kubernetes internal URL |
|---|---|---|---|
| Patient | `http://localhost:5001` (tested locally) | `http://patient-service:5001` | `http://patient-service:5001` (same namespace) |
| Appointment | `http://localhost:5002` (assigned) | `http://appointment-service:5002` | `http://appointment-service:5002` (same namespace) |
| Notification | `http://localhost:5003` (assigned) | `http://notification-service:5003` | `http://notification-service:5003` (same namespace) |

Suggested environment variable names:

```dotenv
PATIENT_SERVICE_URL=http://patient-service:5001
NOTIFICATION_SERVICE_URL=http://notification-service:5003
AWS_REGION=ca-central-1
SNS_TOPIC_ARN=arn:aws:sns:REGION:ACCOUNT_ID:TOPIC_NAME
```

I have assigned these service URLs as our targets for Docker Compose and Kubernetes. The AWS Region and SNS topic ARN remain environment-specific examples, not working credentials. Do not commit actual AWS credentials or secrets. Notification Service should have only the necessary `sns:Publish` permission.

## 8. Integration acceptance tests

| ID | Scenario | Expected result | Lead(s) |
|---|---|---|---|
| INT-01 | Register and retrieve a patient | Patient saved and returned | Seyi |
| INT-02 | Retrieve nonexistent patient | Patient API returns `404` | Seyi |
| INT-03 | List available slots | Appointment API returns slot data | Justin |
| INT-04 | Book for valid patient + available slot | Booking confirmed and slot reserved | Justin + Seyi |
| INT-05 | Book for nonexistent patient | Booking rejected; no slot reserved | Justin + Seyi |
| INT-06 | Book same slot twice | Second request rejected; no duplicate booking | Justin |
| INT-07 | Cancel appointment | Status canceled and slot released | Justin |
| INT-08 | Successful booking triggers notification | Notification record created | Justin + Alahi |
| INT-09 | SNS publish to confirmed test subscriber | SNS message accepted; test inbox receives email | Alahi |
| INT-10 | SNS publish fails | Booking outcome remains clear; failed notification recorded | Justin + Alahi |
| INT-11 | Service unavailable / timeout | Clear error and no silent data corruption | All |
| INT-12 | Services run in Docker Compose and Kubernetes | HTTP calls work via internal service names | All |

## 9. Implementation directives and responsibility

**My responsibilities — technical lead and Patient Service owner**
- I own the interface specification and will approve changes affecting endpoints, JSON fields, status codes, ports, or inter-service flow.
- I will complete the Patient Service listing and update endpoints and verify existing response bodies against this contract.
- I will coordinate integration testing and update this document as implementation evidence becomes available.

**Justin — Appointment Service implementer**
- Implements the Appointment endpoints, assigned port `5002`, patient validation through `GET /patients/{id}`, atomic slot reservation, cancellation, and notification request handling exactly as specified.
- Raises technical blockers with me before modifying the agreed interface.

**Alahi — Notification Service implementer**
- Implements the Notification endpoints, assigned port `5003`, record persistence, SNS publishing, duplicate protection and failure reporting exactly as specified.
- Uses only confirmed SNS test subscribers and secure AWS configuration; flags blockers before changing the contract.

**Team delivery rule:** I have established this **v1.0 baseline** so we can implement consistent interfaces. Justin and Alahi should acknowledge receipt, implement their assigned portions, and bring any infeasible requirement or incompatibility to me. I will update the contract when we agree on a change. This does not override course instructions or repository permissions.

### Remaining verification items (not design approvals)
- [ ] Capture exact current `POST /patients` and `GET /health` JSON responses as reproducible test fixtures (the success shapes are documented; full outputs not independently transcribed).
- [x] Implement and manually test `GET /patients` and `PUT /patients/{id}`; confirm `200`, `400`, `404`, and `409` behaviours from local screenshots.
- [ ] Justin and Alahi review and acknowledge this contract before Issue #3 is closed.
- [ ] Justin implements and tests the Appointment Service against the defined request/response shapes.
- [ ] Alahi implements and tests the Notification Service and confirms SNS test-email delivery.
- [ ] Team executes the integration scenarios in Section 8 and records evidence.

## 10. Change control

**Version 1.1 updates the Patient Service documentation to match the observed local implementation.** Please do not independently change endpoint paths, required fields, response schemas, status codes, service ports, or failure policies. Raise any necessary change with its impact on other services; I will review it with the affected team members and update `docs/api-contracts.md` before implementation. This contract documents **design decisions**, not completed functionality or passing integration tests.
