# Hospital Appointment Booking System

**Microservices Architecture Final Project**  
**Team:** Seyi, Justin, and Alahi    


## 1. Project overview

This project implements a small hospital appointment booking application using independent REST-based microservices. A patient can register, view available appointment slots, book or cancel an appointment, and receive an appointment confirmation through an Amazon SNS email subscription.

The goal is to demonstrate **microservice design, separate data ownership, Docker containerization, local Kubernetes orchestration, automated testing, CI/CD, monitoring, centralized logging, and deployment security**.

**Scope:** Synthetic patient records and predefined doctors/appointment slots only. 

## 2. Proposed architecture

```mermaid
flowchart TD
    Client[Postman / Optional Web UI] --> Patient[Patient Service]
    Client --> Appointment[Appointment Service]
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

Each service owns its own database. Service-to-service communication uses HTTP REST APIs and, within Kubernetes, DNS-based service discovery. The application runs locally; **SNS is the only proposed external AWS service**.

> **SNS limitation:** Email endpoints must confirm their topic subscriptions. A basic SNS topic is suitable for demonstrating notifications to preapproved test addresses, not for automatically emailing arbitrary patient addresses. For a production-style direct-to-recipient solution, consider Amazon SES instead.

## 3. Services and planned APIs

### Patient Service — Seyi

| Method | Endpoint | Purpose |
|---|---|---|
| `POST` | `/patients` | Register a synthetic patient |
| `GET` | `/patients` | List patients |
| `GET` | `/patients/{id}` | Retrieve a patient |
| `PUT` | `/patients/{id}` | Update a patient |
| `GET` | `/health` | Health check |

Patient data: `patient_id`, `name`, `email`, `phone`.

### Appointment Service — Justin

| Method | Endpoint | Purpose |
|---|---|---|
| `GET` | `/slots` | List available slots |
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

### Proposed API integration contract

1. Client creates a patient via `POST /patients`.
2. Client retrieves slots via `GET /slots`.
3. Client requests a booking via `POST /appointments`.
4. Appointment Service calls `GET /patients/{id}` to validate the patient.
5. Appointment Service atomically reserves the slot and saves the booking.
6. Appointment Service calls `POST /notifications` with appointment details.
7. Notification Service saves a notification record and publishes to SNS.
8. SNS sends the message to **confirmed subscribers**.

**Failure policy:** A notification failure must not silently undo an already committed appointment. Record the failure, return a clear status, and support retry or manual demonstration of recovery. API payload schemas, time zones, HTTP status codes, and retry behavior must be agreed before implementation.

## 4. Technology stack

| Area | Planned technology |
|---|---|
| Backend | Python 3 + Flask |
| Databases | SQLite for prototype, one isolated database per service |
| API validation | Postman / curl |
| Containerization | Docker + Docker Compose |
| Orchestration | Local Minikube Kubernetes |
| Cloud email integration | AWS SNS + boto3 |
| CI/CD | GitHub Actions; self-hosted runner for local cluster deployment |
| Monitoring | Prometheus + Grafana |
| Centralized logging | Fluent Bit with an appropriate log backend |
| Source control | GitHub, feature branches and pull requests |

For SQLite on Kubernetes, use persistent volumes and avoid scaling multiple writer pods against the same SQLite file. The HPA demo should scale a stateless service or use a database design that supports concurrent replicas.

## 5. Repository structure

```text
hospital-appointment-system/
├── patient-service/
│   ├── app.py
│   ├── database.py
│   ├── requirements.txt
│   ├── Dockerfile
│   └── tests/
├── appointment-service/
│   ├── app.py
│   ├── requirements.txt
│   ├── Dockerfile
│   └── tests/
├── notification-service/
│   ├── app.py
│   ├── sns_client.py
│   ├── requirements.txt
│   ├── Dockerfile
│   └── tests/
├── k8s/
│   ├── deployments/
│   ├── services/
│   ├── configmaps/
│   ├── storage/
│   ├── rbac.yaml
│   ├── network-policies.yaml
│   └── hpa.yaml
├── monitoring/
├── tests/
├── docs/
│   ├── architecture.md
│   ├── api-contracts.md
│   └── deployment-guide.md
├── .github/workflows/
│   └── ci-cd.yml
├── docker-compose.yml
├── .env.example
└── README.md
```


The repository structure above represents the target architecture for the completed project.

The Patient, Appointment, and Notification Services have been implemented sufficiently to run together using Docker Compose. Each service includes its own Dockerfile and SQLite database configuration.

The root `docker-compose.yml` and `DOCKER_SETUP.md` files are implemented and verified.

Some components shown in the target structure, including Kubernetes manifests, CI/CD workflows, monitoring configurations, and additional automated tests, may still be under development or awaiting verification.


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

The repository is private. Justin and Alahi must accept their collaborator invitations and authenticate using **their own GitHub accounts** before cloning.


### Run with Docker Compose

The application uses Docker Compose to run three independent Flask microservices on a shared Docker network. Each service maintains its own SQLite database using a persistent Docker volume.

**Start all services:**

```bash
docker compose up --build -d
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


