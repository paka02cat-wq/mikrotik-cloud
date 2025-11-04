variable "name_prefix" { type = string }
variable "cluster_name" { type = string }
variable "vpc_id" { type = string }
variable "private_subnet_ids" { type = list(string) }
variable "alb_security_group_id" { type = string }
variable "target_group_arn" { type = string }
variable "image" { type = string }
variable "desired_count" { type = number, default = 1 }
variable "container_port" { type = number, default = 8000 }
variable "assign_public_ip" { type = bool, default = false }
variable "log_group_name" { type = string }
variable "region" { type = string }
variable "environment" { type = map(string), default = {} }
variable "secrets" { type = map(string), default = {} }
