# Kubernetes Monitoring and Centralized Logging

## 1. Overview

This directory contains the monitoring and centralized logging configuration for the Hospital Appointment System.

The observability stack uses:

- **Prometheus** to collect Kubernetes, container and application metrics.
- **Grafana** to visualize service availability, HTTP traffic, request latency, CPU and memory usage.
- **Loki** to store and query centralized application logs.
- **Grafana Alloy** to discover Kubernetes pods, collect container logs and forward them to Loki.

The three monitored microservices are:

| Service | Kubernetes Service | Application port |
|---|---|---:|
| Patient | `patient-service` | 5001 |
| Appointment | `appointment-service` | 5002 |
| Notification | `notification-service` | 5003 |

All application services run in the `hospital-app` namespace. Monitoring components run in the `monitoring` namespace.

## 2. Architecture

```text
Patient Service --------\
Appointment Service -----+----> /metrics ----> Prometheus
Notification Service ----/                       |
                                                  v
                                            Grafana Dashboard

Kubernetes Pod Logs
        |
        v
   Grafana Alloy
        |
        v
       Loki
        |
        v
 Grafana Explore
```

Each microservice exposes a `/metrics` endpoint and produces structured JSON application logs.

Alloy discovers pods in the `hospital-app` namespace and forwards their logs to Loki.

## 3. Installed versions

The following versions are currently deployed:

| Component | Helm chart | Application version |
|---|---|---|
| Prometheus stack | kube-prometheus-stack 94.2.0 | Prometheus Operator 0.95.2 |
| Loki | loki 21.6.4 | Loki 3.7.11 |
| Alloy | alloy 1.16.0 | 1.22.0 |

## 4. Installation and deployment

Create the monitoring namespace:

```bash
kubectl create namespace monitoring --dry-run=client -o yaml | kubectl apply -f -
```

Add the Helm repositories:

```bash
helm repo add prometheus-community https://prometheus-community.github.io/helm-charts
helm repo add grafana https://grafana.github.io/helm-charts
helm repo add grafana-community https://grafana.github.io/helm-charts

helm repo update
```

### 4.1 Deploy Prometheus and Grafana

```bash
helm upgrade --install monitoring \
  prometheus-community/kube-prometheus-stack \
  --version 94.2.0 \
  --namespace monitoring \
  --values monitoring/prometheus/values.yaml \
  --wait
```

### 4.2 Deploy Loki

```bash
helm upgrade --install loki \
  grafana-community/loki \
  --version 21.6.4 \
  --namespace monitoring \
  --values monitoring/loki/values.yaml \
  --wait
```

Loki is configured in single-binary (Monolithic) mode with one replica and a replication factor of one, suitable for this local development environment.

### 4.3 Deploy Grafana Alloy

```bash
helm upgrade --install alloy \
  grafana/alloy \
  --version 1.16.0 \
  --namespace monitoring \
  --values monitoring/alloy/values.yaml \
  --wait
```

### 4.4 Configure application metrics scraping

Apply the ServiceMonitor:

```bash
kubectl apply -f monitoring/prometheus/hospital-services-servicemonitor.yaml
```

The ServiceMonitor selects services labelled `monitoring: enabled` in the `hospital-app` namespace and scrapes their `/metrics` endpoint every 15 seconds.

## 5. Application metrics

Each microservice exposes:

```text
GET /metrics
```

The application exports:

- `http_requests_total`: total HTTP requests, labelled by service, method, endpoint and status code.
- `http_request_duration_seconds`: HTTP request duration histogram.

Prometheus also collects Kubernetes and container metrics.

Verify the targets:

```bash
kubectl port-forward svc/monitoring-kube-prometheus-prometheus \
  -n monitoring 19090:9090
```

Open:

```text
http://localhost:19090/targets
```

The three application targets should have the `UP` state.

Example PromQL queries:

```promql
up{namespace="hospital-app"}
```

```promql
sum by (service) (
  rate(http_requests_total{namespace="hospital-app"}[5m])
)
```

```promql
histogram_quantile(
  0.95,
  sum by (le, service) (
    rate(http_request_duration_seconds_bucket{namespace="hospital-app"}[5m])
  )
)
```

## 6. Grafana dashboard

Start port forwarding:

```bash
kubectl port-forward svc/monitoring-grafana \
  -n monitoring 3000:80
```

Open:

```text
http://localhost:3000
```

Sign in with the Grafana administrator credentials stored in the Kubernetes Secret `monitoring-grafana`.

Do not commit or share the administrator password.

The dashboard is titled **Hospital Services - Observability** and contains six panels:

1. Microservice Availability
2. HTTP Requests per Second
3. HTTP 5xx Error Rate
4. HTTP Request Latency - p95
5. Container CPU Usage
6. Container Memory Usage

The dashboard definition is stored in:

