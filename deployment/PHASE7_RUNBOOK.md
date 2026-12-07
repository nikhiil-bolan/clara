# Phase 7 deployment runbook — current CLARA architecture

## Architecture decision

The current approved CLARA inference path is the hosted Claude API. CLARA does not rent GPUs, run vLLM, or host open-source inference models as part of the current production plan. Older RunPod, Qwen and separate detector-service experiments are archived and must not be used for production deployment.

## Required sequence

1. Complete backend and frontend CI, including production Docker image builds.
2. Provision isolated AWS staging resources: ECS Fargate services, RDS PostgreSQL, ElastiCache Redis, private S3 storage, Secrets Manager, ALB and ACM HTTPS.
3. Configure the Django API with `DJANGO_ENV=production`, `DEBUG=false`, explicit `ALLOWED_HOSTS`, HTTPS frontend CORS origins, managed database/Redis URLs, and the Claude API key/model.
4. Configure Paddle sandbox credentials and webhook secret separately from production/live credentials. Keep Plus disabled until its limits and Paddle price IDs are approved.
5. Push backend and frontend images to ECR; deploy API and Celery worker tasks to private ECS services. Run database migrations once as a controlled release task before shifting traffic.
6. Verify Claude API connectivity, authenticated processing, uploads, bulk jobs, worker retries, and user/document isolation in staging.
7. Complete Paddle sandbox checkout, signed webhook, subscription lifecycle and customer portal acceptance.
8. Verify backups and restore, HTTPS, security headers, secret rotation, rate limits, CloudWatch alarms, load behavior and rollback.
9. Deploy to production only after written acceptance of all release gates.

## No GPU deployment

Do not provision RunPod, A40, vLLM, Qwen, model-serving GPU endpoints, or separate detector model servers for the current CLARA release. The backend's Claude API integration is the active inference path. The detector's quality/accuracy must be validated separately; do not advertise a guaranteed accuracy percentage without a representative calibrated evaluation.

## Required owner inputs

- AWS account/region and approved domain names.
- ECS/ECR, RDS, ElastiCache, S3 and Secrets Manager resource configuration.
- Claude API key and selected supported Claude model.
- Paddle sandbox API key, webhook secret, product price IDs and approved website/default payment link.
- Approved Pro/Plus commercial pricing and Plus limits.
