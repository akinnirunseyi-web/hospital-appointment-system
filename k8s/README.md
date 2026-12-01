# Kubernetes Deployment

## Overview

This directory contains the Kubernetes manifests for deploying the
Hospital Appointment Booking System to a local Minikube cluster.

The application consists of three independent Flask microservices:

-   Patient Service --- Port 5001
-   Appointment Service --- Port 5002
-   Notification Service --- Port 5003

The services communicate through Kubernetes internal DNS. Each service
maintains its own SQLite database using persistent storage. The
Notification Service integrates with Amazon SNS to publish appointment
confirmation emails.

## Prerequisites

-   Docker Desktop (Linux containers)
-   Minikube
-   kubectl
-   Python 3.12 (for local development)
-   AWS Academy Learner Lab account (for live SNS integration)

## Kubernetes Architecture

  Component                   Kubernetes Resource      Port
  --------------------------- ------------------------ ------
  Patient Service             Deployment and Service   5001
  Appointment Service         Deployment and Service   5002
  Notification Service        Deployment and Service   5003
  Application configuration   ConfigMap                ---
  AWS authentication          Secret                   ---
  Patient database            PersistentVolumeClaim    ---
  Appointment database        PersistentVolumeClaim    ---
  Notification database       PersistentVolumeClaim    ---

All resources are deployed in the `hospital-app` namespace.

## Local Kubernetes Setup

### Start the cluster

Start Docker Desktop, then run:

``` bash
minikube start --driver=docker
```

Verify the cluster:

``` bash
kubectl get nodes
minikube status
```

Create the application namespace:

``` bash
kubectl apply -f k8s/namespace.yaml
```

Verify:

``` bash
kubectl get namespace hospital-app
```

## Docker Image Build and Loading

Build the three service images:

``` bash
docker build -t hospital-patient-service:latest ./patient-service
docker build -t hospital-appointment-service:latest ./appointment-service
docker build -t hospital-notification-service:latest ./notification-service
```

Load the images into Minikube:

``` bash
minikube image load hospital-patient-service:latest
minikube image load hospital-appointment-service:latest
minikube image load hospital-notification-service:latest
```

Verify:

``` bash
minikube image ls
```

The Deployments use `imagePullPolicy: Never`, allowing Minikube to use
the locally loaded images.

## Application Configuration

The application uses the ConfigMap `hospital-app-config`.

Configuration includes:

-   Patient database path
-   Appointment database path
-   Notification database path
-   Patient Service URL
-   Notification Service URL
-   AWS region
-   SNS topic ARN

The AWS region and SNS topic ARN are non-secret configuration values.
The Notification Service receives the ConfigMap settings through
`envFrom`. AWS credentials are provided separately through a Kubernetes
Secret.

## AWS SNS Configuration

The Notification Service integrates with Amazon SNS using boto3.

Required configuration:

-   `AWS_REGION`
-   `SNS_TOPIC_ARN`
-   `AWS_ACCESS_KEY_ID`
-   `AWS_SECRET_ACCESS_KEY`
-   `AWS_SESSION_TOKEN` (for temporary AWS Academy credentials)

AWS Academy Learner Lab credentials are temporary and must be refreshed
when the lab session expires.

### Kubernetes Secret

The AWS credentials are stored in the Kubernetes Secret
`aws-sns-credentials`. The Notification Deployment references this
Secret using `secretRef`.

Credentials must never be committed to GitHub or included directly in
Kubernetes YAML files.

For local development, the Secret can be created using the AWS
credentials obtained from the active Learner Lab session.

Kubernetes Secrets are not automatically encrypted at rest. Production
environments should use appropriate encryption, access controls and
managed secret solutions.

### SNS Email Subscription

The SNS topic must be a Standard topic with at least one confirmed email
subscription. Only confirmed subscribers receive email notifications.

The Notification Service checks for a confirmed email subscription
before publishing a message.

## Deploy the Application

### Fresh Deployment Prerequisites

Create the namespace and load the Docker images first.

Configure valid AWS credentials in your shell environment.
Create the Kubernetes Secret:

    kubectl create secret generic aws-sns-credentials -n hospital-app --from-literal=AWS_ACCESS_KEY_ID="$AWS_ACCESS_KEY_ID" --from-literal=AWS_SECRET_ACCESS_KEY="$AWS_SECRET_ACCESS_KEY" --from-literal=AWS_SESSION_TOKEN="$AWS_SESSION_TOKEN"

Never print or commit credential values.

Apply persistent storage:

    kubectl apply -f k8s/storage/persistent-volume-claims.yaml

Apply security resources before deploying workloads:

    kubectl apply -f k8s/security/

For existing deployments, verify PVC names before applying
manifests to avoid switching existing database volumes.

See [Security Documentation](security/README.md)
for security controls, verification results and limitations.

### Application Resources


Apply the ConfigMap:

``` bash
kubectl apply -f k8s/config/app-config.yaml
```