```text
monitoring/grafana/hospital-services-dashboard.json
```

Prometheus is the default Grafana data source. Loki is configured as an additional data source.

### 6.1 Import the dashboard on a fresh Minikube cluster

The dashboard JSON is included in this repository. After deploying the monitoring stack:

1. Start Grafana port forwarding from the repository root:

   ```bash
   kubectl port-forward svc/monitoring-grafana -n monitoring 3000:80
   ```

2. Open `http://localhost:3000` and sign in using the Grafana administrator credentials stored in the Kubernetes Secret `monitoring-grafana`.
3. In Grafana, open **Dashboards** and select **New > Import**.
4. Select **Upload dashboard JSON file**.
5. Choose `monitoring/grafana/hospital-services-dashboard.json` from the repository.
6. If prompted, select **Prometheus** as the Prometheus data source.
7. Click **Import**.

The dashboard should appear as **Hospital Services - Observability**. Confirm that all three application targets are UP in Prometheus before interpreting the panels.

## 7. Centralized logging

Alloy discovers Kubernetes pods in the `hospital-app` namespace and forwards their container logs to:

```text
http://loki.monitoring.svc.cluster.local:3100/loki/api/v1/push
```

Application logs are JSON-formatted and include:

- UTC timestamp
- Service name
- Severity
- Logger name
- Event message
- HTTP request metadata, when applicable
- Exception type, when applicable

HTTP request metadata includes method, route, response status and duration.

### 7.1 Query logs in Grafana

Open Grafana, select **Explore**, and choose the **Loki** data source.

Useful LogQL queries:

All hospital application logs:

```logql
{namespace="hospital-app"}
```

Patient service:

```logql
{namespace="hospital-app", service="patient-service"}
```

Appointment service:

```logql
{namespace="hospital-app", service="appointment-service"}
```

Notification service:

```logql
{namespace="hospital-app", service="notification-service"}
```

HTTP request completion events:

```logql
{namespace="hospital-app"} |= "HTTP request completed"
```

### 7.2 Controlled logging test

A synthetic HTTP 404 request can be used to verify that application logs reach Loki.

In a separate terminal, start a temporary port-forward:

```bash
kubectl port-forward svc/patient-service \
  -n hospital-app 15001:5001
```

Send a request to a deliberately nonexistent route:

```bash
curl -i http://127.0.0.1:15001/__monitoring_test_not_found__
```

The expected response is HTTP 404.

In Grafana Explore, query:

```logql
{namespace="hospital-app", service="patient-service"} |= "HTTP request completed"
```

Verify that the corresponding JSON log entry contains the route, HTTP status `404`, timestamp and service name.

This test uses synthetic data and does not require real patient information.

## 8. Health checks and troubleshooting

Check monitoring pods:

```bash
kubectl get pods -n monitoring
```

Check application pods:

```bash
kubectl get pods -n hospital-app
```

Check Helm releases:

```bash
helm list -n monitoring
```

Check the Loki readiness endpoint from inside the cluster:

```bash
kubectl run loki-health-check \
  -n monitoring \
  --rm -i \
  --restart=Never \
  --image=curlimages/curl \
  -- curl -fsS http://loki.monitoring.svc.cluster.local:3100/ready
```

Common troubleshooting steps:

| Symptom | Recommended check |
|---|---|
| Prometheus target is DOWN | Check ServiceMonitor selectors, service labels, named metrics ports and `/metrics` endpoint |
| Grafana cannot connect to Loki | Check Loki pod readiness and the Loki data source URL |
| No logs appear in Loki | Check Alloy pod status, Alloy logs, pod discovery and Loki readiness |
| Grafana dashboard is missing | Check the dashboard ConfigMap and Grafana dashboard sidecar |
| Loki reports unhealthy ring | Verify the single-binary configuration and replication factor |
| Grafana is inaccessible | Verify the port-forward and Grafana service |

Useful commands:

```bash
kubectl logs deployment/alloy -n monitoring
kubectl logs statefulset/loki -n monitoring
kubectl describe servicemonitor hospital-services -n monitoring
```

## 9. Security and privacy

The observability configuration follows these precautions:

- Do not log patient names, email addresses, phone numbers or patient identifiers.
- Do not log request bodies or notification message contents.
- Do not expose credentials, AWS secrets or access tokens in logs.
- Use generic application error messages.
- Keep Grafana administrator credentials in Kubernetes Secrets.
- Use synthetic data for monitoring and logging tests.

Monitoring logs should contain technical diagnostic information only.

## 10. Configuration files

```text
monitoring/
├── alloy/
│   └── values.yaml
├── grafana/
│   └── hospital-services-dashboard.json
├── loki/
│   └── values.yaml
├── prometheus/
│   ├── hospital-services-servicemonitor.yaml
│   └── values.yaml
└── README.md
```
