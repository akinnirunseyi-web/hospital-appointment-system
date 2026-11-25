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
