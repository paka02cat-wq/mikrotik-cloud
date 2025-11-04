output "ecr_repository_url" {
  value = aws_ecr_repository.backend.repository_url
}

output "ecs_cluster_name" {
  value = aws_ecs_cluster.this.name
}

output "alb_dns_name" {
  value = module.alb.alb_dns_name
}

output "rds_endpoint" {
  value = module.rds.db_endpoint
}

output "redis_endpoint" {
  value = module.redis.primary_endpoint_address
}

output "domain_record" {
  value       = try(module.acm_route53[0].record_fqdn, null)
  description = "Route53 record pointing to ALB (if configured)"
}
