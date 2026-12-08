# Hospital Appointment Booking System — Shared API Contract

**Version 2.0 — Final implementation reference**  
**Technical lead and Patient Service owner:** Seyi  
**Appointment Service:** Justin  
**Notification Service and Amazon SNS:** Alahi

## 1. Purpose and scope

This contract describes the implemented interfaces between the Patient, Appointment, and Notification Services. Each service owns its SQLite database and exchanges information over HTTP. Only the Notification Service publishes to Amazon SNS. All examples use synthetic data and a confirmed test subscription.

## 2. System flow

1. The browser opens `GET /booking`. It registers a new patient through `POST /booking/patients` or verifies a returning patient through `POST /booking/returning-patient`.
2. The Appointment Service forwards the request to the Patient Service and returns the patient ID and name to the browser.
3. The browser gets future available slots from `GET /slots` and submits a patient and slot ID to `POST /booking/appointments`. API clients may call `POST /appointments` for the full booking response.
4. The Appointment Service validates the patient through `GET /patients/{patient_id}`, reserves the slot, and commits the booking in its SQLite database.
5. The Appointment Service sends `POST /notifications`. The Notification Service stores the record, attempts SNS publication, and records the outcome.
6. The booking stays confirmed if notification delivery fails. Check the subscribed test inbox to verify email delivery.

## 3. Common API conventions

| Topic | Convention |
| --- | --- |
| JSON requests | Send `Content-Type: application/json` with JSON bodies |
| Identifiers | Use integer IDs. Patient records use `id`. Booking and notification requests use `patient_id`. |
| Time | Slot timestamps are UTC. The booking page displays Eastern time. The notification formatter uses Eastern time when Toronto timezone data is available and falls back to UTC otherwise. |
| Errors | API errors generally return a JSON object with an `error` field |
| Health and metrics | All three services expose `GET /health` and `GET /metrics` |
| Secrets | Supply AWS credentials through the deployment environment. Keep credentials and actual patient data out of Git. |

## 4. Patient Service — Seyi

Port `5001`. A full patient record contains `id`, `name`, `email`, and `phone`. Registration and update require all three writable fields as nonempty strings. The service normalizes email addresses to lowercase.

### 4.1 Register a patient — `POST /patients`

Request:

```json
{"name":"Test Patient","email":"patient@example.com","phone":"4165550101"}
```

Example `201 Created`:

```json
{
  "message": "Patient registered successfully",
  "patient": {"id": 1, "name": "Test Patient", "email": "patient@example.com", "phone": "4165550101"}
}
```

Missing or invalid fields return `400`. A duplicate email returns `409`.

### 4.2 Retrieve a patient — `GET /patients/{patient_id}`

Returns `200 OK` with the full record inside `patient`. The Appointment Service uses this endpoint to validate patient existence. An unknown ID returns `404`, for example:

```json
{"error":"Patient not found"}
```

### 4.3 List patients — `GET /patients`

Returns `200 OK` with an array of full records. An empty database returns `[]`.

### 4.4 Update a patient — `PUT /patients/{patient_id}`

Send a full replacement of the writable fields:

```json
{"name":"Test Patient","email":"patient.updated@example.com","phone":"4165550102"}
```

Returns `200 OK` with `message` and the updated `patient`. Invalid input returns `400`, an unknown patient returns `404`, and a duplicate email returns `409`.

### 4.5 Verify a returning patient — `POST /patients/verify-details`

Request:

```json
{"email":"patient.updated@example.com","phone":"4165550102"}
```

Example `200 OK`:

```json
{"patient":{"id":1,"name":"Test Patient"}}
```

Invalid input returns `400`. Details that do not match a patient return `404`.

## 5. Appointment Service — Justin

Port `5002`. Owns appointment slots and bookings.

### 5.1 List available slots — `GET /slots`

Returns `200 OK` with future available slots in start-time order.

```json
[
  {"slot_id":101,"doctor_id":10,"doctor_name":"Dr. Maya Chen","starts_at":"2027-01-29T14:00:00Z","status":"available"}
]
```

### 5.2 Book a slot — `POST /appointments`

Request:

```json
{"patient_id":1,"slot_id":101}
```

Example `201 Created`:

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

| Condition | Response |
| --- | --- |
| Invalid patient or slot ID | `400` |
| Patient or slot does not exist | `404` |
| Slot is already booked or has started | `409` |
| Patient Service unavailable during validation | `503` |
| Database failure | `500` |
| Booking committed and notification publication failed | `201` with `status: "confirmed"` and `notification_status: "failed"` |

The slot reservation and appointment insert are atomic. A partial unique index allows only one confirmed appointment per slot.

### 5.3 List bookings — `GET /appointments`

Returns `200 OK` with confirmed and cancelled appointments. Each record includes `appointment_id`, `patient_id`, `slot_id`, `doctor_id`, `status`, and `created_at`.

### 5.4 Cancel a booking — `PATCH /appointments/{appointment_id}/cancel`

Example `200 OK`:

```json
{"appointment_id":501,"status":"cancelled","slot_id":101}
```

Cancellation releases the slot. It appears in availability again if it still starts in the future. An unknown appointment returns `404`, an already cancelled appointment returns `409`, and a database failure returns `500`.

### 5.5 Browser booking routes