Apply the Kubernetes Services:

``` bash
kubectl apply -f k8s/services/
```

Apply the Deployments:

``` bash
kubectl apply -f k8s/deployments/
```

Verify the resources:

``` bash
kubectl get pods -n hospital-app
kubectl get services -n hospital-app
kubectl get pvc -n hospital-app
```

## Service Communication

The microservices communicate using Kubernetes internal DNS.

  Service                Internal URL
  ---------------------- ------------------------------------
  Patient Service        `http://patient-service:5001`
  Appointment Service    `http://appointment-service:5002`
  Notification Service   `http://notification-service:5003`

The Appointment Service uses the Patient Service to validate patients
and the Notification Service to initiate appointment notifications.

## Persistent Storage

Each microservice has a separate PersistentVolumeClaim.

  Service        Database Path                  PVC
  -------------- ------------------------------ ---------------------
  Patient        `/app/data/patients.db`        `patient-data`
  Appointment    `/app/data/appointments.db`    `appointment-data`
  Notification   `/app/data/notifications.db`   `notification-data`

Each database is mounted at `/app/data` inside its respective container.
The databases are stored separately to avoid multiple services writing
to the same SQLite database file.

Verify persistent storage:

``` bash
kubectl get pvc -n hospital-app
```

Inspect database files:

``` bash
kubectl exec -n hospital-app deployment/patient-service -- ls -l /app/data
kubectl exec -n hospital-app deployment/appointment-service -- ls -l /app/data
kubectl exec -n hospital-app deployment/notification-service -- ls -l /app/data
```

## Health Checks

The Deployments use readiness and liveness probes against each service's
`/health` endpoint.

Verify service health:

``` bash
kubectl get pods -n hospital-app
```

Test internal service communication:

``` bash
kubectl exec -n hospital-app deployment/appointment-service -- python -c "import urllib.request; print(urllib.request.urlopen('http://patient-service:5001/health').read().decode())"
```

``` bash
kubectl exec -n hospital-app deployment/appointment-service -- python -c "import urllib.request; print(urllib.request.urlopen('http://notification-service:5003/health').read().decode())"
```

## Verification and Integration Testing

The Kubernetes deployment was successfully tested on November 24, 2026.

### Deployment Verification

-   All three microservices deployed successfully.
-   All three Pods reached `Running` and `Ready` status.
-   Kubernetes Services and internal endpoints were verified.
-   ConfigMap configuration was successfully loaded.
-   All three PersistentVolumeClaims reached `Bound` status.
-   Database files were created in their respective persistent storage
    locations.
-   Database persistence was verified after Pod restarts.
-   Patient and Notification Service health checks returned HTTP 200.

### AWS SNS Integration

The Notification Service was successfully authenticated against AWS
using temporary AWS Academy Learner Lab credentials.

Verification included:

-   AWS STS authentication successful.
-   SNS topic access successful.
-   Confirmed email subscription detected.
-   Direct SNS publication successful.
-   Test email received successfully.

### End-to-End Appointment Booking Test

An appointment booking was executed through the Appointment Service
running in Kubernetes.

  Field                 Result
  --------------------- -------------
  HTTP response         201 Created
  Appointment ID        2
  Patient ID            1
  Doctor ID             10
  Slot ID               102
  Appointment status    Confirmed
  Notification status   Published

The appointment confirmation email was successfully received through
Amazon SNS.

**Result:** The complete workflow from patient validation and
appointment booking through notification publication and email delivery
was successfully demonstrated.

## Troubleshooting

  -----------------------------------------------------------------------
  Issue                               Recommended Check
  ----------------------------------- -----------------------------------
  Minikube unavailable                Run `minikube status` and verify
                                      Docker Desktop

  Namespace missing                   Apply `k8s/namespace.yaml`

  Pod not ready                       Run `kubectl describe pod` and
                                      inspect Pod logs

  Image unavailable                   Verify image names and load images
                                      into Minikube

  Service communication failure       Verify Service DNS names, ports and
                                      health endpoints

  Database persistence issue          Check database paths, volume mounts
                                      and PVC status

  SNS authentication failure          Verify AWS credentials and active
                                      Learner Lab session

  SNS publication failure             Check topic ARN, AWS region, IAM
                                      permissions and confirmed
                                      subscriptions

  Email not received                  Verify SNS subscription status and
                                      check spam
  -----------------------------------------------------------------------

## Security Considerations

-   Never commit AWS access keys, secret keys or session tokens.
-   Never commit AWS credential files or `.env` files.
-   Use Kubernetes Secrets for local AWS credential injection.
-   Restrict access to Kubernetes Secrets.
-   Refresh temporary AWS Academy credentials when the lab session
    expires.
-   Use appropriate production-grade secret management and encryption
    for production deployments.

## Kubernetes Resource Management and Autoscaling
### Resource Requests and Limits

