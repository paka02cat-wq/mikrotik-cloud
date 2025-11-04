# Core resources

# ECR repository for backend images
resource "aws_ecr_repository" "backend" {
  name = "${local.name_prefix}-backend"
  image_scanning_configuration { scan_on_push = true }
  force_delete = true
}

# ECS cluster
resource "aws_ecs_cluster" "this" {
  name = "${local.name_prefix}-cluster"
}

# Availability Zones default: fetch first two if not provided
data "aws_availability_zones" "available" {}

locals {
  azs_effective = length(var.azs) > 0 ? var.azs : slice(data.aws_availability_zones.available.names, 0, 2)
}

# Network
module "network" {
  source               = "./modules/network"
  name_prefix          = local.name_prefix
  cidr_block           = var.vpc_cidr
  azs                  = local.azs_effective
  public_subnet_cidrs  = var.public_subnet_cidrs
  private_subnet_cidrs = var.private_subnet_cidrs
}

# ALB
module "alb" {
  source            = "./modules/alb"
  name_prefix       = local.name_prefix
  vpc_id            = module.network.vpc_id
  public_subnet_ids = module.network.public_subnet_ids
  container_port    = 8000
}

# ECS Service
module "ecs_service" {
  source                 = "./modules/ecs_service"
  name_prefix            = local.name_prefix
  cluster_name           = aws_ecs_cluster.this.name
  vpc_id                 = module.network.vpc_id
  private_subnet_ids     = module.network.private_subnet_ids
  alb_security_group_id  = module.alb.security_group_id
  target_group_arn       = module.alb.target_group_arn
  image                  = "${aws_ecr_repository.backend.repository_url}:dev"
  desired_count          = 1
  container_port         = 8000
  assign_public_ip       = false
  log_group_name         = "/ecs/${local.name_prefix}/backend"
  region                 = var.region
}

# RDS (Postgres)
module "rds" {
  source             = "./modules/rds"
  name_prefix        = local.name_prefix
  vpc_id             = module.network.vpc_id
  private_subnet_ids = module.network.private_subnet_ids
  source_sg_id       = module.ecs_service.service_security_group_id
  db_name            = "app"
  username           = "app"
  password           = var.db_password
}

# SSM parameters for app secrets/config
resource "aws_ssm_parameter" "database_url" {
  name  = "/${local.name_prefix}/DATABASE_URL"
  type  = "SecureString"
  value = "postgresql://app:${var.db_password}@${module.rds.db_address}:${module.rds.db_port}/app"
}

resource "aws_ssm_parameter" "redis_url" {
  name  = "/${local.name_prefix}/REDIS_URL"
  type  = "String"
  value = "redis://${module.redis.primary_endpoint_address}:${module.redis.port}/0"
}

resource "aws_ssm_parameter" "daraja_consumer_key" {
  count = var.daraja_consumer_key != "" ? 1 : 0
  name  = "/${local.name_prefix}/DARAJA_CONSUMER_KEY"
  type  = "SecureString"
  value = var.daraja_consumer_key
}

resource "aws_ssm_parameter" "daraja_consumer_secret" {
  count = var.daraja_consumer_secret != "" ? 1 : 0
  name  = "/${local.name_prefix}/DARAJA_CONSUMER_SECRET"
  type  = "SecureString"
  value = var.daraja_consumer_secret
}

resource "aws_ssm_parameter" "daraja_passkey" {
  count = var.daraja_passkey != "" ? 1 : 0
  name  = "/${local.name_prefix}/DARAJA_PASSKEY"
  type  = "SecureString"
  value = var.daraja_passkey
}

# Reconfigure ECS task to consume SSM params as secrets
module "ecs_service" {
  source                 = "./modules/ecs_service"
  name_prefix            = local.name_prefix
  cluster_name           = aws_ecs_cluster.this.name
  vpc_id                 = module.network.vpc_id
  private_subnet_ids     = module.network.private_subnet_ids
  alb_security_group_id  = module.alb.security_group_id
  target_group_arn       = module.alb.target_group_arn
  image                  = "${aws_ecr_repository.backend.repository_url}:dev"
  desired_count          = 1
  container_port         = 8000
  assign_public_ip       = false
  log_group_name         = "/ecs/${local.name_prefix}/backend"
  region                 = var.region
  environment            = { ENABLE_AUTH = "true" }
  secrets = {
    DATABASE_URL = aws_ssm_parameter.database_url.arn
    REDIS_URL    = aws_ssm_parameter.redis_url.arn
  }
}

# ElastiCache (Redis)
module "redis" {
  source             = "./modules/redis"
  name_prefix        = local.name_prefix
  vpc_id             = module.network.vpc_id
  private_subnet_ids = module.network.private_subnet_ids
  source_sg_id       = module.ecs_service.service_security_group_id
}

# ACM + Route53 (optional)
module "acm_route53" {
  source        = "./modules/acm_route53"
  count         = var.domain_name != "" && var.hosted_zone_id != "" ? 1 : 0
  domain_name   = var.domain_name
  hosted_zone_id= var.hosted_zone_id
  alb_dns_name  = module.alb.alb_dns_name
  alb_zone_id   = module.alb.alb_zone_id
}
