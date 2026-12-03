# Issue #20 - Patient Service Rolling Update Validation

## Test Environment
- Date: December 3, 2026
- Platform: Minikube
- Namespace: hospital-app
- Deployment: patient-service

## Test Results

| Test | Result |
|---|---|
| V1 baseline with two replicas | PASS |
| Rolling update from v1 to v2 | PASS |
| Gradual pod replacement | PASS |
| Sampled HTTP health requests | PASS - HTTP 200 |
| Rollback from v2 to v1 | PASS |
| Original deployment configuration restored | PASS |

## Evidence

1. [V1 Baseline](01_Patient_Service_V1_Baseline.png)
2. [V2 Rolling Update](02_Patient_Service_V2_Rolling_Update.png)
3. [Service Availability](03_Service_Availability_During_Rolling_Update.png)
4. [Rollback](04_Patient_Service_Rollback.png)

## Deployment Strategy

- Strategy: RollingUpdate
- Max Surge: 25%
- Max Unavailable: 25%
- Temporary replica count: 2

## Limitations and Risks

- The v2 image contains a version label change, not a new application feature.
- Observed health requests returned HTTP 200.
- Sampled health checks do not guarantee absolute zero downtime.
- Concurrent SQLite write operations were not tested.
- Rollback was performed after scaling down to one replica.
- Kubectl reported a last-applied-configuration annotation warning during rollback.

## Final State

- Image: hospital-patient-service:latest
- Ready replicas: 1/1
- Available replicas: 1
- Deployment rollout: Successful

The original deployment configuration was restored after testing.

This evidence supports Issue #20 rolling update validation.
Remaining project-wide defects and risks require team review.
