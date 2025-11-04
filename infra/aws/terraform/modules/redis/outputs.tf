output "primary_endpoint_address" { value = aws_elasticache_replication_group.this.primary_endpoint_address }
output "port" { value = var.port }
output "security_group_id" { value = aws_security_group.redis.id }
