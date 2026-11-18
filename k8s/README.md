# Kubernetes Configuration

## Local Kubernetes Setup

### Prerequisites
- Docker Desktop (Linux containers)
- Minikube
- kubectl

### Start Cluster
1. Start Docker Desktop.
2. Run: `minikube start --driver=docker`
3. Verify: `kubectl get nodes` (status: Ready).
4. Create namespace: `kubectl apply -f k8s/namespace.yaml`
5. Verify namespace: `kubectl get namespace hospital-app` (status: Active).

### Validate Initial Manifests
- `kubectl apply --dry-run=server -f k8s/deployments/notification-deployment.yaml`
- `kubectl apply --dry-run=server -f k8s/services/notification-service.yaml`

Dry-run validation does not create Kubernetes resources.

### Local Docker Image Loading
Build the three service images from the existing Dockerfiles (Issue #9):

```bash
docker build -t hospital-patient-service:latest ./patient-service
docker build -t hospital-appointment-service:latest ./appointment-service
docker build -t hospital-notification-service:latest ./notification-service
```

Load the images into Minikube:

```bash
minikube image load hospital-patient-service:latest
minikube image load hospital-appointment-service:latest
minikube image load hospital-notification-service:latest
```

The Notification Deployment uses `image: hospital-notification-service:latest` and `imagePullPolicy: Never`. Images must be loaded into Minikube before deployment. These commands document the procedure; they have not been executed as part of Issue #13.

### Service Configuration
| Service | Port | Kubernetes internal URL |
|---|---|---|
| Patient | 5001 | `http://patient-service:5001` |
| Appointment | 5002 | `http://appointment-service:5002` |
| Notification | 5003 | `http://notification-service:5003` |

The Appointment Service uses `PATIENT_SERVICE_URL` and `NOTIFICATION_SERVICE_URL` for internal communication.

Notification Service configuration:
- `DATABASE_PATH=/app/data/notifications.db`
- `AWS_REGION`: AWS region for SNS
- `SNS_TOPIC_ARN`: SNS topic ARN for publishing notifications

Configure AWS authentication securely using credentials from the designated AWS account. Never commit credentials or secrets to Git.

### SQLite Persistence Requirements
The Docker Compose configuration specifies these database paths:
- Patient: `/app/data/patients.db`
- Appointment: `/app/data/appointments.db`
- Notification: `/app/data/notifications.db`

The Notification Service reads `DATABASE_PATH` from its environment and defaults to `/app/notifications.db` if unset. For Kubernetes, configure `DATABASE_PATH=/app/data/notifications.db` and mount persistent storage at `/app/data`.

A PersistentVolumeClaim and matching volume mount will be required for durable data when deploying the services. Avoid multiple writers sharing one SQLite database file.

### Troubleshooting
- Cluster unavailable: run `minikube status` and `kubectl get nodes`; start Docker Desktop and Minikube if needed.
- Namespace missing: run `kubectl apply -f k8s/namespace.yaml`.
- Manifest validation failure: inspect the YAML and rerun the relevant `kubectl apply --dry-run=server -f ...` command.
- Image unavailable: verify the Docker image name and run `minikube image load <image-name>:latest` with the actual image name.
- Pod not ready: inspect `kubectl get pods -n hospital-app`, `kubectl describe pod <pod-name> -n hospital-app`, and `kubectl logs <pod-name> -n hospital-app`.
- Service connection failure: verify Kubernetes Service DNS names, ports, and `GET /health` endpoints.
- SQLite data missing after restart: verify `DATABASE_PATH`, the volume mount at `/app/data`, and the PersistentVolumeClaim.
- SNS publication failure: verify `AWS_REGION`, `SNS_TOPIC_ARN`, IAM permissions, and confirmed test subscriptions without exposing secrets.

