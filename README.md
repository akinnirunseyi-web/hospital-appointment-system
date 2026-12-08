# Hospital Appointment Booking System

**Microservices Architecture Final Project**
**Team:** Seyi, Justin, and Alahi


## 1. Project overview

This project implements a small hospital appointment booking application using independent REST-based microservices. A patient can register, view available appointment slots, book or cancel an appointment, and receive an appointment confirmation through an Amazon SNS email subscription.

The goal is to demonstrate **microservice design, separate data ownership, Docker containerization, local Kubernetes orchestration, automated testing, CI/CD, monitoring, centralized logging, and deployment security**.

**Scope:** Synthetic patient records and predefined doctors/appointment slots only.

## 2. Architecture

```mermaid
flowchart TD
    Client[Booking page or API client] --> Appointment[Appointment Service]
    Appointment -->|Validate patient via REST| Patient
    Appointment -->|Request confirmation via REST| Notification[Notification Service]
    Patient --> PatientDB[(Patient DB)]
    Appointment --> AppointmentDB[(Appointment DB)]
    Notification --> NotificationDB[(Notification DB)]
    Notification -->|Publish with boto3| SNS[Amazon SNS Topic]
    SNS -->|Confirmed email subscription| Inbox[Test Email Inbox]
    subgraph Local Kubernetes / Docker Compose
      Patient
      Appointment
      Notification
      PatientDB
      AppointmentDB
      NotificationDB
    end
```

Each service owns its own database. Service-to-service communication uses HTTP REST APIs and, within Kubernetes, DNS-based service discovery. The application runs locally in Docker Compose or Minikube. Amazon SNS provides external email delivery. See the [component and booking sequence diagrams](docs/README.md).

> **SNS limitation:** Email endpoints must confirm their topic subscriptions. A basic SNS topic is suitable for demonstrating notifications to preapproved test addresses, not for automatically emailing arbitrary patient addresses. For a production-style direct-to-recipient solution, consider Amazon SES instead.

## 3. Services and APIs

### Patient Service — Seyi

| Method | Endpoint | Purpose |
|---|---|---|
| `POST` | `/patients` | Register a synthetic patient |
| `GET` | `/patients` | List patients |
| `GET` | `/patients/{id}` | Retrieve a patient |
| `PUT` | `/patients/{id}` | Update a patient |
| `POST` | `/patients/verify-details` | Verify a returning patient |
| `GET` | `/health` | Health check |

Patient data: `id`, `name`, `email`, `phone`.

### Appointment Service — Justin

| Method | Endpoint | Purpose |
|---|---|---|
| `GET` | `/booking` | Open the browser booking page |
| `GET` | `/slots` | List available future slots |
| `POST` | `/appointments` | Book an available slot |
| `GET` | `/appointments` | List appointments |
| `PATCH` | `/appointments/{id}/cancel` | Cancel a booking |
| `GET` | `/health` | Health check |

Appointment data: `appointment_id`, `patient_id`, `doctor_id`, `slot_id`, `status`, `created_at`. The Appointment Service validates the patient via the Patient Service and prevents double bookings.

### Notification Service — Alahi

| Method | Endpoint | Purpose |
|---|---|---|
| `POST` | `/notifications` | Record and publish a confirmation |
| `GET` | `/notifications` | List notification records |
| `GET` | `/notifications/{id}` | Retrieve a notification |
| `GET` | `/health` | Health check |

Notification data: `notification_id`, `appointment_id`, `message`, `status`, `created_at`. The service publishes messages to an SNS topic using `boto3` and records success/failure. SNS acceptance does not guarantee email delivery; confirm delivery in the subscribed test inbox during the demo.

### API integration contract

1. Client creates a patient via `POST /patients`.
2. Client retrieves slots via `GET /slots`.
3. Client requests a booking via `POST /appointments`.
4. Appointment Service calls `GET /patients/{id}` to validate the patient.
5. Appointment Service atomically reserves the slot and saves the booking.
6. Appointment Service calls `POST /notifications` with appointment details.
7. Notification Service saves a notification record and publishes to SNS.
8. SNS sends the message to **confirmed subscribers**.

