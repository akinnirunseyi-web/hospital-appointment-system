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

Build the Notification Service Docker image when its Dockerfile is available:

`docker build -t hospital-notification:latest -f notification-service/Dockerfile notification-service`

Load the image into Minikube:

`minikube image load hospital-notification:latest`

The Notification Deployment uses `imagePullPolicy: Never`, so the image must exist inside Minikube before deployment.

These are future deployment instructions; the image has not yet been built or loaded.

### Notification Service Configuration

Required SNS environment variables:
- `AWS_REGION`: AWS region for SNS.
- `SNS_TOPIC_ARN`: SNS topic ARN for publishing notifications.

AWS authentication must be configured securely using the team AWS account. Do not commit AWS credentials to Git.

### SQLite Persistence Requirements

- Database: `notification-service/notifications.db` (relative to the application source directory).
- The current database path is defined in `database.py` and is not configurable through an environment variable.
- Kubernetes Pods can be replaced, so container-local SQLite data is not durable.
- A PersistentVolumeClaim and matching volume mount will be needed before production-like deployment.
- The volume mount must match the actual database directory inside the container.
- The final container filesystem path must be verified after the Dockerfile is available.
