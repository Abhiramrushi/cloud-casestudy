Proposal: Python-based Dynamic Autoscaling Engine


Project idea
-----------
Build a lightweight, extensible Python autoscaling engine that adjusts cloud workload capacity
(programmatic VM/instance groups or Kubernetes pods) by polling metrics APIs (Prometheus, CloudWatch,
custom endpoints) and executing scaling actions via cloud provider APIs (AWS, GCP, Azure) or K8s control plane.

Objectives
---------
1. Demonstrate feasibility of dynamic autoscaling driven by observable metrics.
2. Provide a reusable code skeleton that includes: metrics collectors, decision engine (hysteresis/cooldown),
   cloud adapters (noop, AWS ASG example), configuration, and observability hooks.
3. Deliver a deployment-ready repo and 1-2 page PDF proposal for stakeholders.

Proposed cloud services & tech stack
-----------------------------------
- Python 3.9+ (asyncio, aiohttp)
- Metrics: Prometheus (preferred), CloudWatch (AWS), or custom HTTP JSON metrics.
- Cloud APIs: boto3 for AWS (AutoScaling), google-cloud for GCP, azure-mgmt for Azure (adapters optional).
- Containerization: Docker, deployable to Kubernetes (optional).
- CI: GitHub Actions for lint/test; repo initialized with skeleton.
- Observability: Prometheus-exported autoscaler metrics or CloudWatch custom metrics for production.

High-level architecture
-----------------------
1. Metrics Collector: polls configured metric endpoints (concurrent, retry/backoff).
2. Smoother/Aggregator: moving average or percentile smoothing to reduce noise.
3. Decision Engine: computes desired capacity using proportional or rule-based policies, with hysteresis and cooldown.
4. Cloud Adapter: executes scaling (ASG, MIG, VMSS, or K8s scale subresource).
5. Control & Safety: leader election (for HA), RBAC/IAM, logging and audit.

Timeline & milestones (8 weeks, suggested)
-----------------------------------------
Week 1: Requirements, design, select metrics and target environment (AWS/GCP/K8s).
Week 2: Prototype: metrics collector + simple decision engine + noop adapter.
Week 3: Add AWS adapter (boto3) or Kubernetes adapter; unit tests.
Week 4: Integration tests with a fake metric server; tuning hysteresis/cooldown.
Week 5: Dockerize, add health checks, Prometheus metrics export.
Week 6: CI pipeline, documentation, runbook and IAM policy draft.
Week 7: Deployment to staging, load testing and tuning.
Week 8: Finalize, prepare demo, security review and handoff.

Success criteria
----------------
- Repo with working prototype that can be run locally against a fake metric endpoint.
- Documented config and runbook for staging deployment.
- Automated tests for decision logic and adapters.
- Demonstrated ability to scale a target group/pods in a test environment.

Risks & mitigations
-------------------
- Metric noise → mitigate with smoothing and stabilization windows.
- Rapid flapping → cooldowns and step limits.
- API rate limits or failures → retries, backoff, and fail-safe modes (noop or alert).

Next steps & initial asks
-------------------------
- Choose target environment (AWS ASG or Kubernetes pod autoscaling) to prioritize adapter work.
- Provide access or confirmation of cloud account (or supply test account/credentials) to implement and test real-scaling adapters.
- Approve timeline and resource allocation for 8-week delivery.

