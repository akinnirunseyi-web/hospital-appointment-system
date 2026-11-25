# Issue #17 - Kubernetes Security Configuration

## Implemented Security Controls

- Dedicated ServiceAccounts for all three microservices.
- Least-privilege RBAC Role and RoleBinding.
- Disabled automatic ServiceAccount token mounting.
- Kubernetes Secret for temporary AWS credentials.
- Git ignore rules for sensitive local files.
- NetworkPolicies restricting Patient and Notification ingress.
- Non-root container execution using UID/GID 1000.
- Disabled privilege escalation.
- All Linux capabilities dropped.
- RuntimeDefault seccomp profile.

## Verification Results - November 25, 2026

| Security Test | Result |
|---|---|
| Patient ServiceAccount secret access | Denied |
| Appointment ServiceAccount secret access | Denied |
| Notification ServiceAccount secret access | Denied |
| Appointment to Patient communication | PASS |
| Appointment to Notification communication | PASS |
| Patient to Notification communication | Denied - Timeout |
| All three deployment rollouts | PASS |
| Non-root UID/GID 1000 | PASS |
| Effective Linux capabilities zero | PASS |
| NoNewPrivs = 1 | PASS |
| Seccomp = 2 | PASS |
| Dedicated ServiceAccounts | PASS |
| Automatic token mounting disabled | PASS |
| AWS Secret containing three keys | PASS |
| Basic hardcoded credential scan | No matches |
| Post-rollout service health checks | PASS |

## NetworkPolicy Enforcement

The existing Minikube cluster uses Kindnet.
Permitted requests returned healthy responses.
The unauthorized Patient-to-Notification request timed out.
No replacement cluster or CNI installation was required.

## Deployment Instructions

Create the hospital-app namespace and securely provision
the aws-sns-credentials Secret before deploying workloads.

Apply the security resources:

    kubectl apply -f k8s/security/

Then apply the application configuration, storage,
services and deployment manifests.

## Limitations

- NetworkPolicies restrict Patient and Notification ingress.
  Appointment ingress and outbound traffic remain unrestricted.
- Kubernetes Secrets require additional encryption and
  access controls for production environments.
- Temporary AWS credentials require periodic renewal.
- Live AWS authentication was not verified in this security test.
- Existing local PVCs use *-pvc names, while repository
  manifests use *-data names. Security settings were applied
  using deployment patches to preserve existing databases.
- The credential scan was not a complete Git history audit.
- Pull request review is required before merging.

## Final Review Verification

Date: November 25, 2026

### Deployment Rollout

    for service in patient appointment notification; do
      kubectl rollout status deployment/${service}-service -n hospital-app --timeout=120s
    done

Result: All three deployments successfully rolled out.

### Health Checks

    kubectl exec -n hospital-app deployment/appointment-service -- python -c "import urllib.request; print(urllib.request.urlopen('http://patient-service:5001/health', timeout=5).read().decode()); print(urllib.request.urlopen('http://localhost:5002/health', timeout=5).read().decode()); print(urllib.request.urlopen('http://notification-service:5003/health', timeout=5).read().decode())"

Result: All three services returned {"status":"healthy"}.

### Database Verification

    for service in patient appointment notification; do
      kubectl exec -n hospital-app deployment/${service}-service -- python -c "import sqlite3, os; c=sqlite3.connect('file:'+os.environ['DATABASE_PATH']+'?mode=ro', uri=True); print('Integrity:', c.execute('PRAGMA integrity_check').fetchone()[0]); print('Tables:', c.execute(\"SELECT name FROM sqlite_master WHERE type='table'\").fetchall()); c.close()"
    done

    for service in patient appointment notification; do
      kubectl exec -n hospital-app deployment/${service}-service -- python -c "import sqlite3, os; c=sqlite3.connect('file:'+os.environ['DATABASE_PATH']+'?mode=rw', uri=True); c.execute('BEGIN IMMEDIATE'); c.rollback(); c.close(); print('Write transaction: PASS')"
    done

| Service | Integrity | Application Tables | Write Transaction |
|---|---|---|---|
| Patient | ok | patients | PASS |
| Appointment | ok | slots, appointments | PASS |
| Notification | ok | notifications | PASS |

No existing records were modified.
These tests verify SQLite integrity, schema access and
write transaction access, not full application-level CRUD.

### RBAC Verification

    for service in patient appointment notification; do
      kubectl auth can-i get secrets --as="system:serviceaccount:hospital-app:${service}-service-sa" -n hospital-app
    done

Result: All three returned "no" during initial security testing.

### NetworkPolicy Verification

Permitted communication:

    kubectl exec -n hospital-app deployment/appointment-service -- python -c "import urllib.request; print(urllib.request.urlopen('http://patient-service:5001/health', timeout=5).read().decode()); print(urllib.request.urlopen('http://notification-service:5003/health', timeout=5).read().decode())"

Result: Both services returned healthy responses.

Denied communication:

    kubectl exec -n hospital-app deployment/patient-service -- python -c "import urllib.request; print(urllib.request.urlopen('http://notification-service:5003/health', timeout=5).read().decode())"

Result: Request timed out during initial security testing,
demonstrating enforcement of the tested ingress policy.

### Runtime Security Verification

    for service in patient appointment notification; do
      kubectl exec -n hospital-app deployment/${service}-service -- id
      kubectl exec -n hospital-app deployment/${service}-service -- grep -E 'CapEff|NoNewPrivs|Seccomp:' /proc/1/status
    done

Previously verified results for all three containers:

- UID/GID: 1000
- CapEff: 0000000000000000
- NoNewPrivs: 1
- Seccomp: 2

### PVC Naming Clarification

The existing local Minikube environment contained:

- patient-pvc
- appointment-pvc
- notification-pvc

The repository manifests define:

- patient-data
- appointment-data
- notification-data

The local PVCs predated the security implementation.
Deployment patches were used to preserve existing
database volumes without deleting or recreating them.

The repository manifests remain the canonical configuration
for fresh deployments. No PVC naming changes were introduced
by Issue #17.

All three existing PVCs were Bound, and all three
databases passed integrity and write transaction tests.
