# Kubernetes Deployment

This guide deploys the Hospital Appointment Booking System to a local Minikube cluster and verifies the booking workflow, SQLite persistence, and Amazon SNS email delivery. Run the commands from the repository root. The command blocks work in PowerShell unless a Bash variant is labelled.

## Architecture

| Deployment and Service | Internal URL | SQLite file | PersistentVolumeClaim |
| --- | --- | --- | --- |
| Patient | `http://patient-service:5001` | `/app/data/patients.db` | `patient-data` |
| Appointment | `http://appointment-service:5002` | `/app/data/appointments.db` | `appointment-data` |
| Notification | `http://notification-service:5003` | `/app/data/notifications.db` | `notification-data` |

The application resources run in the `hospital-app` namespace. The Appointment Service uses Kubernetes DNS to reach the Patient Service for validation and the Notification Service for confirmation messages. Each deployment mounts its own claim at `/app/data` and uses HTTP readiness and liveness probes on `/health`.

The `hospital-app-config` ConfigMap contains database paths, internal service URLs, the AWS region, and the SNS topic ARN. The Notification Service reads the region and ARN from the ConfigMap and AWS credentials from the `aws-sns-credentials` Secret.

## 1. Start Minikube

Install Docker Desktop with Linux containers enabled, Minikube, and `kubectl`. Start Docker Desktop. Live email delivery also requires an active AWS Academy Learner Lab session or another authorized AWS environment.

```powershell
minikube start --driver=docker
minikube status
kubectl --context minikube get nodes
kubectl --context minikube apply -f k8s/namespace.yaml
kubectl --context minikube get namespace hospital-app
```

Continue when the node is `Ready` and the namespace exists. The commands below target the default `minikube` profile.

## 2. Build and load the service images

```powershell
docker build -t hospital-patient-service:latest ./patient-service
docker build -t hospital-appointment-service:latest ./appointment-service
docker build -t hospital-notification-service:latest ./notification-service

minikube image load hospital-patient-service:latest
minikube image load hospital-appointment-service:latest
minikube image load hospital-notification-service:latest

minikube image ls
```

The Deployments use `imagePullPolicy: Never`, so all three image tags must be present in Minikube. CI builds and tests the images separately. See the [CI workflow](../.github/workflows/ci.yml).

## 3. Configure SNS and AWS credentials

### Configure the topic and email subscription

1. In the active Learner Lab, open Amazon SNS and choose a **Standard** topic your lab credentials can access. Create a test topic if needed and permitted by the lab.
2. Create an **Email** subscription using a team-controlled test inbox. Open the subscription email and confirm it. In SNS, verify that a subscription ARN appears in place of `PendingConfirmation`.
3. Edit your local copy of [`k8s/config/app-config.yaml`](config/app-config.yaml). Before applying it, set `AWS_REGION` to the topic's region and `SNS_TOPIC_ARN` to the full topic ARN from the SNS console. Use the topic from your own lab session. Keep the remaining ConfigMap entries. The region and topic ARN are configuration values. Keep your lab-specific changes local.
4. Verify that the credentials have `sns:ListSubscriptionsByTopic` and `sns:Publish` on that topic. The Notification Service checks for a confirmed email subscription before publishing. See the [Notification Service guide](../notification-service/README.md).

### Create or update the credentials Secret

Make the current Learner Lab credentials available as `AWS_ACCESS_KEY_ID`, `AWS_SECRET_ACCESS_KEY`, and `AWS_SESSION_TOKEN` in your deployment shell. Use the same shell to run the command. Credentials belong in the Secret. Keep credential values out of Git, screenshots, logs, and shared transcripts.

**PowerShell**

```powershell
$required = 'AWS_ACCESS_KEY_ID', 'AWS_SECRET_ACCESS_KEY', 'AWS_SESSION_TOKEN'
$missing = $required | Where-Object {
    [string]::IsNullOrWhiteSpace([Environment]::GetEnvironmentVariable($_))
}
if ($missing) { throw "Set these Learner Lab variables first: $($missing -join ', ')" }

kubectl --context minikube -n hospital-app create secret generic aws-sns-credentials --from-literal="AWS_ACCESS_KEY_ID=$env:AWS_ACCESS_KEY_ID" --from-literal="AWS_SECRET_ACCESS_KEY=$env:AWS_SECRET_ACCESS_KEY" --from-literal="AWS_SESSION_TOKEN=$env:AWS_SESSION_TOKEN" --dry-run=client -o yaml |
  kubectl --context minikube apply --server-side -f -
```

