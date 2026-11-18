# Hospital Appointment Booking System — Docker Compose Setup

## Overview

The Hospital Appointment Booking System consists of three Flask microservices:

| Service | Port | Purpose |
|---|---:|---|
| Patient Service | 5001 | Manages patient records |
| Appointment Service | 5002 | Manages appointment bookings |
| Notification Service | 5003 | Manages notifications through Amazon SNS |

Docker Compose builds and runs each service in its own container. The services communicate through a shared Docker bridge network.

## Prerequisites

- Docker Desktop installed and running
- Docker Compose v2
- Git (optional, for cloning the repository)

Run all commands from the project root directory.

## 1. Start the Application

Build the images and start all services in detached mode:

```bash
docker compose up --build -d
```

To start the services again without rebuilding:

```bash
docker compose up -d
```

Appointment Service depends on Patient Service and Notification Service. Docker Compose waits for their healthchecks to pass before starting Appointment Service.

## 2. Verify Container Status

```bash
docker compose ps
```

All three services should eventually display `Up` and `(healthy)`.

## 3. Test Health Endpoints

```bash
curl -i http://localhost:5001/health
curl -i http://localhost:5002/health
curl -i http://localhost:5003/health
```

Each endpoint should return HTTP 200:

```json
{"status":"healthy"}
```

## 4. Test Internal Service Communication

Services communicate using their Compose service names on the internal Docker network.

From the Appointment Service container, test the Patient Service:

```bash
docker compose exec appointment-service python -c "import urllib.request; print(urllib.request.urlopen('http://patient-service:5001/health', timeout=5).read().decode())"
```

Test the Notification Service:

```bash
docker compose exec appointment-service python -c "import urllib.request; print(urllib.request.urlopen('http://notification-service:5003/health', timeout=5).read().decode())"
```

Both commands should return:

```json
{"status":"healthy"}
```

## 5. Persistent SQLite Storage

Each microservice stores its SQLite database in `/app/data`, backed by a dedicated named Docker volume:

| Service | Docker Volume | Database |
|---|---|---|
| Patient Service | `patient_data` | `patients.db` |
| Appointment Service | `appointment_data` | `appointments.db` |
| Notification Service | `notification_data` | `notifications.db` |

The named volumes preserve database files when containers are stopped, removed, and recreated.

To verify persistence:

1. Create a test record through the Patient Service API.
2. Stop and remove the containers:

```bash
docker compose down
```

3. Start the services again:

```bash
docker compose up -d
```

4. Retrieve the test record and verify that it still exists.

**Important:** `docker compose down` preserves named volumes. The command below permanently removes the Compose volumes and their stored database data:

```bash
docker compose down -v
```

Only use this command when you intentionally want to delete the persisted data.

## 6. Logs and Troubleshooting

View logs from all services:

```bash
docker compose logs -f
```

View logs from an individual service:

```bash
docker compose logs -f patient-service
docker compose logs -f appointment-service
docker compose logs -f notification-service
```

Check container status and health:

```bash
docker compose ps
```

Validate the Compose configuration:

```bash
docker compose config --quiet
```

Rebuild and restart the services after Dockerfile or dependency changes:

```bash
docker compose up --build -d
```

If a service is unhealthy, inspect its logs and verify that its health endpoint is responding.

## 7. AWS SNS Configuration

The Notification Service requires the following environment variables for SNS publishing:

- `AWS_REGION`
- `SNS_TOPIC_ARN`

AWS credentials with permission to publish to the configured SNS topic are also required.

These settings can be supplied through environment variables or a local `.env` file in the project root. Do not commit AWS credentials, access keys, or other secrets to Git.

SNS is an external integration dependency. The services can start and pass healthchecks without SNS configuration, but notification publishing requires valid AWS configuration and credentials.

## 8. Stop the Application

Stop and remove containers and the Compose network:

```bash
docker compose down
```

Named volumes are preserved.

## 9. Docker Architecture and Security Notes

- All services use the lightweight `python:3.12-slim` base image.
- Containers run as non-root users.
- Each service has its own Dockerfile and `.dockerignore`.
- Each service has a dedicated persistent SQLite volume.
- All services share the `hospital-network` bridge network.
- Docker healthchecks monitor the `/health` endpoint of each service.
- Appointment Service starts after Patient Service and Notification Service become healthy.
- Internal communication uses Docker Compose service-name DNS.
- The Flask development server is used for this academic demonstration and is not intended for production deployment.
