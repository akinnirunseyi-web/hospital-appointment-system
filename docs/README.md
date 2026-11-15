# Hospital Appointment Booking System — Architecture Documentation

## 1. Architecture overview

The team is developing a Hospital Appointment Booking System using three independently managed Python Flask microservices: **Patient**, **Appointment**, and **Notification**. Seyi has defined the service boundaries and shared API contract so that we can implement and integrate our services consistently. Each service owns its own SQLite database and communicates with other services through HTTP REST APIs using JSON. No service accesses another service's database directly.

The system uses fictional patient data and predefined appointment slots for development and demonstration.

## 2. Architecture diagrams

**[View the microservices architecture diagram](hospital_appointment_final_component.svg)**

![Microservices architecture](hospital_appointment_final_component.svg)

**[View the appointment booking sequence diagram](hospital_appointment_final_sequence.svg)**

![Appointment booking sequence](hospital_appointment_final_sequence.svg)

The component diagram illustrates the three services, their private databases, REST communication, Amazon SNS integration, and planned Docker/Kubernetes deployment. The sequence diagram illustrates patient validation, slot reservation, appointment confirmation, and notification publishing.

## 3. Service responsibilities

| Service | Owner | Responsibilities | Assigned port |
|---|---|---|---|
| Patient Service | Seyi | Register, retrieve, list, and update patients; provide patient validation to Appointment Service | `5001` |
| Appointment Service | Justin | List available slots, create/list/cancel appointments, prevent double booking, and coordinate service calls | `5002` |
| Notification Service | Alahi | Record notifications, publish booking confirmations through Amazon SNS, and track publishing outcomes | `5003` |

## 4. Appointment booking flow

1. The client registers a fictional patient through `POST /patients`.
2. The client retrieves available appointment slots through `GET /slots`.
3. The client requests a booking through `POST /appointments` using `patient_id` and `slot_id`.
4. Appointment Service validates the patient by calling Patient Service `GET /patients/{id}`.
5. Appointment Service atomically reserves the slot and saves the confirmed booking in its own database.
6. Appointment Service calls Notification Service `POST /notifications`.
7. Notification Service records the outcome of an Amazon SNS publish attempt. SNS sends messages to confirmed test subscribers; a successful SNS publish does not itself prove email delivery.

If patient validation fails or Patient Service is unavailable, no booking should be committed. If notification publishing fails after a booking has been committed, the booking remains confirmed and the failure is recorded for follow-up.

## 5. Service communication and data ownership

- All service-to-service calls use HTTP REST and JSON.
- Patient Service owns patient records; Appointment Service owns appointment slots and bookings; Notification Service owns notification records and SNS publishing results.
- Services use integer identifiers, and appointment timestamps follow ISO 8601 UTC.
- We have assigned a five-second timeout for outbound service calls and will avoid unsafe automatic retries of creation requests.
- Our shared API contract specifies request and response formats, HTTP status codes, errors, and integration expectations.

**[Read the shared API contract](api-contracts.md)**

## 6. Deployment and infrastructure design

We plan to use **Docker Compose** for integrated local development and **Kubernetes** for container orchestration and service discovery. Within Kubernetes, services communicate through internal ClusterIP service names. Our delivery architecture also includes GitHub Actions for automated checks and container image builds, with monitoring and logging components represented in the architecture diagram.

Each service will retain its own data store. Kubernetes deployment details, storage configuration, scaling behaviour, and monitoring will be validated during implementation; the diagram represents the target architecture rather than evidence that every component is deployed.

## 7. Security and notification design

We will use synthetic data only. AWS credentials, SNS topic identifiers containing sensitive account details, and other secrets must not be committed to the repository. Notification Service will use appropriately scoped AWS permissions to publish to an SNS topic with confirmed test subscribers. SNS publish acceptance and successful email delivery are separate checks.

## 8. Implementation and verification status

The Patient Service has been tested locally for patient creation (`POST /patients`), retrieval (`GET /patients/{id}`), health checking (`GET /health`), duplicate-email handling, and unknown-patient handling. Patient listing (`GET /patients`) and updating (`PUT /patients/{id}`) remain in the implementation plan until verified.

The Appointment and Notification API interfaces are defined in our shared contract; their implementation, SNS email delivery, end-to-end integration, and Kubernetes deployment require separate testing and evidence before we mark them complete.

## 9. Documentation and change control

I maintain the architecture and API contract as our shared integration baseline. Justin and Alahi will implement their respective services against these interfaces and raise proposed changes before altering endpoint paths, request fields, response structures, service ports, or failure behaviour. We will record approved changes in the repository and validate them through integration testing.