### Test APIs


### Test APIs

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

Full end-to-end testing of patient registration, appointment booking, cancellation, notification creation, and AWS SNS email delivery remains to be completed or verified.


## 7. Amazon SNS setup (test-only)

1. Select **one designated AWS account** for the final demonstration.
2. Create an SNS **Standard topic** in the AWS Console.
3. Add an **Email** subscription for a team-controlled test address.
4. Open the confirmation email and approve the subscription.
5. Note the topic ARN and AWS Region.
6. Grant the Notification Service only the required `sns:Publish` permission on that topic.
7. Supply the region, topic ARN, and credentials through secure configuration; never commit secrets.
8. Test publication from the Notification Service and confirm the message appears in the test inbox.
9. Test failure behavior when SNS is unavailable or access is denied.

Suggested environment variable names (to finalize in the API/configuration contract):

```dotenv
AWS_REGION=ca-central-1
SNS_TOPIC_ARN=arn:aws:sns:REGION:ACCOUNT_ID:TOPIC_NAME
PATIENT_SERVICE_URL=http://patient-service:PORT
NOTIFICATION_SERVICE_URL=http://notification-service:PORT
```

Values above are **placeholders**, not working configuration. Use IAM roles where supported, or securely provision restricted credentials for the local demo. Never share access keys in chat, commits, screenshots, or the README.

## 8. Kubernetes deployment (planned)

After Docker integration passes:

```bash
minikube start
minikube addons enable metrics-server
kubectl create namespace hospital-app
kubectl apply -n hospital-app -f k8s/
kubectl get pods -n hospital-app
kubectl get services -n hospital-app
```

**Important:** The `kubectl apply` command assumes the directory contains valid Kubernetes manifests and that images, secrets, persistent storage, and service configuration are prepared. Depending on the final directory layout, manifests may need to be applied recursively (`kubectl apply -R`) or via Kustomize. Document the verified deployment command before the demo.

Kubernetes requirements include Deployments, Services, ConfigMaps, Secrets, persistent storage, DNS-based service discovery, resource requests/limits, HPA, readiness/liveness probes, RBAC, NetworkPolicies, and a demonstrated rolling update. Verify that the chosen local CNI actually enforces NetworkPolicies.

## 9. Testing and acceptance criteria

- [ ] Register and retrieve a patient
- [ ] View appointment slots
- [ ] Successfully book an available slot
- [ ] Reject double booking of the same slot
- [ ] Reject booking for a nonexistent patient
- [ ] Cancel an appointment
- [ ] Create and retrieve notification records
- [ ] Publish SNS confirmation to a confirmed test subscriber
- [ ] Handle SNS publishing failure without losing the booking
- [ ] Pass unit tests for each service
- [ ] Pass inter-service integration tests
- [ ] Pass end-to-end booking tests
- [x] Run all services through Docker Compose
- [x] Build and start all three microservices using Docker Compose
- [x] Verify health checks for Patient, Appointment, and Notification Services
- [x] Verify automatic connection to the shared Docker network
- [x] Verify Appointment Service communication with Patient Service
- [x] Verify Appointment Service communication with Notification Service
- [x] Verify SQLite database initialization for all three services
- [x] Verify SQLite data persistence after container recreation
- [x] Verify successful shutdown and restart of all three services
- [ ] Deploy all services to local Kubernetes
- [ ] Confirm data persists after pod restarts
- [ ] Demonstrate HPA on a safely scalable service
- [ ] Display metrics in Grafana and centralized logs
- [ ] Run CI/CD build, tests, and deployment
- [ ] Demonstrate a rolling update
- [ ] Validate RBAC and network policies