**Failure policy:** A notification failure leaves the booking confirmed. The booking API reports the notification outcome separately, and failed publication records can be retried. See the [API contracts and database schemas](docs/api-contracts.md) for payloads, HTTP status codes, time zones, and retry behavior.

## 4. Technology stack

| Area | Implemented technology |
|---|---|
| Backend | Python 3 + Flask |
| Databases | SQLite for prototype, one isolated database per service |
| API validation | Postman / curl |
| Containerization | Docker + Docker Compose |
| Orchestration | Local Minikube Kubernetes |
| Cloud email integration | AWS SNS + boto3 |
| CI/CD | GitHub Actions for tests and image builds. Local deployment to Minikube. |
| Monitoring | Prometheus + Grafana |
| Centralized logging | Grafana Alloy, Loki, and Grafana |
| Source control | GitHub, feature branches and pull requests |

For SQLite on Kubernetes, use persistent volumes and avoid scaling multiple writer pods against the same SQLite file. The HPA demo should scale a stateless service or use a database design that supports concurrent replicas.

## 5. Repository structure and submission materials

| Material | Repository path or submission location |
| --- | --- |
| Final technical report | Report file in the final submission |
| Patient Service source, SQLite schema, dependencies, Dockerfile, and unit tests | `patient-service/` |
| Appointment Service source, SQLite schema, booking-page templates, dependencies, Dockerfile, and unit tests | `appointment-service/` · `appointment-service/templates/` |
| Notification Service source, SNS client, SQLite schema, dependencies, Dockerfile, and unit tests | `notification-service/` |
| Docker Compose application and test configurations | `docker-compose.yml` · `docker-compose.test.yml` |
| Kubernetes workload, service, configuration, storage, security, and autoscaling manifests | `k8s/` |
| Monitoring and centralized logging configuration, dashboard, and verification evidence | `monitoring/` |
| Cross-service automated tests and CI workflow | `tests/` · `.github/workflows/ci.yml` |
| Architecture diagrams, API contracts, database schemas, and integration test record | `docs/` |
| Deployment, rollback, and end-to-end acceptance evidence | `evidence/` |

Build images from the included Dockerfiles. The services initialize their own SQLite databases on startup. Run the booking flow with synthetic patient details. Supply AWS credentials and the SNS topic for your own lab environment when verifying email delivery.

## 6. Getting started

### Prerequisites

Install Git, Python 3, Docker Desktop (with Compose), and optionally Postman. For Kubernetes deployment, install `kubectl` and Minikube. AWS CLI is useful for SNS setup but not required if using the AWS Console.

Verify tools:

```bash
git --version
python --version
docker --version
docker compose version
kubectl version --client
minikube version
```

On some systems use `python3` instead of `python`.

### Clone the shared repository

```bash
git clone https://github.com/akinnirunseyi-web/hospital-appointment-system.git
cd hospital-appointment-system
```

Use an authorized GitHub account to clone the private repository. If you received an archive for assessment, extract it and run the setup commands from the repository root.


### Run with Docker Compose

The application uses Docker Compose to run three independent Flask microservices on a shared Docker network. Each service maintains its own SQLite database using a persistent Docker volume.

**Start all services:**

```bash
docker compose up -d --build --wait
```

**Check service health:**

```bash
docker compose ps
```

All three services should report `Up (healthy)`.

| Service | Port | Health endpoint |
|---|---|---|
| Patient Service | 5001 | http://localhost:5001/health |
| Appointment Service | 5002 | http://localhost:5002/health |
| Notification Service | 5003 | http://localhost:5003/health |

**View service logs:**

```bash
docker compose logs -f
```

**Stop the application:**

```bash
docker compose down
```

This stops and removes the containers while preserving the SQLite database volumes.

**Important:** Running `docker compose down -v` also removes the named volumes and deletes the stored database data.

The services communicate internally using Docker Compose service names:

- `http://patient-service:5001`
- `http://appointment-service:5002`
- `http://notification-service:5003`

For detailed setup instructions, environment configuration, database persistence, and troubleshooting, see [DOCKER_SETUP.md](DOCKER_SETUP.md).