**Bash**

```bash
kubectl --context minikube -n hospital-app create secret generic aws-sns-credentials \
  --from-literal="AWS_ACCESS_KEY_ID=${AWS_ACCESS_KEY_ID:?Set AWS_ACCESS_KEY_ID}" \
  --from-literal="AWS_SECRET_ACCESS_KEY=${AWS_SECRET_ACCESS_KEY:?Set AWS_SECRET_ACCESS_KEY}" \
  --from-literal="AWS_SESSION_TOKEN=${AWS_SESSION_TOKEN:?Set AWS_SESSION_TOKEN}" \
  --dry-run=client -o yaml | kubectl --context minikube apply --server-side -f -
```

Check that the Secret exists without displaying its data:

```powershell
kubectl --context minikube -n hospital-app get secret aws-sns-credentials
```

## 4. Apply storage, security, and application resources

For an existing deployment, verify that the Deployment claim names match the existing bound PVCs before applying storage. This preserves access to the existing SQLite records.

```powershell
kubectl --context minikube apply -f k8s/storage/persistent-volume-claims.yaml
kubectl --context minikube apply -f k8s/security/
kubectl --context minikube apply -f k8s/config/app-config.yaml
kubectl --context minikube apply -f k8s/services/
kubectl --context minikube apply -f k8s/deployments/
```

The security manifests define service accounts, RBAC, and NetworkPolicies. See the [security guide](security/README.md) for verification steps and the requirement for a network plugin that enforces NetworkPolicies.

### Refresh an existing deployment

When Learner Lab credentials expire, obtain a fresh credential set and rerun the Secret command in step 3. If the topic or region changed, update and reapply the ConfigMap. Restart the Notification Service after either change so the replacement pod reads the new environment values.

```powershell
kubectl --context minikube apply -f k8s/config/app-config.yaml
kubectl --context minikube -n hospital-app rollout restart deployment/notification-service
kubectl --context minikube -n hospital-app rollout status deployment/notification-service --timeout=180s
```

## 5. Verify rollout, networking, and storage

```powershell
kubectl --context minikube -n hospital-app rollout status deployment/patient-service --timeout=180s
kubectl --context minikube -n hospital-app rollout status deployment/appointment-service --timeout=180s
kubectl --context minikube -n hospital-app rollout status deployment/notification-service --timeout=180s
kubectl --context minikube -n hospital-app get deployments,pods,services,pvc
```

Expect all three application Deployments to be available, their pods to be ready, and their PVCs to show `Bound`.

From the Appointment Service pod, verify DNS and HTTP access to the other services:

```powershell
kubectl --context minikube -n hospital-app exec deployment/appointment-service -- python -c "from urllib.request import urlopen; print(urlopen('http://patient-service:5001/health', timeout=5).status)"
kubectl --context minikube -n hospital-app exec deployment/appointment-service -- python -c "from urllib.request import urlopen; print(urlopen('http://notification-service:5003/health', timeout=5).status)"
```

Both commands should print `200`. To confirm storage paths on the running pods:

```powershell
kubectl --context minikube -n hospital-app exec deployment/patient-service -- ls -l /app/data
kubectl --context minikube -n hospital-app exec deployment/appointment-service -- ls -l /app/data
kubectl --context minikube -n hospital-app exec deployment/notification-service -- ls -l /app/data
```

Keep the PVCs when restarting or redeploying services to retain their data. The historical validation below includes persistence checks after pod restarts.

## 6. Verify booking and email delivery

Start the port-forward and keep this terminal open:

```powershell
kubectl --context minikube -n hospital-app port-forward svc/appointment-service 15002:5002
```

