# Hospital Appointment Booking System — Architecture Documentation

## 1. Architecture overview

The Hospital Appointment Booking System uses three independently managed Python Flask microservices: **Patient**, **Appointment**, and **Notification**. Seyi defined the service boundaries and shared API contract to guide implementation and integration. Each service owns a SQLite database and communicates with the other services through HTTP REST APIs using JSON. Each service accesses only its own database.

The Appointment Service serves the booking page. The browser can register a synthetic patient, verify a returning patient, list available slots, and submit a booking. The system uses fictional patient data and predefined appointment slots for development and demonstration.

## 2. Architecture diagrams

**[View the microservices architecture diagram](hospital_appointment_final_component.svg)**

![Microservices architecture](hospital_appointment_final_component.svg)

**[View the appointment booking sequence diagram](hospital_appointment_final_sequence.svg)**

![Appointment booking sequence](hospital_appointment_final_sequence.svg)

The component diagram illustrates the three services, their private databases, REST communication, Amazon SNS integration, and Docker and Kubernetes deployment. The sequence diagram illustrates patient validation, slot reservation, appointment confirmation, and notification publishing. Section 4 documents the browser routes and the current booking response.

## 3. Service responsibilities

| Service | Owner | Responsibilities | Assigned port |
|---|---|---|---|
| Patient Service | Seyi | Register, retrieve, list, and update patients; provide patient validation to Appointment Service | `5001` |
| Appointment Service | Justin | Serve the booking page, list available slots, create/list/cancel appointments, prevent double booking, and coordinate service calls | `5002` |
| Notification Service | Alahi | Record notifications, publish booking confirmations through Amazon SNS, and track publishing outcomes | `5003` |

## 4. Appointment booking flow

1. The browser opens `GET /booking`. A new patient submits `POST /booking/patients`, which forwards the request to `POST /patients`. A returning patient submits `POST /booking/returning-patient`, which forwards the request to `POST /patients/verify-details`.
2. The browser uses `GET /slots` to list available future slots and submits the selected `patient_id` and `slot_id` to `POST /booking/appointments`. API clients can use `POST /appointments` for the full booking response.
3. The Appointment Service validates the patient through `GET /patients/{patient_id}`. It atomically reserves the slot and commits the confirmed booking in its own database.
4. The Appointment Service calls `POST /notifications`. The Notification Service stores a notification record, attempts SNS publication, and records the outcome.
5. The browser booking endpoint returns the appointment confirmation. The full booking API also reports the notification status. Verify email delivery in the confirmed test subscriber's inbox.

Failed patient validation or an unavailable Patient Service prevents the booking from being committed. If the booking has already been committed and SNS publication fails, the appointment remains confirmed and the notification failure is recorded. See the [shared API contract](api-contracts.md) for status codes, response examples, and retry behavior.

## 5. Service communication and data ownership

- Interservice calls use HTTP REST and JSON. The Appointment Service uses a five-second timeout for outbound calls to Patient and Notification.
- The Patient Service owns patient records. The Appointment Service owns slots and bookings. The Notification Service owns notification records and SNS publishing results.
- Identifiers are integers. Slot start times are stored in UTC. The browser booking page displays Eastern time.
- The Appointment Service commits the booking before requesting a notification. An explicit retry of a failed notification updates the existing record for that appointment.

**[Read the shared API contract](api-contracts.md)**

## 6. Deployment and infrastructure design

| Area | Implementation |
| --- | --- |
| Docker Compose | Each service runs in its own container, uses service-name DNS, and stores SQLite data in a separate named volume. [Compose setup](../DOCKER_SETUP.md) |
| Minikube | The `hospital-app` namespace contains application Deployments and ClusterIP Services. Service names provide internal DNS. A ConfigMap supplies the application settings, a Secret supplies AWS credentials, and a separate PVC stores each SQLite database. [Kubernetes deployment guide](../k8s/README.md) |
| Scaling and rollout | Each SQLite-backed application service defaults to one replica. The HPA demonstration uses a separate stateless workload. [Patient Service rolling update and rollback evidence](../evidence/issue-20/README.md) |
| CI | GitHub Actions runs service unit tests, cross-service integration tests, and container image builds on pull requests and pushes to `main`. Minikube deployment is manual. [CI workflow](../.github/workflows/ci.yml) |
| Observability | Prometheus scrapes application metrics. Alloy ships application logs to Loki, and Grafana displays metrics and queries those logs. [Monitoring setup](../monitoring/README.md) |

## 7. Security and notification design

Use synthetic patient records and a team-controlled SNS test inbox. Supply AWS credentials through the deployment environment and keep credentials and patient data out of the repository and screenshots. The Notification Service requires `sns:ListSubscriptionsByTopic` and `sns:Publish` permissions on its configured topic and checks for a confirmed email subscription before publishing. Verify both SNS publication and delivery to the inbox.

Kubernetes uses dedicated service accounts, RBAC, and ingress NetworkPolicies. The network plugin must support policy enforcement. See the [Kubernetes security guide](../k8s/security/README.md) and [Notification Service guide](../notification-service/README.md).

## 8. Implementation and verification status

The Patient, Appointment, and Notification APIs and the browser booking flow are implemented. The [cross-service integration results](issue-12-integration-tests.md) cover patient validation, booking, and notification behavior. The [acceptance evidence](../evidence/issue-21/README.md) records the browser booking workflow and SNS email delivery in Docker Compose and Minikube, alongside the documented negative scenarios.

The [Kubernetes guide](../k8s/README.md) documents rollout, storage, and autoscaling verification steps. The [monitoring guide](../monitoring/README.md) contains the monitoring and log-verification procedure for the target demo cluster.

## 9. Documentation and change control

Seyi maintains the architecture and API contract as the shared integration baseline. Justin owns the Appointment interfaces. Alahi owns the Notification interfaces and SNS configuration. Review changes to endpoints, payloads, ports, or failure behavior with the affected service owners. Record changes in the repository and update the integration tests where applicable.
