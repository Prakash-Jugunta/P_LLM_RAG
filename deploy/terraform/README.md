# AWS Infrastructure Skeleton (Starting Point)

> **Status: Starting-point skeleton — NOT applied or validated against a live AWS account.**

This folder illustrates the target AWS topology for the Document Intelligence Platform:
- **S3** bucket (encrypted, private) for raw document storage
- **ECR** repository for container images
- **ECS Fargate** cluster + task execution IAM role for the API and Celery worker
- **RDS PostgreSQL 16** (with pgvector) for metadata, chunks, and vector search
- **AWS Secrets Manager** for JWT secret, DB credentials, and LLM API keys

Before running `terraform apply`, add your VPC/subnet module, ALB with ACM TLS certificate,
and remote state backend (S3 + DynamoDB lock table).