**Evidence:** Save screenshots, test output, and deployment instructions in `docs/` without exposing sensitive information.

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

### Suggested ownership by folder

| Path | Lead |
|---|---|
| `patient-service/`, `docs/` | Seyi |
| `appointment-service/`, `docker-compose.yml`, `.github/workflows/` | Justin |
| `notification-service/`, `k8s/`, `monitoring/` | Alahi |

Ownership does not prevent contributions; changes should be reviewed by the relevant lead.

## 13. Project rubric coverage

| Area | Planned evidence | Marks |
|---|---|---:|
| Architecture and design | Independent services, separate DBs, REST APIs, diagrams, discovery | 4 |
| Docker | Dockerfiles, Compose, environment and non-root security | 3 |
| Kubernetes | Manifests, networking, HPA, monitoring/logging, RBAC and policies | 4 |
| Testing | Unit, integration, end-to-end tests | 1.5 |
| CI/CD and deployment | Automated build/test/deploy and rolling update | 1.5 |
| Weekly group meetings | Individual progress presentations at required lab meetings | 6 |
| **Total** | | **20** |

The assignment lists meetings in weeks 6, 7, 9, 10, 11, and 12. Coordinate the four-week execution window with the instructor's required meeting schedule.

## 14. Final demonstration sequence

1. **Seyi:** Explain architecture, service boundaries, databases, and API contracts.
2. **Seyi:** Register and retrieve a synthetic patient.
3. **Justin:** Show available slots, book an appointment, and reject a conflicting booking.
4. **Alahi:** Show the notification record, SNS topic subscription, and received confirmation email.
5. **Justin:** Demonstrate Docker Compose and CI/CD workflow.
6. **Alahi:** Show Kubernetes pods, Services, scaling, metrics, and centralized logs.
7. **All:** Demonstrate tests, rolling update, security controls, and lessons learned.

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

## 15. Troubleshooting pointers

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


## 16. Documentation and project status

Project documentation will be updated as implementation and testing progress. Detailed Docker Compose setup and troubleshooting instructions are available in [DOCKER_SETUP.md](DOCKER_SETUP.md).

### Completed and verified

- **GitHub repository:** Private shared repository established with the agreed microservices project structure.
- **Patient Service:** Patient registration, patient lookup by ID, health checks, and validation for duplicate email registration and nonexistent patients.
- **Docker containerization:** Dockerfiles configured for Patient, Appointment, and Notification Services.
- **Docker Compose (Issue #10):** Configuration implemented, reviewed, tested, and merged into `main`.
- **Service health checks:** All three microservices successfully start and report healthy.
- **Internal networking:** Verified communication from Appointment Service to Patient Service and Notification Service using Docker service names.
- **Database initialization:** All three services successfully initialize their respective SQLite databases.
- **Database persistence:** Verified that all three SQLite databases retain data after containers are stopped, removed, and recreated.
- **Container restart:** Successfully tested a clean Docker Compose startup without manual intervention.

### Ongoing or pending verification

- Complete and verify the full patient registration, appointment booking, cancellation, and notification workflow.
- Complete AWS SNS integration and verify email delivery to a confirmed test subscriber.
- Deploy and validate the microservices using local Kubernetes (Minikube).
- Implement and verify CI/CD automation.
- Implement monitoring, centralized logging, and scaling demonstrations.
- Complete unit, integration, and end-to-end testing.
- Validate Kubernetes security controls, rolling updates, and final demonstration requirements.

### Current project status

The three microservices are containerized and can run together using Docker Compose. Health checks, internal networking, and SQLite database persistence have been successfully verified.

Full end-to-end appointment booking, AWS SNS email delivery, Kubernetes deployment, and the remaining project requirements are still subject to implementation or verification.

**Team workflow:** Contributors develop features on separate branches and submit pull requests for review before merging into `main`. Project documentation is maintained as implementation progresses.


---

