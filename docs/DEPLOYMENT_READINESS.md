# CLARA deployment readiness

## Current deployment position

CLARA is not approved for production deployment yet. CI validates the Django backend and Next.js frontend, but a successful CI run is not a production deployment or an end-to-end acceptance test.

## Container images

- `backend/Dockerfile` builds a non-root Django/Gunicorn API image.
- `frontend/Dockerfile` builds a non-root Next.js production image.
- The frontend API origin is a build-time setting. Build with the public HTTPS API origin:
  `--build-arg NEXT_PUBLIC_API_BASE_URL=https://api.example.com`.
- Backend database migrations are deliberately not run by the web container entrypoint. Run `python manage.py migrate --noinput` once as a controlled release task before shifting traffic.
- Uploaded documents must be stored on durable private storage. Do not rely on a container's writable filesystem for production uploads.

## AWS production target

Recommended managed-service layout, subject to cost and security approval:

- Amazon ECS on Fargate for the API and Celery worker containers.
- Amazon RDS for PostgreSQL with automated backups and point-in-time recovery.
- Amazon ElastiCache for Redis, with TLS and authentication configured.
- Private Amazon S3 bucket for uploaded documents and generated artifacts, with encryption and lifecycle policies.
- AWS Secrets Manager for Django, Claude, Paddle and database secrets.
- Application Load Balancer with HTTPS certificates from ACM.
- CloudWatch logs, metrics, alarms and deployment rollback.
- Separate development, staging and production environments and separate Paddle sandbox/live credentials.

Qdrant is not a production dependency for the current request-processing workflows. Do not expose its ports publicly. Decide whether it is needed before provisioning a managed or self-hosted production service.

## Release gates still required

1. Build both images in CI and scan them for vulnerabilities.
2. Deploy to an isolated staging environment using managed PostgreSQL and Redis.
3. Run migrations as a one-off release task and verify rollback/restore procedures.
4. Verify authentication, uploads, document isolation, Claude API calls and background workers in the deployed environment.
5. Complete Paddle sandbox checkout, signed webhook, renewal, cancellation, refund and customer portal tests.
6. Verify HTTPS, secure cookies, CORS, rate limits, secrets rotation, logs, alarms and backups.
7. Complete load, failure-recovery and security acceptance before production traffic is enabled.

## Required deployment inputs

Do not commit credentials. The production release requires approved domain names, AWS account and region, ECS cluster/service configuration, ECR repositories, RDS and Redis endpoints, private document-storage configuration, secret ARNs, Claude credentials, and Paddle live credentials and approved price IDs.
