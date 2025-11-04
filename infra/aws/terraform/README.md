# Terraform (AWS)

This is a minimal skeleton to bootstrap AWS resources required for CI and initial deployment.

What it creates now:
- ECR repository for backend images
- ECS cluster
- VPC with 2 public + 2 private subnets, NAT gateway, routes
- Application Load Balancer (HTTP) and target group (port 8000)
- ECS Fargate task definition + service wired to ALB (port 8000)
- RDS (Postgres) in private subnets (security group allows ECS service)
- ElastiCache Redis in private subnets (security group allows ECS service)
- Optional ACM cert + Route53 alias A record to ALB (set `domain_name` and `hosted_zone_id`)

Usage:
```
terraform init
terraform workspace new dev || terraform workspace select dev
terraform apply \
  -var "project_name=mt-mpesa" \
  -var "environment=dev" \
  -var "region=<aws-region>" \
  -var "db_password=<db-password>" \
  -var "daraja_consumer_key=<ck>" \
  -var "daraja_consumer_secret=<cs>" \
  -var "daraja_passkey=<pk>"
```

Outputs:
- `ecr_repository_url`, `ecs_cluster_name`, `alb_dns_name`, `rds_endpoint`, `redis_endpoint`, `domain_record`

Notes:
- For production, set DB password via SSM Parameter Store/Secrets Manager and reference it in the ECS task or app env; do not hardcode.
- Enable Redis encryption/auth for production; current config is dev-friendly (no auth token).