CPU and memory requests and limits have been configured for the Patient, Appointment, and Notification Services.

| Resource | Request | Limit |
|---|---|---|
| CPU | 100m | 500m |
| Memory | 128Mi | 256Mi |

Resource requests help Kubernetes allocate sufficient resources when scheduling pods, while resource limits prevent containers from exceeding their configured CPU and memory allocations.

Each hospital microservice is configured with one replica because the application uses SQLite databases with persistent storage. Horizontal autoscaling is therefore demonstrated separately using a stateless application.

### Metrics Server

The Minikube Metrics Server addon provides CPU and memory utilization metrics for Kubernetes workloads.

These metrics are required for CPU-based Horizontal Pod Autoscaling.

Enable the Metrics Server:

```bash
minikube addons enable metrics-server
```

Verify that resource metrics are available:

```bash
kubectl top pods -n hospital-app
```

The Metrics Server was enabled and successfully provided CPU utilization data during autoscaling testing.

### Horizontal Pod Autoscaler (HPA)

A separate stateless application, `hpa-demo`, is used to demonstrate CPU-based horizontal autoscaling without affecting the three hospital microservices.

The autoscaling manifests are located in `k8s/autoscaling/`:

- `hpa-demo-deployment.yaml`
- `hpa-demo-service.yaml`
- `hpa-demo-hpa.yaml`

The HPA uses the following configuration:

| Setting | Value |
|---|---|
| Target Deployment | hpa-demo |
| Minimum Replicas | 1 |
| Maximum Replicas | 3 |
| Target CPU Utilization | 50% |

Apply the autoscaling manifests:

```bash
kubectl apply -f k8s/autoscaling/
```

Verify the HPA:

```bash
kubectl get hpa -n hospital-app
```

The HPA automatically adjusts the number of demo pods based on CPU utilization reported by the Metrics Server.


### Autoscaling Load Test

A temporary BusyBox pod was used to generate continuous HTTP requests against the internal `hpa-demo` Service.

Start the load generator:

```bash
kubectl run hpa-load-generator -n hospital-app --image=busybox:1.36 --restart=Never -- /bin/sh -c "while true; do wget -q -O /dev/null http://hpa-demo; done"
```

Monitor the Horizontal Pod Autoscaler:

```bash
kubectl get hpa -n hospital-app --watch
```

Stop the load generator:

```bash
kubectl delete pod hpa-load-generator -n hospital-app
```

### Autoscaling Test Results — November 24, 2026

| Test Stage | CPU Utilization | Replicas |
|---|---|---|
| Before load | 1% | 1 |
| During load | 423% | 1 initially, then 3 |
| After load | 1% | 1 |

During the load test, CPU utilization increased above the configured 50% target. Kubernetes automatically scaled the `hpa-demo` deployment from one replica to three replicas.

After the load generator was deleted, CPU utilization decreased to 1%. Following the scale-down stabilization period, Kubernetes automatically reduced the deployment to one replica.

**Result: PASS — Automatic scale-up and scale-down were successfully demonstrated.**

The Patient, Appointment, and Notification Services remained configured with one replica each to preserve their SQLite-based storage architecture.

### SQLite Database Integrity Verification

Following the autoscaling demonstration, the Patient, Appointment, and Notification Services were verified to be running with one replica each.

SQLite integrity checks were performed against all three databases using `PRAGMA integrity_check`.

| Service | Database | Integrity Check |
|---|---|---|
| Patient | patients.db | PASS |
| Appointment | appointments.db | PASS |
| Notification | notifications.db | PASS |

All three databases returned `ok`, confirming that the database files were accessible and passed SQLite integrity checks after autoscaling testing.

### Production Deployment Recommendations

The current architecture uses SQLite databases with persistent storage. The three hospital microservices should remain at one replica each because the current database architecture is not designed for concurrent access from multiple application replicas.

For production deployment, the following improvements are recommended:

- Migrate from SQLite to a production-grade database such as PostgreSQL to support concurrent application replicas.
- Configure database backups, recovery procedures, and persistent storage monitoring.
- Enable HPA for the hospital microservices only after validating database concurrency, application behaviour, and readiness for horizontal scaling.
- Adjust CPU and memory requests, limits, and autoscaling thresholds based on production performance testing.
- Implement centralized monitoring, logging, and alerting for resource utilization and scaling events.

The separate stateless `hpa-demo` deployment demonstrates Kubernetes autoscaling without introducing additional replicas of the SQLite-backed hospital services.


## Final Deployment Readiness Notes

Documentation reviewed on December 1, 2026.

- Historical deployment and autoscaling results are documented above.
- Issue #17 security verification is documented in security/README.md.
- SQLite-backed hospital services remain at one replica each.
- The stateless HPA demonstration supports one to three replicas.
- Live SNS authentication was not reverified during Issue #17.
- Live SNS delivery requires valid AWS credentials and a confirmed email subscription.
- Monitoring and centralized logging are documented separately.