### Test the application and APIs

Open the [booking page](http://localhost:5002/booking), register or verify a synthetic patient, and book an available slot.

The three microservices are accessible locally through the following ports:

- **Patient Service:** `http://localhost:5001`
- **Appointment Service:** `http://localhost:5002`
- **Notification Service:** `http://localhost:5003`

Verify service health using:

```bash
curl http://localhost:5001/health
curl http://localhost:5002/health
curl http://localhost:5003/health
```

Each service should return:

```json
{"status":"healthy"}
```

Health checks, internal service communication, and database persistence have been successfully tested using Docker Compose.

See the [Issue #21 acceptance evidence](evidence/issue-21/README.md) for the booking workflow and SNS email checks in Docker Compose and Minikube.


## 7. Amazon SNS setup (test-only)

1. Select the designated AWS account and create an SNS **Standard topic**.
2. Subscribe a team-controlled test email address and confirm the subscription from the inbox.
3. Set `AWS_REGION` and `SNS_TOPIC_ARN` to the region and full ARN of that topic.
4. Supply authorized credentials with `sns:Publish` and `sns:ListSubscriptionsByTopic` access to the topic. Include the session token for temporary Learner Lab credentials.
5. Book a synthetic appointment and verify the corresponding confirmation in the test inbox.

See the [Notification Service guide](notification-service/README.md), the [Docker Compose SNS setup](DOCKER_SETUP.md#enable-live-sns-email-delivery), and the [Kubernetes deployment guide](k8s/README.md). Keep credential values out of Git and screenshots.

## 8. Kubernetes deployment

The [Minikube deployment guide](k8s/README.md) covers image loading, the `hospital-app` namespace, Deployments, ClusterIP Services, configuration, persistent storage, probes, RBAC, NetworkPolicies, and the stateless HPA demonstration.

Once the Deployments are ready, forward the Appointment Service and open [http://localhost:15002/booking](http://localhost:15002/booking):

```powershell
kubectl --context minikube -n hospital-app port-forward svc/appointment-service 15002:5002
```

See the [Kubernetes security guide](k8s/security/README.md) for policy enforcement checks and the [monitoring guide](monitoring/README.md) for Prometheus, Grafana, Loki, and Alloy.

## 9. Testing and acceptance criteria

| Verification | Evidence |
| --- | --- |
| Patient registration, retrieval and update, slot availability, booking and cancellation | [Issue #21 acceptance results](evidence/issue-21/README.md) |
| Duplicate booking, invalid input, unknown patients, downstream outage, and notification failure | [Issue #21 acceptance results](evidence/issue-21/README.md) · [Issue #12 integration tests](docs/issue-12-integration-tests.md) |
| SNS email delivery in Docker Compose and Minikube | [Issue #21 acceptance results](evidence/issue-21/README.md) |
| Unit tests, cross-service integration tests, and Docker builds | [GitHub Actions workflow](.github/workflows/ci.yml) · [Verification run](https://github.com/akinnirunseyi-web/hospital-appointment-system/actions/runs/47984109725) |
| Kubernetes readiness, persistence checks, and HPA demonstration | [Kubernetes verification and scaling guide](k8s/README.md) |
| Patient Service rolling update and rollback | [Issue #20 deployment evidence](evidence/issue-20/README.md) |
| RBAC and NetworkPolicies | [Kubernetes security verification](k8s/security/README.md) |
| Metrics and centralized logs | [Monitoring setup and verification](monitoring/README.md) |

## 10. Delivery plan

| Week | Focus | Exit milestone |
|---|---|---|
| 1 | Scope, architecture, API contracts, databases, initial services | Basic APIs and first mocked end-to-end booking |
| 2 | Complete services, Dockerfiles, Compose, SNS | Integrated booking and test email via Docker Compose |
| 3 | Local Kubernetes, CI/CD, monitoring, logging, scaling | Running cluster with automation and observability |
| 4 | Security, testing, documentation, rehearsal | Verified final demo and submission materials |

## 11. Team responsibilities

| Member | Primary ownership | Cross-team responsibilities |
|---|---|---|
| **Seyi** | Patient Service and architecture | API contract coordination, end-to-end testing, documentation, presentation |
| **Justin** | Appointment Service | Dockerfiles/Compose integration, CI/CD |
| **Alahi** | Notification Service and SNS | Kubernetes, monitoring, centralized logging, HPA |

All members write unit tests for their own services, review teammates' pull requests, and participate in integration and the final demo. Kubernetes and CI/CD work should be shared where necessary to avoid bottlenecks.

## 12. GitHub collaboration workflow

**One repository, three individual GitHub accounts.** Each contributor works locally in a feature branch, opens a pull request, gets a review, and merges into `main` only after tests pass.

```bash
# Start from the latest main
git switch main
git pull origin main

# Create a short-lived branch for one task
git switch -c feature/patient-registration

# After making changes
git add patient-service/
git commit -m "Add patient registration endpoint"
git push -u origin feature/patient-registration
```

Open a pull request on GitHub targeting `main`. Request review from another team member. Once merged, everyone updates their local copy:

```bash
git switch main
git pull origin main
```

**Rules:**

- On this private repository, branch protection is not currently enforced; follow the pull-request and review process as a team agreement.

- Do not commit directly to `main`.
- Keep pull requests small and focused.
- Agree on API payloads, IDs, service names, and ports **before** building integrations.
- Use mocked Patient/Notification API responses to unblock Appointment Service development.
- Never commit `.env`, access keys, personal data, or generated database files.
- Hold short daily check-ins and at least two integration checkpoints per week.
- Use one designated, tested Kubernetes environment for the final demonstration.

### Ownership by folder

| Path | Lead |
|---|---|
| `patient-service/`, `docs/` | Seyi |
| `appointment-service/`, `docker-compose.yml`, `.github/workflows/` | Justin |
| `notification-service/`, `k8s/`, `monitoring/` | Alahi |

Ownership does not prevent contributions; changes should be reviewed by the relevant lead.

## CI/CD and local deployment

The [GitHub Actions workflow](.github/workflows/ci.yml) runs on pull requests
and pushes to `main`. It runs unit tests for the Patient, Appointment, and
Notification services, runs cross-service integration tests with Docker
Compose, and builds a Docker image for each service.

CI tags each image as `hospital-<service>:<commit-sha>` and builds it on the
GitHub Actions runner without pushing it to a registry. For Minikube, build
the images locally with the `:latest` tags listed in the deployment guide.

The workflow uses GitHub's read-only repository token for checkout and
requires no repository secrets. A failed test or Docker build fails its
job. Other services in the same matrix can finish and report their results.

Deployment to Minikube is a manual step. Follow the
[Minikube deployment guide](k8s/README.md) to build and load the images,
apply the Kubernetes manifests, and verify the services on your local cluster.

## 13. Troubleshooting pointers

| Symptom | First checks |
|---|---|
| Service unavailable | `docker compose ps`, container logs, mapped ports |
| Service-to-service call fails | Internal DNS/service name, target port, health endpoints |
| Kubernetes pod not ready | `kubectl describe pod`, `kubectl logs`, image pull and probe settings |
| Booking duplicates | Database uniqueness/transaction logic, concurrent requests |
| SNS email missing | Subscription confirmed, topic ARN/region, IAM permission, publish response |
| HPA not scaling | Metrics Server, CPU requests, HPA target, generated load |
| GitHub Actions check fails | Open the failed job in the Actions tab and review its logs. |
| Local Minikube deployment fails | Check the cluster status, loaded images, and pod status using the [Minikube deployment guide](k8s/README.md). |


## 14. Documentation and project status

The services, browser booking flow, Docker Compose setup, and local Kubernetes deployment are implemented. The [acceptance results](evidence/issue-21/README.md) record successful booking and SNS email checks in both environments. The [deployment evidence](evidence/issue-20/README.md) records the Patient Service rolling update and rollback.

The Kubernetes application defaults to one replica per SQLite-backed service. Autoscaling uses a separate stateless workload. SNS depends on valid credentials and a confirmed test subscription. Use synthetic data for demonstration and verify service health, monitoring, and email delivery on the machine used for the demo.