| Route | Request | Success | Errors |
| --- | --- | --- | --- |
| `GET /booking` | None | `200`, HTML booking page | |
| `POST /booking/patients` | `name`, `email`, `phone` | `201`, object with `patient.id` and `patient.name` | `400`, `409`, `502`, `503` |
| `POST /booking/returning-patient` | `email`, `phone` | `200`, object with `patient.id` and `patient.name` | `400`, `404`, `502`, `503` |
| `POST /booking/appointments` | `patient_id`, `slot_id` | `201` with `{"status":"confirmed"}` | Same booking errors as Section 5.2 |

For the registration and returning-patient routes, `502` indicates an invalid upstream response and `503` indicates the operation is unavailable.

## 6. Notification Service — Alahi

Port `5003`. Owns notification records and SNS publication results.

### 6.1 Record and publish a notification — `POST /notifications`

Send positive integers for `appointment_id` and `patient_id`, and a nonblank string for `message`.

Request:

```json
{"appointment_id":501,"patient_id":1,"message":"Your test appointment is confirmed."}
```

Example `201 Created`:

```json
{"notification_id":9001,"appointment_id":501,"status":"published","sns_message_id":"example-message-id"}
```

An existing published record returns `200` without republishing. An explicit retry of a failed record uses the stored message, updates the same record, and returns `200` if publication succeeds. Invalid input returns `400`. A publication failure is recorded as `failed` and returns `503`.

Example `503 Service Unavailable`:

```json
{
  "notification_id": 9001,
  "appointment_id": 501,
  "status": "failed",
  "error": "SNS publication failed"
}
```

### 6.2 List and retrieve notifications

- `GET /notifications` returns `200 OK` with an array of notification summary objects.
- `GET /notifications/{notification_id}` returns `200 OK` with one summary or `404` for an unknown record.

A summary has `notification_id`, `appointment_id`, `status`, and `sns_message_id`. The SNS message ID can be null. A non-null ID shows publication to SNS. The confirmed test inbox is the email delivery check.

## 7. Service discovery and configuration

| Service | Local Docker Compose | Internal Docker Compose and Kubernetes |
| --- | --- | --- |
| Patient | `http://localhost:5001` | `http://patient-service:5001` |
| Appointment | `http://localhost:5002` | `http://appointment-service:5002` |
| Notification | `http://localhost:5003` | `http://notification-service:5003` |

Kubernetes uses the `hospital-app` namespace. The Appointment Service connects through `PATIENT_SERVICE_URL` and `NOTIFICATION_SERVICE_URL`. The Notification Service loads `AWS_REGION`, `SNS_TOPIC_ARN`, and authorized AWS credentials. Its topic permissions include `sns:Publish` and `sns:ListSubscriptionsByTopic`. See the [Docker Compose guide](../DOCKER_SETUP.md), [Kubernetes guide](../k8s/README.md), and [Notification Service guide](../notification-service/README.md).

## 8. Integration acceptance tests

| Scenario | Expected result |
| --- | --- |
| Register, retrieve, and update a patient | Record persists and the API returns the expected patient fields |
| Book with an unknown patient or during a Patient Service outage | Request fails and creates no appointment |
| Book an available future slot | Booking is confirmed and the slot disappears from availability |
| Book the same slot twice | Second attempt returns `409` |
| Cancel a booking | Booking becomes cancelled and an eligible future slot returns to availability |
| Publish to SNS | Notification records publication and the confirmed inbox receives the matching email |
| SNS publication fails | Booking remains confirmed and the failed notification can be inspected and retried |
| Run in Docker Compose and Minikube | Services communicate using their internal names |

See [Issue #12 integration results](issue-12-integration-tests.md) and [Issue #21 acceptance evidence](../evidence/issue-21/README.md) for the recorded checks.

## 9. SQLite schemas

| Service and table | Columns | Constraints and defaults |
| --- | --- | --- |
| Patient · `patients` | `id INTEGER`, `name TEXT`, `email TEXT`, `phone TEXT` | `id` is an auto-increment primary key. Text fields are required. Email is unique. |
| Appointment · `slots` | `slot_id INTEGER`, `doctor_id INTEGER`, `starts_at TEXT`, `status TEXT` | `slot_id` is the primary key. Other fields are required. Status defaults to `available` and permits `available` or `booked`. |
| Appointment · `appointments` | `appointment_id INTEGER`, `patient_id INTEGER`, `slot_id INTEGER`, `doctor_id INTEGER`, `status TEXT`, `created_at TEXT` | `appointment_id` is an auto-increment primary key. Other fields are required. `slot_id` references `slots`. Status defaults to `confirmed` and permits `confirmed` or `cancelled`. A partial unique index restricts confirmed appointments to one per slot. |
| Notification · `notifications` | `notification_id INTEGER`, `appointment_id INTEGER`, `patient_id INTEGER`, `message TEXT`, `status TEXT`, `sns_message_id TEXT`, `error_description TEXT`, `created_at TEXT` | `notification_id` is an auto-increment primary key. `appointment_id` is unique. Message ID and error description are nullable. Status permits `published` or `failed`. Creation time defaults to `CURRENT_TIMESTAMP`. |

See the [Patient](../patient-service/database.py), [Appointment](../appointment-service/database.py), and [Notification](../notification-service/database.py) schema definitions. There are no cross-service database foreign keys.

## 10. Ownership and change control

Seyi maintains the shared contract and coordinates integration. Justin owns the Appointment interfaces. Alahi owns the Notification interfaces and SNS configuration. Review changes to routes, request or response fields, status codes, and service dependencies with the affected service owners. Update this contract and the relevant tests in the same pull request.