1. Open [http://localhost:15002/booking](http://localhost:15002/booking).
2. Register a synthetic patient or select a returning test patient. Choose a named doctor and an available slot.
3. Confirm the booking. Check that the page shows the correct patient, doctor, date, and time.
4. Refresh the doctor's availability and verify that the booked slot is gone.
5. Open the confirmed SNS subscriber's test inbox. Check that the message shows the same doctor, date, and time. Allow for delivery delay and check spam if needed.

The booking is committed before the notification attempt. If the booking succeeds and email delivery fails, use the Notification Service logs to diagnose SNS and check the stored notification status before retrying.

### Verification evidence

- On November 24, 2026, deployment testing verified service readiness, internal health checks, bound PVCs, and database persistence after pod restarts. The Kubernetes booking returned HTTP `201` with a confirmed appointment and a published notification. The test email was received through SNS.
- [Issue #20 rolling update and rollback](../evidence/issue-20/README.md) records the temporary Patient Service replica increase, rollout, rollback, and restoration of the original configuration.
- [Issue #21 acceptance evidence](../evidence/issue-21/README.md) records a later successful Minikube booking, removal of the booked slot from availability, and the matching SNS email.

## 7. Demonstrate autoscaling

The application manifests default to one replica per SQLite-backed service. The `hpa-demo` Deployment is a separate stateless workload. Its HPA targets 50% CPU utilization and allows one to three replicas.

The service manifests configure CPU and memory resources. The application deployment guide recorded CPU requests and limits of `100m` and `500m` and memory requests and limits of `128Mi` and `256Mi`. Refer to the [deployment manifests](deployments/) for current values.

```powershell
minikube addons enable metrics-server
kubectl --context minikube apply -f k8s/autoscaling/
kubectl --context minikube -n hospital-app rollout status deployment/hpa-demo --timeout=180s
kubectl --context minikube -n hospital-app top pods
kubectl --context minikube -n hospital-app get hpa hpa-demo
```

Once CPU metrics are available, run a temporary load generator against `hpa-demo`:

```powershell
kubectl --context minikube -n hospital-app run hpa-load-generator --image=busybox:1.36 --restart=Never -- /bin/sh -c "while true; do wget -q -O /dev/null http://hpa-demo; done"
kubectl --context minikube -n hospital-app get hpa hpa-demo --watch
```

After observing scale-out, press **Ctrl+C** to stop the watch, delete the test load pod, and watch the HPA return to its baseline:

```powershell
kubectl --context minikube -n hospital-app delete pod hpa-load-generator
kubectl --context minikube -n hospital-app get hpa hpa-demo --watch
```

The November 24 test recorded 1% CPU at baseline, a peak of 423% with scale-out to three replicas, and scale-in to one replica after the load stopped. SQLite `PRAGMA integrity_check` returned `ok` for all three application databases after testing.

## Monitoring and centralized logging

Follow the [monitoring guide](../monitoring/README.md) to set up Prometheus, Grafana, Loki, and Alloy. Verify Prometheus targets and recent service logs on the cluster being used for the demonstration. Metrics Server supplies Kubernetes resource metrics for the HPA. The monitoring guide covers application metrics and centralized logs.

## Troubleshooting

| Symptom | What to check |
| --- | --- |
| Minikube unavailable or API requests time out | Run `minikube status` and `kubectl --context minikube get nodes`. Verify Docker Desktop is running and the node is ready. |
| Pod cannot start | Inspect its events with `kubectl --context minikube -n hospital-app describe pod <pod-name>`. Check that image tags were loaded and that the ConfigMap, Secret, service accounts, and PVCs exist. |
| Service health or interservice calls fail | Check pod readiness, Service DNS names and ports, and NetworkPolicy rules. |
| Data appears missing | Check the Deployment's claim name, the PVC's bound status, and the database path under `/app/data`. |
| SNS reports an expired token | Refresh all three Learner Lab credential values, update the Secret, and restart the Notification Service. |
| SNS reports authorization or an invalid topic | Verify the full topic ARN, AWS region, and the active credentials' permissions on that topic. Reapply the ConfigMap if needed and restart the Notification Service. |
| Booking confirms but email is missing | Check Notification Service logs, the SNS email subscription status, and the test inbox's spam folder. |
| HPA CPU target shows `<unknown>` | Check Metrics Server, confirm that `kubectl top pods` returns data, and verify the HPA target has CPU requests. |

Inspect recent Notification Service logs with:

```powershell
kubectl --context minikube -n hospital-app logs deployment/notification-service --tail=50
```

## Deployment limitations

Minikube and local PVCs support development and demonstration. Before a production deployment, validate a database that supports the required concurrency and availability, establish backup and recovery procedures, and configure production-grade secret management, access controls, and alerting. Use synthetic patient data for tests and screenshots.
