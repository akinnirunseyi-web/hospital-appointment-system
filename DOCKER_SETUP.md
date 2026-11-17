
# Hospital Appointment Booking System — Docker Setup

## Overview

This project contains three Flask microservices:

| Service | Port | Purpose |
|---|---|---|
| Patient Service | 5001 | Manages patient records |
| Appointment Service | 5002 | Manages appointment bookings |
| Notification Service | 5003 | Manages notifications through Amazon SNS |

Each microservice runs in its own Docker container.

## Prerequisites

- Docker Desktop installed and running
- Docker CLI available in the terminal

## 1. Build Docker Images

Run these commands from the project root:

```powershell
docker build -t hospital-patient-service:latest ./patient-service
docker build -t hospital-appointment-service:latest ./appointment-service
docker build -t hospital-notification-service:latest ./notification-service
```

## 2. Create Docker Network

```powershell
docker network create hospital-network
```

## 3. Run Containers

```powershell
docker run -d --name hospital-patient --network hospital-network -p 5001:5001 hospital-patient-service:latest

docker run -d --name hospital-notification --network hospital-network -p 5003:5003 hospital-notification-service:latest

docker run -d --name hospital-appointment --network hospital-network -p 5002:5002 -e PATIENT_SERVICE_URL=http://hospital-patient:5001 -e NOTIFICATION_SERVICE_URL=http://hospital-notification:5003 hospital-appointment-service:latest
```

## 4. Verify Containers

```powershell
docker ps
```

All three containers should have a status of `Up`.

## 5. Test Health Endpoints

```powershell
Invoke-RestMethod http://localhost:5001/health
Invoke-RestMethod http://localhost:5002/health
Invoke-RestMethod http://localhost:5003/health
```

Each endpoint should return a healthy status.

## 6. Test Service Communication

```powershell
docker exec hospital-appointment python -c "import requests; r=requests.get('http://hospital-patient:5001/health', timeout=5); print(r.status_code, r.json())"

docker exec hospital-appointment python -c "import requests; r=requests.get('http://hospital-notification:5003/health', timeout=5); print(r.status_code, r.json())"
```

Both commands should return HTTP 200 and a healthy status.

## 7. AWS SNS Configuration

The Notification Service requires the following environment variables for SNS publishing:

- `AWS_REGION`
- `SNS_TOPIC_ARN`

It also requires AWS credentials with permission to publish to the configured SNS topic.

These settings must be supplied securely at runtime. Do not store credentials in Dockerfiles, Docker images, or Git.

SNS setup is a separate integration dependency. The three services can run and pass health checks without SNS being configured, but notification publishing will fail until the configuration is provided.

## 8. Stop Containers

```powershell
docker stop hospital-patient hospital-appointment hospital-notification
```

## 9. Remove Containers

```powershell
docker rm hospital-patient hospital-appointment hospital-notification
```

## Notes

- Dockerfiles use the lightweight `python:3.12-slim` base image.
- Containers run as non-root users.
- `.dockerignore` files exclude local databases, virtual environments, and unnecessary files.
- SQLite databases are currently stored inside containers and are not persisted across container removal. Persistent volumes can be configured separately.
- The Flask development server is used for this academic demonstration and is not intended for production deployment.
